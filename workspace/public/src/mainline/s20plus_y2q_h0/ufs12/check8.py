"""U8 replay. Compare issued commands, IRQ masks and actual backend offsets.

Run this file with the private delivery directory to replay retained guest
logs after the disposable kernels and disk fixtures have been removed.
"""
import gzip
import hashlib
import re
import check7
from check7 import quiet, damaged, faults

# count, expected worker result, number of PA_PWRMODE writes
refusal = {
    'slow-gpt':(22,-116,0), 'low-gear':(32,-34,0), 'bad-timing':(32,-34,0),
    'stuck-uic':(32,-5,0), 'set-fail':(32,-121,0), 'icc-fail':(32,-5,0),
    'no-upms':(32,-110,1), 'pm-result':(32,-121,1), 'remote':(32,-67,1),
    'pm-ue':(32,-67,1), 'one-tx':(32,-34,1), 'hs-gpt':(34,-116,1),
    'hash1':(45,-84,1), 'hash2':(53,-84,1),
}
success = check7.success | {'upms-only','no-counter','slow-qd','lost-irq'}
early = {'attr':-1,'purge':-1,'rpmb':-1,'identity':-116,'small':-34,
         'busy':-16,'bad-stream':-16,'unmapped':-14,'startup-fail':-67,
         'stuck-reset':-5,'malformed':-71,'unit-off':-34,'unit-bs':-34,'unit-short':-71}


def focus(cold=True):
    return check7.focus(True) | success | set(refusal)


def ssh(o,case):
    s = (o/'ssh.out').read_text()
    log, = o.glob('u8-*.log')
    assert log.stat().st_mode & 0o777 == 0o600 and 'SSH ended rc=0' in log.read_text()
    assert 'second-arm-refused' in s and 'SECOND_ARM_ACCEPTED' not in s
    lines = re.findall(r'^U8 (\d+) ([a-z0-9-]+)$',s,re.M)
    if case == 'no-acm':
        assert lines == [('1','armed')] and 'U8_READ_RC=5' in s
        assert 'unconfirmed=armed' in s and 'worker=' not in s
        return
    names = ('armed platform cold-retire link cold-dma nop init-set init-poll queue-depth '+
             ''.join(f'lu{i} tur-ua ' for i in range(4))+
             'identity slow-gpt slow-hash slow-pa hs-prepare power-mode hs-pa hs-identity '
             'hs-gpt hs-hash1 hs-hash2 scsi-host sd0 sd1 sd2 sd3 partitions identify '
             'qd1 qd4 counters done')
    assert lines==[(str(i),name) for i,name in enumerate(names.split(),1)]
    for marker in ('variant=C','geometry=4 identity=ok','launch=0 link=0',
                   'gpt=slow primary=match','gpt=hs primary=match','completion=UTRCS',
                   'pm=11 upmcrs=1','worker=0','U8_READ_RC=0'):
        assert marker in s,marker
    assert 'refuse=' not in s and 'unconfirmed=' not in s
    assert len(re.findall(r'^disk=sd[a-d] lu=[0-3] ro=1 bytes=\d+$',s,re.M))==4
    parts = re.findall(r'^part=(sd[a-d]\d+) start512=\d+ bytes=\d+ ro=1$',s,re.M)
    assert len(parts)==len(set(parts))==78
    assert re.findall(r'^probe=(sd[a-d]\d+) type=\S+$',s,re.M)==parts
    for job in ('partitions','identify','qd1','qd4'):
        assert f'result={job} rc=0' in s
    for depth in (1,4):
        row, = re.findall(fr'^bench=qd{depth} bytes=(\d+) elapsed_us=(\d+) seconds=([.\d]+) MiB_s=([.\d]+) '
                          r'cpu_pct=([.\d]+) start_mC=(\d+) peak_mC=(\d+) end_mC=(\d+) samples=(\d+) '
                          r'stop=(bytes|time) rc=0$',s,re.M)
        size,us,sec,rate,cpu,start,peak,end,samples = map(float,row[:-1])
        irq,fallback = map(int,re.search(fr'completions=qd{depth} interrupt=(\d+) fallback=(\d+)',s).groups())
        assert irq>0 and size==131072*(irq+fallback) and 0<size<=2**30
        assert (size==2**30 if row[-1]=='bytes' else 5<=sec<10)
        assert abs(sec-us/1e6)<1e-6 and abs(size/1048576/sec-rate)<.0006 and 0<=cpu<=100
        assert max(start,end)<=peak<68000 and samples>0


def registers(case,log,live):
    regs = [(int(r,16),int(v,16)) for r,v in re.findall(
        r'^ufs_mmio_write addr (\S+) data (\S+) size 4$',log,re.M)]
    assert len(regs)==log.count('ufs_mmio_write')
    run = enabled = ie = False
    addresses, bells, order = set(),[],[]
    for reg,v in regs:
        if reg==0x58:
            assert enabled and run and len(addresses)==2 and v in (1,2,4,8)
            assert ie == (len(bells)>=53+(case=='ua-cap'))
            bells.append(v)
        elif reg==0x20 and v==1:
            assert ie
        else:
            order.append(reg)
            if reg==0x60:
                assert v==int(not run)
                run = bool(v)
            if reg==0x34:
                assert v==int(not enabled)
                enabled = bool(v)
            if reg==0x50 and v:
                assert not run and v%4096==0 and v not in addresses
                addresses.add(v)
            if reg==0x54: assert not run and not v
            if reg==0x90: assert enabled and not run and v==0x16
            if reg==0x24:
                assert v==int(not ie)
                ie = bool(v)
    expect = [] if case in quiet|{'p-readback'} else [0x34,0x90,0x54,0x50,0x60]
    if expect and case not in ('busy','bad-stream'):
        expect += [0x60,0x34]
        if case!='stuck-reset':
            expect += [0x50,0x20,0x34,0x90]
            if case not in ('startup-fail','unmapped'):
                expect += [0x54,0x50,0x60,0x20]
                if not live: expect.append(0x60)
    if live:
        expect.append(0x24)
        if case!='absent':
            expect.append(0x34 if case=='reset' else 0x24)
            if case in success: expect.append(0x60)
    assert order==expect,(case,order,expect)
    return bells


def trace(d,sha,case,console):
    o = d/f'vm-{case}'
    path = o/'qemu.log'
    if path.is_file():
        log = path.read_text()
        digest = sha(path)
    else:
        raw = gzip.decompress(path.with_suffix('.log.gz').read_bytes())
        digest = hashlib.sha256(raw).hexdigest()
        log = raw.decode()
    assert not any(x in log for x in ('pwrite','ufs_err_','ufs_mcq_','ufs_exec_task')),case
    live = case in success | faults | damaged | set(check7.late)
    bells = registers(case,log,live)
    actual,tags,media = check7.decode(log,bells,case)
    base = check7.command_list(case)
    split = 21+(case=='ua-cap')
    plan = base[:split]+[(0,40)]*11+[(0,158)]+[(0,40)]*20+base[split:-2048]
    ident = media[4][0] if len(media)>4 else None
    gpt = [(ident,i*4096,4096) for i in (1,2,3,0)]
    fixed = [(ident,i*4096,131072) for i in range(64,320,32)]
    proof = gpt+fixed+gpt+fixed*2
    assert media[4:36]==proof[:len(media[4:36])],case
    status = re.findall(rb'Y2Q_UFS U8 worker=(-?\d+)',console)
    count,rc,pm = 0,None,int(live)
    if case in refusal:
        count,rc,pm = refusal[case]
        assert f'U8 pm_sent={pm} stopped=1 failure={rc} active=0'.encode() in console
        assert b'U8 refuse check=' in console
    elif case in early:
        count,rc = check7.early.get(case,0),early[case]
    elif case=='no-ack':
        rc=-110
        assert console.count(b'Y8_NEXT')==1
    elif case in faults:
        count,rc=100,1536
        code = -110 if case=='timeout' else -67
        assert b'U8 offline_lus=4' in console and b'job=qd1' not in console
        assert f'U8 offline={code} submitted={count} active=1'.encode() in console
    elif case in damaged or case in check7.late:
        count,rc=check7.late_n.get(case,26)+32,-125
        code=check7.late.get(case,-1)
        assert f'U8 offline={code} submitted={count} active=0'.encode() in console
        assert b'U8 offline_lus=1' in console
    elif case in success:
        rc=0
        assert console.count(b'Attached SCSI disk')==4 and b'U8 bad-bios=15 revalidation=ro' in console
        assert b'U8 job=qd1 rc=0 peak_slots=1' in console
        peak=int(re.search(rb'U8 job=qd4 rc=0 peak_slots=(\d+)',console)[1])
        if case=='slow-qd':
            # Each of four readers sleeps 200 ms BEFORE pread in this
            # fixture, so 4 concurrent caller threads need not fill 4 tags.
            assert 1<=peak<=4
        else:
            assert peak==4
        assert all(n==4096 for _,_,n in media[36:138])
        pos=138
        for depth in (1,4):
            a,b = map(int,re.search(fr'U8 completions=qd{depth} interrupt=(\d+) fallback=(\d+)'.encode(),console).groups())
            size=a+b
            assert 0<size<=8192 and (a==0 if case=='lost-irq' else a>0)
            if case=='slow-qd':
                start=float(re.search(fr'\[\s*([\d.]+)\] Y8_NEXT \d+ qd{depth}'.encode(),console)[1])
                end=float(re.search(fr'\[\s*([\d.]+)\] U8 job=qd{depth} '.encode(),console)[1])
                assert 5<=end-start<6 and 23*depth<=size<=26*depth
            linear=[(ident,i*131072,131072) for i in range(size)]
            offsets=media[pos:pos+size]
            assert (offsets if depth==1 else sorted(offsets))==linear
            assert set(tags[len(plan):len(plan)+size])==({1} if depth==1 else {1<<i for i in range(peak)})
            pos+=size
            plan.extend([(0,40)]*size)
        count=len(plan)
        assert len(media)==pos
        if case!='absent':
            assert b'U8 idle_stop=1' in console and b'U8 offline_lus=4' in console
            assert f'U8 offline=-62 submitted={count} active=0'.encode() in console
        if case=='normal':
            sweep=re.findall(rb'U8 sweep kind=(\d+) refused=255',console)
            assert len(sweep)==127 and set(map(int,sweep))==set(range(1,9))
    assert status==([] if rc is None else [str(rc).encode()]),(case,status,rc)
    assert len(actual)==count and actual==plan[:count],(case,len(actual),count)
    assert console.count(b'U8 cmd=2 mib=1571 ')==pm
    if pm:
        assert console.index(b'U8 hash=slow-hash') < console.index(b'U8 cmd=2 mib=1571 in=11 ')
    if not live: assert b'scsi host0:' not in console
    else:
        hashes=re.findall(rb'U8 hash=[\w-]+ sha256=([a-f0-9]{64}) match=1',console)
        assert len(hashes)==3 and len(set(hashes))==1
        assert console.index(b'U8 hash=hs-hash2') < console.index(b'scsi host0:')
        assert b'U8 pacp=changed' in console and b'U8 pacp=before' in console
        if case in success: assert b'U8 pacp=after' in console
    if case in ('absent','no-acm'): ssh(o,case)
    return dict(trace_sha256=digest,issued=count,read10=len(media)-4,pm=pm,
                backend_writes=0,worker=rc)


if __name__ == '__main__':
    import json
    from pathlib import Path
    import sys

    assert __debug__
    root = Path(sys.argv[1])
    saved = json.loads((root/'checks.json').read_text())['guests']
    assert set(saved)==focus()
    for name,record in saved.items():
        console = (root/f'vm-{name}/console.log').read_bytes()
        result = trace(root,lambda p:hashlib.sha256(p.read_bytes()).hexdigest(),name,console)
        result['log_sha256'] = hashlib.sha256(console).hexdigest()
        for key,value in result.items():
            if value!=record[key]:
                raise ValueError(f'check={name}/{key} measured={value} limit={record[key]}')
    print('PASS',len(saved),'guest traces against original receipts')
