"""Drive the packaged lab commands in Debian1's timeout-bounded ARM64 guest."""
from pathlib import Path
import json
import os
import re
import sys

here = Path(__file__).resolve().parent
base = here.parent/'debian1'
sys.path.insert(0,str(base))
import ramdisk as r

d = r.d
case = sys.argv[5]
failures = dict(**{'hold-failed':'hold-failed'},pstate='hold-failed',xo='disp-xo',clocks='gcc-clock',gdsc='gdsc',byte='byte',busy='busy',dual='not-sole-intf1',
                ar='drain-readback',drain='drain-timeout',loss='byte',timeout='tx-timeout',
                error='tx-error',stale='stale-done')
login = case == 'ssh'
assert case in set(failures) | {'live','ssh','no-vote','expire','steady','adc-hot','gauge','adc-old','idle','blind'}
log = d/('vm-'+case)
fixture = (base/'fixture.py').read_text()
assert "['timeout','-k','4','105'" in fixture
fixture = fixture.replace("login = case in ('lan','absent','unit','wifi-fail')",
                          "put(dt,'/','lab,panel-'+case)\nlogin = case == 'ssh'")
script = '''
set -e
export PATH=/usr/bin:/bin
refuse() { if "$@"; then echo H0_ERROR-order; exit 1; fi; }
refuse panel off
refuse panel confirm-dark
refuse panel idle
refuse panel hold
refuse heartbeat
echo ORDER_OK
'''
if case in ('no-vote','hold-failed','pstate'):
    script += 'refuse panel read\nrefuse panel off\n'
    if case=='no-vote':
        script += 'panel hold\nrefuse panel hold\nrefuse panel off\npanel read\npanel off\nrefuse panel hold\n'
    else:
        script += 'refuse panel hold\nrefuse panel hold\nrefuse panel off\n'
elif case in ('clocks','gdsc','xo','byte','busy','dual'):
    script += 'refuse panel read\nrefuse panel off\nrefuse panel confirm-dark\nrefuse heartbeat\n'
elif case in failures:
    script += 'panel read\nrefuse panel off\nrefuse panel off\nrefuse panel confirm-dark\nrefuse heartbeat\n'
else:
    script += 'panel read\npanel off\nrefuse panel off\nrefuse panel read\nrefuse heartbeat\n'
    if case != 'blind':
        script += 'panel confirm-dark\nsleep 2\n'
        script += 'refuse heartbeat\n' if case == 'adc-old' else 'heartbeat\n'
script += 'status\necho PANEL_TEST_OK\n'
if case in ('expire','steady','adc-hot','gauge','blind'):
    script += '''while true; do
  read up rest < /proc/uptime
  [ "${up%.*}" -lt LIMIT ] || exit 0
  heartbeat 2>/dev/null || :
  sleep 10
done
'''.replace('LIMIT','551' if case == 'expire' else '3552')
if login:
    fixture = fixture.replace('    with (o/\'ssh.out\')', '    script += '+repr('\n'+script)+'\n    with (o/\'ssh.out\')')
else:
    extra = '''    if (action==4) {
        REQUIRE(setgid(1000)==0 && setuid(1000)==0);
        execl("/bin/sh", "sh", "-c", TEST_SCRIPT, NULL);
        _exit(127);
    }
'''.replace('TEST_SCRIPT',json.dumps(script))
    fault = (base/'fault.inc').read_text().replace('    if (action==3)',extra+'    if (action==3)')
    fixture = fixture.replace("(here/'fault.inc').read_text()",repr(fault))
exec(compile(fixture,str(base/'fixture.py'),'exec'),dict(__file__=str(base/'fixture.py'),__name__='__main__'))
console = (log/'console.log').read_bytes()
output = (log/'ssh.out').read_bytes() if login else console
assert not any(x in console+output for x in (b'H0_ERROR',b'Kernel panic',b'BUG:',b'WARNING:',b'Oops:'))
assert b'ORDER_OK' in output and b'PANEL_TEST_OK' in output and b'input_uA=570000' in output
reason = failures.get(case,'host-complete')
assert b'panel='+reason.encode()+b' ' in output
count = {'timeout':1,'error':2}.get(case,0 if case in failures else 3)
assert console.count(b'Y2Q fifo bytes=') == count
if count == 3:
    assert b'trigger=3 completed=3' in output
    assert b'confirmed=1' in output or case in ('blind','no-vote')
if login:
    assert (log/'http.out').read_bytes().endswith(b'resident-ok\n') and (log/'denied').exists()
else:
    assert console.count(b'Y2Q_MODEL write')==console.count(b'Restarting system')==1
    ts,cause,due = re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=(.) due=(\d+)',console)[0]
    t = float(ts)
    if case=='expire':
        assert 570 <= t < 582 and int(due)==3552
    elif case=='gauge':
        assert cause==b'T' and 575<=t<577 and int(due)==3552
    elif case=='adc-hot':
        assert cause==b'B' and 575<=t<577 and int(due)==3552
    else:
        expect = 3552 if case=='steady' else 552
        assert int(due)==expect and cause==b'T' and expect<=t<expect+.2
    print(case,reason,count,t,cause.decode())
