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
    assert b'ACM_CT_RESULT pass=0' in data
    if mode=='legacy':
        assert b'0A000086' in data and b'certificate verify failed' in data
        assert b'check=update value=100 limit=0' in data
        return record
    for check in ('uid','cpu','memory','pids','cpu_throttled','fork_limit','memory_signal',
                  'module','parent_limit','sysctl','sysrq','sysfs','remount','panel','heartbeat',
                  'return','station','usb','mux','watchdog','charger','pid1_protected'):
        match=re.findall(rb'^check='+check.encode()+rb' [^\n]*ok=(\d)',data,re.M)
        assert match and set(match)=={b'1'},check
    for word in (b'WRITES_DENIED',b'Y2Q_OFF result=off_verified',b'LOGIN_OK',b'SHELL_200_OK',b'oom_kill 1'):
        assert word in data,word
    result=data.rsplit(b'CT1 start image=ct2\n',1)[1].split(b'END CT1\n',1)[0]
    assert result.count(b'init_reaped=1')==2
    for phase in (b'first',b'second',b'third'):
        assert b'boot='+phase+b' outer_uptime_s=' in result and b'done='+phase in result
    expected={b'sudo_login'}
    for name in b'containment ssh dns service_install service_enable service_start login web_before ssh_return service_return web_after'.split():
        assert b'PASS '+name+b'\n' in result,name
    # Do not treat the absent ARM64 sudo fixture as a working operator sudo.
    assert b'SKIP sudo fixture' in result and b'FAIL sudo_login value=77 limit=0' in result
    assert b'RESULT CT1 FAIL stage=serving' in result
    assert result.index(b'PASS web_before')<result.index(b'boot=third')<result.index(b'PASS web_after')
    latency,=re.findall(rb'^PASS latency commands=200 min_us=(\d+) p50_us=(\d+) p95_us=(\d+) p99_us=(\d+)$',result,re.M)
    assert sorted(map(int,latency))==list(map(int,latency))
    if mode=='untrusted':
        expected.update({b'update',b'tree',b'throughput'})
        assert b'FAIL update value=100 limit=0' in result
        errors=data.split(b'END CT1\nDiagnostics\n',1)[1]
        block=errors.split(b'check=update value=100 limit=0\n',1)[1].split(b'check=tree ',1)[0]
        assert b'certificate verify failed' in block and b'0A000086' in block
        assert 0<len(block.splitlines())<=15 and not re.search(rb'(?:\d+[.]){3}\d+',block)
    else:
        for stage in (b'update',b'tree',b'throughput'):
            assert b'PASS '+stage+b'\n' in result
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

if __name__=='__main__':
    if len(sys.argv)>2:
        for mode in sys.argv[2:]:
            print(mode,verify(mode))
    else:
        original=Path(__file__).resolve().parents[2]/'ct1/tests/results.py'
        prefix=original.read_text().split("for mode in ['ct-fast','ct']:")[0]
        exec(compile(prefix,str(original),'exec'))
        for mode in ('legacy','untrusted','trusted','full'):
            assert ('tls-'+mode+' complete') in (d/f'tls-{mode}.log').read_text()
            checks[mode]=verify(mode)
        (d/'guest-results.json').write_text(json.dumps(checks,indent=2)+'\n')
        print('guest checks',len(checks),'normal timer',checks['normal']['seconds'],'container',checks['full']['seconds'])
