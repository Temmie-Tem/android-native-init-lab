"""Require the negative control, real HTTPS, restart and independent measurements."""
import hashlib
import json
import re
import sys
from pathlib import Path

d=Path(sys.argv[1]).resolve()

def verify(mode):
    label='tls-'+mode
    raw=(d/f'vm-{label}/console.log').read_bytes()
    assert not any(marker in raw for marker in (b'Kernel panic',b'BUG:',b'WARNING:',b'Y2Q extended',b'Y2Q_OFF danger'))
    data=raw.replace(b'\r',b'')
    record=dict(log_sha256=hashlib.sha256(raw).hexdigest())
    assert b'ACM_CT_RESULT pass='+str(int(mode=='full')).encode() in data
    if mode in ('offline','no-lease'):
        for marker in [b'PASS clock',b'boot=first',b'VM_DNS_APT',b'start=update',b'boot=second',b'local_login']:
            assert marker not in data
        if mode=='offline':
            assert b'FAIL clock value=no_quorum' in data and b'check=quorum' in data
            assert b'VM_DNS_NTP' in data and b'SKIP services_tls_apt' in data
        else:
            assert b'check=lease value=absent limit_s=115' in data and b'VM_DNS_NTP' not in data
        assert b'RESULT CT1 FAIL' in data
        return record
    for word in (b'VM_DNS_NTP',b'VM_DNS_APT',b'check=origin',b'check=outlier',b'check=leap',b'ENOSPC_BOTH_UNITS_STABLE'):
        assert word in data,word
    assert data.count(b'VM_DNS_NTP')>=6
    assert data.index(b'PASS clock source=ntp peers=3')<data.index(b'boot=first')

    for check in ('uid','cpu','memory','pids','cpu_throttled','fork_limit','memory_signal',
                  'module','parent_limit','sysctl','sysrq','sysfs','remount','panel','heartbeat',
                  'return','station','usb','mux','watchdog','charger','pid1_protected'):
        match=re.findall(rb'^check='+check.encode()+rb' [^\n]*ok=(\d)',data,re.M)
        assert match and set(match)=={b'1'},check
    for word in (b'WRITES_DENIED',b'Y2Q_OFF result=off_verified',b'oom_kill 1'):
        assert word in data,word
    result=data.rsplit(b'CT1 start image=ct4\n',1)[1].split(b'END CT1\n',1)[0]
    assert result.count(b'init_reaped=1')==2
    for phase in (b'first',b'second',b'third'):
        assert b'boot='+phase+b' outer_uptime_s=' in result and b'done='+phase in result
    expected=set()
    required=b"""clock containment ssh dns local_login local_banner before after journal journal_return app app_return retained
        local_before local_after ssh_return local_rejoin local_wifi_ssh wait_wifi wait_load renew down usb_local route dns_return
        ssh_local rejoin records local_load local_latency pressure local_fill fill_record"""
    for name in required.split():
        assert re.search(rb'^PASS '+name+rb'(?: |$)',result,re.M),name
    assert len(result)<4000
    assert b'udhcpc: sending renew' in data and data.count(b'udhcpd: sending ACK')>=2
    assert result.count(b'peer=matched delta_ms=')==4
    assert b'PASS renew gen=2' in result
    measured=re.findall(rb'^(idle|load) ms=(\d+) cpu_us=(\d+) one_core_pct=([.0-9]+) mem_B=(\d+) end_B=(\d+) sampled_max_B=(\d+)',result,re.M)
    assert [fields[0] for fields in measured]==[b'idle',b'load']
    for label,elapsed,usage,percent,start,end,peak in measured:
        assert int(elapsed)>0 and int(usage)>0 and int(peak)>=int(start)>0
        record[label.decode()]=[int(elapsed),int(usage),float(percent),int(start),int(end),int(peak)]
    limited,=re.findall(rb'load_records=200 limited=(\d+)',result)
    assert 0<=int(limited)<=200
    assert result.count(b'PASS local_login at=')==2
    assert result.index(b'PASS local_fill at=')<result.index(b'PASS local_load at=')
    record['marker_deltas_ms']=[int(v) for v in re.findall(rb'peer=matched delta_ms=(-?[0-9]+)',result)]
    record['limited']=int(limited)
    def at(name):
        stamp,=re.findall(b'^'+name+rb' [^\n]*?at=([0-9.]+)',result,re.M)
        return float(stamp)
    restored=at(b'up')
    assert restored-at(b'down')>=20
    record['down_s']=round(restored-at(b'down'),3)
    record['after_up_s']={}
    for name in ('renew','dns_return','local_rejoin','local_wifi_ssh','apt_return'):
        if name=='apt_return' and mode=='untrusted':
            continue
        delta=round(at(b'PASS '+name.encode())-restored,3)
        assert delta>=0
        record['after_up_s'][name]=delta
    # Do not treat the absent ARM64 sudo fixture as a working operator sudo.
    assert b'SKIP sudo fixture' in result and b'SKIP sudo_login fixture' in result
    assert b'RESULT CT1 '+(b'PASS' if mode=='full' else b'FAIL')+b' stage=serving' in result
    assert result.index(b'PASS local_before')<result.index(b'boot=third')<result.index(b'PASS local_after')
    latency,=re.findall(rb'^commands=200 p50_us=(\d+) p95_us=(\d+) p99_us=(\d+)$',result,re.M)
    assert sorted(map(int,latency))==list(map(int,latency))
    if mode=='untrusted':
        expected.update({b'update',b'tree',b'throughput',b'apt_return'})
        assert b'FAIL update value=100 limit=0' in result
        errors=data.split(b'END CT1\nDiagnostics\n',1)[1]
        block=errors.split(b'check=update value=100 limit=0\n',1)[1].split(b'check=tree ',1)[0]
        assert b'certificate verify failed' in block and b'0A000086' in block
        assert 0<len(block.splitlines())<=15 and not re.search(rb'(?:\d+[.]){3}\d+',block)
    else:
        for stage in (b'update',b'tree',b'throughput',b'apt_return'):
            assert b'PASS '+stage+b' at=' in result
        assert b'certificate verify failed' not in data
        assert b'download bytes=20120232 ms=' in result and b'KiB_s=' in result
        assert b'tree v2.2.1' in data
    assert set(re.findall(rb'^FAIL (\w+) ',result,re.M))==expected
    if mode=='full':
        when,=re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=T due=552',raw)
        assert 552<=float(when)<553 and raw.count(b'Y2Q_MODEL write')==1
        assert raw.count(b'Restarting system')==1
        record['seconds']=float(when)
    record['expected_refusals']=sorted(name.decode() for name in expected)
    return record

def readback(raw):
    # The fault cannot occur until /init has run. Preserve raw timestamps
    # and independently measure how long the guardian took after the hazard.
    assert not any(v in raw for v in (b'H0_ERROR',b'Kernel panic',b'BUG:',b'WARNING:',b'Oops:'))
    def stamp(marker):
        value,=re.findall(rb'\[\s*([\d.]+)\] '+marker,raw)
        return float(value)
    armed=stamp(b'Y2Q guardian armed cpu=0')
    init=stamp(b'Run /init as init process')
    start=stamp(b'Y2Q_OFF start after mux')
    fault=stamp(b'Y2Q_OFF danger reason=unverified')
    stop=stamp(b'Y2Q return cause=B due=354')
    assert raw.count(b'Y2Q_MODEL write')==1 and raw.count(b'Restarting system')==1
    assert armed<init<start<=fault<stop
    assert 0<=stop-fault<.2,stop-fault
    assert b'Y2Q_OFF result=unverified' in raw
    return dict(init_s=init,return_s=stop,delay_ms=round((stop-fault)*1000,3),
                log_sha256=hashlib.sha256(raw).hexdigest())


def time_for_check(case,t):
    if case!='p-readback':
        return t
    assert primary['return_s']==t
    # Apply the CT2 6..8 s window after subtracting only the measured
    # additional unpack time. Bound that cost too. Check the unadjusted
    # 6..8 s window at a second CPU speed below.
    extra=primary['init_s']-baseline['init_s']
    assert 0<extra<1,extra
    return t-extra


if __name__=='__main__':
    if len(sys.argv)>2:
        for mode in sys.argv[2:]:
            print(mode,verify(mode))
    else:
        original=Path(__file__).resolve().parents[2]/'ct1/tests/results.py'
        prefix=original.read_text().split("for mode in ['ct-fast','ct']:")[0]
        baseline=readback((d.parent/'s20plus-y2q-ct2-20261224/vm-p-readback/console.log').read_bytes())
        assert baseline['log_sha256']=='6bf50fc226cc06deda289a0fe9393f70d90c48c935895f4e0d205cfaa7f2f8f6'
        primary=readback((d/'vm-p-readback/console.log').read_bytes())
        alternate=readback((d/'vm-readback-clock/console.log').read_bytes())
        assert 6<=alternate['return_s']<8
        assert (d/'clock.log').read_text().startswith('p-readback complete')
        hook="exec(compile(body,"
        assert prefix.count(hook)==1
        prefix=prefix.replace(hook,"assert body.count('lo<=t<hi')==1\nbody=body.replace('lo<=t<hi','lo<=time_for_check(case,t)<hi')\n"+hook)
        exec(compile(prefix,str(original),'exec'))
        checks['p-readback'].update(primary)
        checks['readback-clock']=alternate
        print('readback raw_s',primary['return_s'],'after_fault_ms',primary['delay_ms'],
              'alternate raw_s',alternate['return_s'],'after_fault_ms',alternate['delay_ms'])
        for mode in ('offline','no-lease','untrusted','full'):
            assert ('tls-'+mode+' complete') in (d/f'tls-{mode}.log').read_text()
            checks[mode]=verify(mode)
        (d/'guest-results.json').write_text(json.dumps(checks,indent=2)+'\n')
        print('guest checks',len(checks),'normal timer',checks['normal']['seconds'],'container',checks['full']['seconds'])
