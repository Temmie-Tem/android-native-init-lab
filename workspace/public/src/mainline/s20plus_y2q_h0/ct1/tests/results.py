"""Audit guest evidence independently of the AP/loader test."""
import hashlib
import json
from pathlib import Path
import re
import sys

base=Path(__file__).resolve().parents[2]/'base_v1'
d=Path(sys.argv[1]).resolve()
pair=json.loads((d/'packaged/pair.json').read_text())
times={'normal':552,'crash':552,'freeze':552}
early={'hot':('H',8,9),'missing':('L',20,21),'p-readback':('B',6,8),'p-changed':('B',10,12)}
live={'ssh','wifi-fail','radio'}
checks={}
body=(base/'tests/audit.py').read_text().split('checks = {}\n')[1].split('result = dict(guests=')[0]
body=body.replace("|{'lost-write'}","").replace("r.sha(f/'console.log')","hashlib.sha256(log).hexdigest()")
exec(compile(body,'base-guest-checks','exec'))
for case in checks:
    assert (d/f'test-{case}.log').read_text().startswith(case+' complete')
ssh=(d/'vm-ssh/ssh.out').read_bytes()
assert b'CT1 start' in ssh and b'extension=duration' in ssh and b'admitted=1' not in ssh
for mode in ['ct-fast','ct']:
    raw=(d/f'vm-{mode}/console.log').read_bytes()
    assert b'Kernel panic' not in raw and b'BUG:' not in raw
    for check in ('uid','cpu','memory','pids','cpu_throttled','fork_limit','memory_signal',
                  'module','parent_limit','sysctl','sysrq','sysfs','remount','panel','heartbeat',
                  'return','station','usb','mux','watchdog','charger','pid1_protected'):
        match=re.findall(rb'^check='+check.encode()+rb' [^\n]*ok=(\d)',raw,re.M)
        assert match and set(match)=={b'1'},check
    for word in [b'WRITES_DENIED',b'init_reaped=1',b'boot=first outer_uptime_s=',b'boot=second outer_uptime_s=',
                 b'Y2Q_OFF result=off_verified',b'dns=ok',b'update=ok',b'tree=ok',b'ACM_CT_RESULT pass=1',
                 b'LOGIN_OK',b'pc_login=ok',b'RESULT CT1 PASS',b'oom_kill 1']:
        assert word in raw,word
    assert b'Y2Q extended' not in raw and b'Y2Q_OFF danger' not in raw
    checks[mode]=dict(log_sha256=hashlib.sha256(raw).hexdigest())
    if mode=='ct':
        when,=re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=T due=552',raw)
        assert 552<=float(when)<553 and raw.count(b'Y2Q_MODEL write')==1
        assert raw.count(b'Restarting system')==1
        checks[mode]['seconds']=float(when)
(d/'guest-results.json').write_text(json.dumps(checks,indent=2)+'\n')
print('guest checks',len(checks),'normal timer',checks['normal']['seconds'],'container',checks['ct']['seconds'])
