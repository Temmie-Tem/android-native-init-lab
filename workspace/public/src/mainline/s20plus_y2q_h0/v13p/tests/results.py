"""Bind the phase table, model return and retained guard checks to one package."""
from pathlib import Path
import hashlib
import json
import re
import sys

assert __debug__
d = Path(sys.argv[1]).resolve()
base = Path(__file__).resolve().parents[2]/'base_v13/tests'
profiles = {'plan':8,'bcm':4,'miss':8,'hang':3,'unknown':8,'lost':1}
names = 'ref wifi ref fabric ref display-xo ref cpu1 ref'.split()
pair = json.loads((d/'packaged/pair.json').read_bytes())

def check(case):
    raw=(d/f'vm-{case}/console.log').read_bytes()
    assert not any(k in raw for k in (b'H0_ERROR',b'Kernel panic',b'Oops:',b'BUG:',b'WARNING:',b'Y2Q_OFF danger'))
    log=raw.decode(errors='replace').replace('\r','')
    assert (d/f'p-{case}.log').read_text().strip()==case+' complete'
    assert 'S20PLUS_Y2Q_MAINLINE_V1 id='+pair['nonce']+' pid=1 timer=1 ' in log
    assert 'Y2Q_OFF result=off_verified' in log and 'H0_ACM_END' in log
    assert log.index('Y2Q guardian armed cpu=0') < log.index('VM_ADMITTED') < log.index('Y2Q extended to 1800')
    assert log.count('Y2Q_MODEL write')==log.count('Restarting system')==1
    stamp,=re.findall(r'\[\s*([.\d]+)\] Y2Q return cause=T due=1800',log)
    when=float(stamp)
    last=profiles[case]
    starts=re.findall(r'Y2QP phase=(\d+) start sec=(\d+)',log)
    assert [int(i) for i,t in starts]==list(range(1,last+1))
    assert all(553+130*int(i)<=int(t)<561+130*int(i) for i,t in starts)
    done=re.findall(r'Y2QP phase=(\d+) rc=(-?\d+)',log)
    assert done==[(str(i),'-5' if case=='miss' and i==1 else '0')
                  for i in range(1,last+1-(case=='hang'))],(case,done)
    receipt=dict(seconds=when, phases=last, log_sha256=hashlib.sha256(raw).hexdigest())
    if case=='lost':
        assert 741<=when<753 and 'Y2Q stay return' in log
        return receipt
    assert 1800<=when<1800.2
    text=log.split('PASSIVE_BEGIN\n',1)[1].split('PASSIVE_END',1)[0]
    assert 'PASSIVE_END' in log
    rows=re.findall(r'^V13P row=.*$',text,re.M)
    assert len(rows)=={'bcm':4,'hang':3}.get(case,9)
    for i,line in enumerate(rows):
        assert line.startswith(f'V13P row={i} {names[i]} start={565+130*i} ')
        x=dict(word.split('=',1) for word in line.split() if '=' in word)
        assert int(x['missed'])==0 and x['rssi_dBm']=='-53' and x['reconnects']=='0..0'
        if case=='unknown':
            assert x['n']=='0' and x['input_uA']=='-9999'
        else:
            assert 95<=int(x['n'])<=100 and x['input_uA']=='570000'
        assert x['xo']==('0/0' if i==5 else '1/1')
        assert x['pm']==('0/0' if i==1 and case!='miss' else '2/2')
        assert x['trim']==('1/1' if i==3 else '0/0')
        assert x['cpu1']==('1/1' if i==7 else '0/0')
        assert (int(x['entries'])>0)==(i==7) and (int(x['residency_us'])>0)==(i==7)
        reduced,polls=map(int,x['reduced'].split('/'))
        assert polls and reduced==(polls if i==3 else 0)
        assert x['mean_DDR_LLCC']==x['aggregate'] and x['l3']=='19660800'
        assert x['aggregate']==('1804000/2399141' if i==3 else '3072000/15999172')
    reports=re.findall(r'^V13P result=(\S+) (\S+)',text,re.M)
    assert reports==[(names[i],'NO_ESTIMATE' if case=='unknown' else
                      'NOT_TESTED' if (case=='miss' and i==1) or (case=='bcm' and i==3) else
                      'UNRESOLVED') for i in range(1,last,2)]
    if case=='hang':
        assert 'V13P end' not in text and 'transition=3 fabric action=start' in text
        for line in rows+['V13P result=wifi UNRESOLVED']:
            assert log.index('SERIAL '+line)<log.index('Y2QP phase=3 start')
    elif case=='bcm':
        assert 'check=restore_bcm value=1 limit=0' in text and 'study_ended' in text
    else:
        assert 'check=post_disable_cpu1 value=1 limit=1' in text and 'V13P end' in text
        if case=='miss':
            assert 'check=switch phase=1 value=-5 limit=0' in text
        if case=='unknown':
            assert text.count('limit=80_of_100')==9
    receipt.update(rows=len(rows),results=reports)
    return receipt

def controls():
    # Reuse the base's actual conditions, including negative-path timing.
    # CT startup is absent. Run both guard groups on this one 1800 s profile.
    src=(base/'results.py').read_text()
    src=src.split('for mode in ((\'offline\',')[0]
    src=src.replace("    live={'ssh'}", """    live={'ssh','wifi-fail','radio'}
    times.update(crash=552,freeze=552)
    early.update({'hot':('H',8,9),'missing':('L',20,21),'p-readback':('B',6,8),'p-changed':('B',10,12)})
    primary=readback((d/'vm-p-readback/console.log').read_bytes())
    alternate=readback((d/'vm-readback-clock/console.log').read_bytes())
    assert 6<=alternate['return_s']<8""")
    ctx={'__file__':str(base/'results.py')}
    exec(compile(src,ctx['__file__'],'exec'),ctx)
    data=ctx['checks']
    data['p-readback'].update(ctx['primary'])
    data['readback-clock']=ctx['alternate']
    return data

if __name__=='__main__':
    if len(sys.argv)>2:
        for case in sys.argv[2:]:
            print(case,check(case)['seconds'])
    else:
        result=controls()
        for case in profiles:
            result[case]=check(case)
        (d/'guest-results.json').write_text(json.dumps(result,indent=2)+'\n')
        print('PASS',len(result),'including phases, restoration, serial, pulses and return')
