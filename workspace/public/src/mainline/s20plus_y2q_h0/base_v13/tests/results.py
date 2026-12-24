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
    assert not any(marker in raw for marker in (b'Kernel panic',b'BUG:',b'WARNING:',b'Y2Q_OFF danger'))
    if mode=='soak':
        assert cap==1800 and b'VIRTUAL_DARK_ADMITTED' in raw and b'Y2Q extended to 1800' in raw
    else:
        assert b'Y2Q extended' not in raw
    data=raw.replace(b'\r',b'')
    if mode!='no-lease':
        for item in (b'kptr_restrict=2',b'dmesg_restrict=1',b'io_uring_disabled=absent',b'perf_event_paranoid=absent',b'modprobe=absent'):
            assert item in data,item
    record=dict(log_sha256=hashlib.sha256(raw).hexdigest())
    assert b'ACM_CT_RESULT pass='+str(int(mode in ('full','soak'))).encode() in data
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
                  'devpts','config_ro','nofile','detached','proc_masks','ssh_config','io_uring_setup','io_uring_enter',
                  'io_uring_register','open_tree','move_mount','mount_setattr','clone3','unshare','clone',
                  'module','parent_limit','sysctl','sysrq','sysfs','remount','panel','heartbeat',
                  'return','station','usb','mux','watchdog','charger','pid1_protected'):
        match=re.findall(rb'^check='+check.encode()+rb' [^\n]*ok=(\d)',data,re.M)
        assert match and set(match)=={b'1'},check
    for word in (b'WRITES_DENIED',b'Y2Q_OFF result=off_verified',b'oom_kill 1'):
        assert word in data,word
    result=data.rsplit(b'CT1 start image=v13\n',1)[1].split(b'END CT1\n',1)[0]
    assert result.count(b'init_reaped=1')==2
    for phase in (b'first',b'second',b'third'):
        assert b'boot='+phase+b' outer_uptime_s=' in result and b'done='+phase in result
    expected=set()
    required=b"""clock containment ssh dns local_login local_banner before after journal journal_return app app_return retained
        local_before local_after ssh_return local_rejoin local_wifi_ssh wait_wifi wait_load renew down usb_local route dns_return
        ssh_local rejoin records local_load local_latency pressure local_fill fill_record"""
    for name in required.split():
        assert re.search(rb'^PASS '+name+rb'(?: |$)',result,re.M),name
    assert len(result)+len(b"CT1 start image=v13\nEND CT1\n")<=8192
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
    assert b'RESULT CT1 '+(b'PASS' if mode in ('full','soak') else b'FAIL')+b' stage=serving' in result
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
    if mode in ('full','soak'):
        target=1800 if mode=='soak' else 552
        (when,due),=re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=T due=(\d+)',raw)
        assert int(due)==target and target<=float(when)<target+1
        assert raw.count(b'Y2Q_MODEL write')==raw.count(b'Restarting system')==1
        record['seconds']=float(when)
        if cap==1800:
            table=data.split(b'LIGHT_SAMPLE\n',1)[1]
            samples=re.findall(rb'^([0-9]+) ([0-9]+) ([0-9]+|unknown) ([0-9]+) ([0-9]+) (-?\d+) (\d+) (\d+)$',table,re.M)
            record['light']=[]
            for tick,row in zip(range(300,target,300),samples,strict=True):
                # model.h with panel-steady always withholds input current,
                # independently of one missed required sample after 575 s.
                current=b'unknown' if mode=='soak' else b'570000'
                assert row[2]==current,(tick,row[2],current)
                if mode=='soak':
                    assert b'Y2Q_SIM missed telemetry once' in raw
                now,peak,mem,drops,offset,ssh,http=map(int,row[:2]+row[3:])
                assert tick<=now<=tick+1 and peak>0 and mem>0 and drops>=1 and ssh==http==0,row
                record['light'].append([now,peak,current.decode(),mem,drops,offset,ssh,http])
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
    # Pinned CT2 console 6bf50fc226cc, same simulated clock.
    extra=primary['init_s']-3.721187
    assert 0<extra<1,extra
    return t-extra



cap=int((d/'duration').read_text())
if len(sys.argv)>2:
    for mode in sys.argv[2:]:
        print(mode,verify(mode))
    sys.exit()

pair=json.loads((d/'packaged/pair.json').read_text())
if cap==552:
    times={'normal':552,'crash':552,'freeze':552}
    early={'hot':('H',8,9),'missing':('L',20,21),'p-readback':('B',6,8),'p-changed':('B',10,12)}
    live={'ssh','wifi-fail','radio'}
    primary=readback((d/'vm-p-readback/console.log').read_bytes())
    alternate=readback((d/'vm-readback-clock/console.log').read_bytes())
    assert 6<=alternate['return_s']<8
else:
    assert cap==1800
    times=dict.fromkeys('normal blind noadmit invalid-cap soc-high cell-high'.split(),552)
    times.update(steady=cap,cooled=cap)
    early={'adc-hot':('B',575,579),'adc-lost':('T',575,579),
           'minimum':('T',560,561),'sustained':('T',620,621),'expire':('T',570,581)}
    live={'ssh'}
checks={}
for case in sorted(set(times)|set(early)|live):
    f = d/('vm-'+case)
    log = (f/'console.log').read_bytes()
    assert not any(v in log for v in (b'H0_ERROR',b'Kernel panic',b'BUG:',b'WARNING:',b'Oops:')),case
    assert log.index(b'Y2Q guardian armed cpu=0') < log.index(b'Y2Q_BASE thermal start')
    if case in ('normal','crash','freeze','radio','ssh','wifi-fail','glitch'):
        prefix = b'S20PLUS_Y2Q_MAINLINE_V1 id='+pair['nonce'].encode()+b' pid=1 timer=1 '
        assert b'H0_ACM_END' in log and prefix in log,case
        assert log.index(b'Y2Q_OFF result=off_verified') < log.index(b'resident-ssh.service')
    if case in ('ssh','wifi-fail'):
        out = (f/'ssh.out').read_bytes()
        assert out.startswith(b'1000\nsystemd\nprotected\n') and b'charging_enabled=0' in out
        assert (f/'http.out').read_bytes().endswith(b'resident-ok\n') and (f/'denied').exists()
        if case == 'ssh':
            assert b'cpu=0 KiB=65536' in out and out.count(b'verify=ok') == 15
        # Both before and after the panel command suite, or once for failed WLAN.
        reports = out.split(b'policy0 kHz=')
        assert len(reports) == (3 if case == 'ssh' else 2)
        for report in reports[:-1]:
            sensors = re.findall(rb'^y2q-tsens0-(\d+) mC=\d+',report,re.M)
            assert sorted(map(int,sensors)) == list(range(1,15))
    if case in ('soc-high','cell-high','steady','gauge'):
        assert log.count(b'Y2Q_SIM mode=14 post=1') == 1
        assert b'Y2Q_OFF result=off_verified' in log
        assert b'status=0080 soc256=' in log
    if case in ('soc-high','cell-high'):
        why = b'soc' if case == 'soc-high' else b'voltage'
        assert b'extension='+why in log and b'power_block='+why in log
        assert b'admitted=1' not in log and b'confirmed=1 admitted=0 adc_valid=1' in log
        assert (b'soc256=25626' if case == 'soc-high' else b'uv=4350000') in log
    if case in ('steady','expire','gauge'):
        assert b'Y2Q extended to 1800' in log and b'status=0080 soc256=25603' in log
    if case == 'steady':
        assert b'H0_SKIPPED_ONE_PULSE' in log and b'Y2Q_SIM missed telemetry once' in log
        assert b'input_uA=unknown power_block=none' in log
    if case == 'adc-sid':
        assert b'Y2Q battery sid4-id' in log and b'admitted=1' not in log
    if case == 'high-row':
        assert b'level=0 cap=1920000' in log and b'request kBps=8367636/9599713/51609600' in log
        assert b'kBps=1804000/' in log.split(b'request kBps=8367636/')[-1]
    if case == 'glitch':
        assert b'invalid=0000' in log.split(b'invalid=0200')[1] and b'confirmed hot' not in log
    if case == 'radio':
        assert all(x in log for x in (b'VM_JOIN_ENTERED',b'VM_BSS',b'VM_SUPPLICANT',b'Y2Q station attach=0',b'Y2Q scan_end=1'))
    if case == 'normal':
        assert b'mismatch=0 released_pages=512' in log and b'Y2Q_BW ready' in log
    if case == 'throttle':
        assert b'level=5 cap=300000' in log and b'level=0 cap=1804800' in log
    for name, token in {'crash':b'Caught <SEGV>', 'freeze':b'VM_STOPPED systemd','init-hang':b'VM_STOPPED init',
                        'p-readback':b'result=unverified','p-changed':b'result=off_verified','p-entry-off':b'already_off',
                        'bw-fail':b'Y2Q_BW disabled','l3-fail':b'Y2Q_BW disabled','stuck-freq':b'cpufreq blocked',
                        'bad-row':b'cpufreq result=-','adc-old':b'extension=battery-temperature',
                        'wifi-fail':b'VM_STATES=active active active failed active'}.items():
        if name == case:
            assert token in log,case
    item = dict(log_sha256=hashlib.sha256(log).hexdigest())
    if case not in live:
        assert log.count(b'Y2Q_MODEL write') == 1,case
        if case == 'lost-write':
            assert b'physical recovery required' in log and b'Restarting system' not in log
        else:
            assert log.count(b'Restarting system') == 1,case
            stamp, reason, due = re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=(.) due=(\d+)',log)[0]
            t = float(stamp)
            item.update(seconds=t,reason=reason.decode(),due=int(due))
            if case in times:
                assert reason == b'T' and int(due)==times[case] and 0 <= t-int(due)<.2,(case,t)
            else:
                code,lo,hi = early[case]
                assert reason.decode()==code and lo<=time_for_check(case,t)<hi,(case,t)
    checks[case] = item

    if case=='ssh':
        if cap==552:
            assert b'CT1 start' in out and b'extension=duration' in out and b'admitted=1' not in out
        else:
            assert b'confirmed=1 admitted=1' in out
    if case in ('steady','cooled','minimum','sustained','expire'):
        assert item['due']==cap and b'verdict=unknown human=dark' in log
        assert b'Y2Q shadow dpu_quiet=1' in log
    if case in ('minimum','sustained'):
        assert b'Y2Q stay return check=cooling' in log
    if case=='cooled':
        assert b'level=0 ' in log.split(b'Y2Q_LIMIT domain=0 level=4 ')[1]
    if case=='blind':
        assert b'human=lit' in log and b'Y2Q extended' not in log
    if case=='noadmit':
        assert b'confirmed=1 admitted=0' in log and b'Y2Q extended' not in log
    if case=='invalid-cap':
        assert b'extension=duration' in log and b'Y2Q extended' not in log
    assert (d/f'test-{case}.log').read_text().startswith(case+' complete')
if cap==552:
    checks['p-readback'].update(primary)
    checks['readback-clock']=alternate
for mode in (('offline','no-lease','untrusted','full') if cap==552 else ('full','soak')):
    assert 'tls-'+mode+' complete' in (d/f'tls-{mode}.log').read_text()
    checks[mode]=verify(mode)
(d/'guest-results.json').write_text(json.dumps(checks,indent=2)+'\n')
print('PASS',len(checks),'guest cases, normal timer',checks['normal']['seconds'])
