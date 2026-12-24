"""Base v1 guest controls and refusal cases. One bounded VM per case."""
from pathlib import Path
import fcntl
import json
import os
import re
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
base = here
sys.path.insert(0,str(here.parent))
import ramdisk as r

case = sys.argv[2]
p = r.d
log = p/('vm-'+case)
from slot import acquire
slot = acquire()

ADC = {'adc-old':'stale','adc-stuck':'entry-busy','adc-open':'out-of-table','adc-cold':'cold',
       'adc-sid':'sid4-id','adc-fault':'fault','adc-slow':'ok','adc-quiet':'ok','adc-glitch':'ok','adc-lost':'bus',
       'adc-warm':'hot','adc-hot':'hot','sense':'ok'}
REFUSED = {k for k,v in ADC.items() if v not in ('ok','bus','hot')}
POWER_REFUSED = {'soc-high':'soc', 'cell-high':'voltage'}


def once(text, old, new):
    assert text.count(old)==1,old
    return text.replace(old,new)


cap=int((p/'duration').read_text())
fixture = (base/'fixture.py').read_text()
if cap>552:
    value=21601 if case=='invalid-cap' else cap
    fixture=once(fixture,"heap = '/reserved",f"put('-tu',dt,'/','samsung,server-seconds','{value}')\nheap = '/reserved")
if case=='readback-clock':
    case='p-readback'
    fixture=once(fixture,"case = sys.argv[2]", "case = 'p-readback'")
    fixture=once(fixture,"o = d/('vm-'+case)","o = d/'vm-readback-clock'")
    fixture=once(fixture,'shift=2,sleep=off','shift=1,sleep=off')
assert "['timeout','-k','4','105'" in fixture
baseline = ('normal crash freeze init-hang no-udc no-enumeration stuck wet throttle mismatch p-entry-off '
            'hot missing never p-readback p-changed no-pon write-fail lost-write hot-lost absent unit wifi-fail lan radio bw-fail l3-fail bad-row stuck-freq high-row invalid glitch').split()
negative = dict(clocks='gcc-clock',ahb='gcc-clock',gdsc='gdsc',xo='disp-xo',byte='byte',busy='busy',
                dual='not-sole-intf1',**{'gcc-read':'gcc-read','xo-loss':'gcc-xo'})
failed = dict(ar='drain-readback',drain='drain-timeout',loss='byte',timeout='tx-timeout',
              error='tx-error',stale='stale-done')
vote = {'no-vote','observed','ccf','pstate','hold-failed','attach','late'}
positive = {'cooled','minimum','sustained','invalid-cap','live','idle','ssh','steady','expire','gauge','adc-hot','blind','noadmit'} | set(ADC) | set(POWER_REFUSED)
if case not in baseline:
    assert case in set(negative)|set(failed)|vote|positive|{'spin','read-only'}
    # The retained VM DT was built for one CPU. Add the second PSCI CPU and its timer PPIs.
    fixture = once(fixture,"login = case in ('lan','absent','unit','wifi-fail')", """
put(dt,'/','lab,panel-'+case)
core='/cpus/cpu-map/socket0/cluster0/core1'
put('-c',dt,core)
put('-tx',dt,core,'cpu','8102')
put('-c',dt,'/cpus/cpu@1')
put('-tx',dt,'/cpus/cpu@1','phandle','8102')
put('-tx',dt,'/cpus/cpu@1','reg','1')
put('-ts',dt,'/cpus/cpu@1','compatible','arm,cortex-a57')
put('-ts',dt,'/cpus/cpu@1','device_type','cpu')
for n in ('0','1'):
    put('-ts',dt,'/cpus/cpu@'+n,'enable-method','psci')
put('-tx',dt,'/timer','interrupts','1','d','304','1','e','304','1','b','304','1','a','304')
login = case=='ssh'
""")
    fixture = once(fixture,'*virt.qemu(),','*virt.qemu(),"-smp","2",')
    script = '''
set -e
export PATH=/usr/bin:/bin
refuse() { if "$@"; then echo H0_ERROR-order; exit 1; fi; }
refuse panel off
refuse panel confirm-dark
refuse panel admit
refuse panel idle
refuse panel hold
refuse heartbeat
klog 3
klog 2000 | grep -q 'Y2Q guardian armed'
refuse klog 2001
refuse klog 0
refuse klog x
if dmesg -C 2>/dev/null; then echo H0_ERROR-clear; exit 1; fi
if head -c 1 /dev/kmsg 2>/dev/null; then echo H0_ERROR-kmsg; exit 1; fi
echo ORDER_OK
'''
    if case=='read-only':
        fixture = once(fixture,"put(dt,'/','lab,panel-'+case)","put(dt,'/','lab,panel-observed')")
        script = '''set -e
export PATH=/usr/bin:/bin
if panel read; then echo H0_ERROR-unexpected-live; exit 1; fi
memlat 0 64
echo ORDER_OK
'''
    elif case=='spin':
        # Avoid a TCG vCPU handoff on each YIELD in the million udelay(1)
        # iterations of smp_send_stop. Keep synchronous console delivery
        # when CPU1 can no longer service printk irq_work.
        fixture = once(fixture,'console=ttyAMA0 ','console=ttyAMA0 earlycon keep_bootcon ')
        fixture = once(fixture,'shift=2,sleep=off','shift=5,sleep=off')
        fixture = once(fixture,"'4','105'","'4','210'")
        fixture = once(fixture,'guest.wait(timeout=113)','guest.wait(timeout=218)')
        script += 'while read up rest < /proc/uptime && [ "${up%.*}" -lt 535 ]; do sleep 1; done\nrefuse panel read\n'
    elif case in vote:
        script += 'refuse panel read\nrefuse panel off\n'
        if case in ('no-vote','observed'):
            script += 'panel hold\nrefuse panel hold\nrefuse panel off\npanel read\npanel off\nrefuse panel hold\n'
        else:
            script += 'refuse panel hold\nrefuse panel hold\nrefuse panel off\n'
            if case in ('attach','late'):
                script += 'sleep 2\nrefuse panel read\nrefuse panel admit\n'
    elif case in negative:
        script += 'refuse panel read\nrefuse panel off\nrefuse panel hold\nrefuse panel confirm-dark\nrefuse heartbeat\n'
    elif case in failed:
        script += 'panel read\nrefuse panel off\nrefuse panel off\nrefuse panel confirm-dark\nrefuse heartbeat\n'
    else:
        if case=='sense':
            script += 'panel sense\nsleep 2\nrefuse panel sense\nrefuse panel admit\nrefuse heartbeat\npanel status\n'
        script += 'panel read\npanel off\nrefuse panel off\nrefuse panel read\nrefuse panel admit\nrefuse heartbeat\n'
        if case=='blind':
            script += 'panel still-lit\nrefuse panel admit\nrefuse heartbeat\n'
        else:
            if case=='adc-warm':
                script += 'status\necho PANEL_TEST_OK\n'
            script += 'panel confirm-dark\nsleep 2\nrefuse heartbeat\n'
            if case=='adc-warm':
                script += 'sleep 5\necho H0_ERROR-hot-ignored\n'
            if case=='adc-glitch':
                script += 'refuse panel admit\nsleep 10\n'
            if cap==552 or case in REFUSED or case in POWER_REFUSED or case=='invalid-cap':
                script += 'refuse panel admit\nrefuse heartbeat\nct1-read\n'
            elif case!='noadmit':
                script += 'panel admit\nrefuse panel admit\nheartbeat\n'
    if case=='ssh':
        script += 'memlat 0 64\nrefuse memlat 9 1\nrefuse memlat 0 3\n'
    script += 'status\necho PANEL_TEST_OK\n'
    if case in ('cooled','sustained','minimum','expire','steady','adc-hot','gauge','blind','noadmit','adc-lost') or case in REFUSED:
        script += '''skipped=0
while true; do
  read up rest < /proc/uptime
  [ "${up%.*}" -lt LIMIT ] || exit 0
  if [ "TEST_CASE" = steady ] && [ "$skipped" = 0 ] && [ "${up%.*}" -ge 600 ]; then
    skipped=1
    echo H0_SKIPPED_ONE_PULSE
  else
    heartbeat 2>/dev/null || :
  fi
  sleep 10
done
'''.replace('TEST_CASE',case).replace('LIMIT','551' if case=='expire' else str(cap))
    if case in ('steady','cooled'):
        fixture = once(fixture,"'4','105'","'4','210'")
        fixture = once(fixture,'guest.wait(timeout=113)','guest.wait(timeout=218)')
    if case=='ssh':
        fixture=once(fixture,"    with (o/'ssh.out')",'    script += '+repr('\n'+script)+"\n    with (o/'ssh.out')")
        fixture=once(fixture,'cwd=o,timeout=24','cwd=o,timeout=48')
    else:
        extra = '''    if (action==4) {
        cpu_set_t one;
        CPU_ZERO(&one);
        CPU_SET(0,&one);
        REQUIRE(!sched_setaffinity(0,sizeof one,&one));
        REQUIRE(setgid(1000)==0 && setuid(1000)==0);
        execl("/bin/sh","sh","-c",TEST_SCRIPT,NULL);
        _exit(127);
    }
'''.replace('TEST_SCRIPT',json.dumps(script))
        fault=once((base/'fault.inc').read_text(),'    if (action==3)',extra+'    if (action==3)')
        fixture=once(fixture,"(here/'tests/fault.inc').read_text()",repr(fault))
exec(compile(fixture,str(base/'fixture.py'),'exec'),dict(__file__=str(base/'fixture.py'),__name__='__main__'))
trace=(log/'console.log').read_bytes()
if case=='spin':
    from spin_trace import events
    trace=events(trace)
assert b'clk: Disabling unused clocks' in trace and b'Not disabling' not in trace and b'genpd: Disabling unused power domains' in trace
assert b'Y2Q guardian armed cpu=0' in trace
if case in baseline:
    sys.exit(0)
assert b'Y2Q display worker cpu=1' in trace
out=(log/'ssh.out').read_bytes() if case=='ssh' else trace
assert not any(x in trace+out for x in (b'H0_ERROR',b'Kernel panic',b'BUG:',b'WARNING:',b'Oops:'))
assert b'ORDER_OK' in out and b'PANEL_TEST_OK' in out
if case == 'steady':
    assert b'input_uA=unknown power_block=none' in out
    assert b'Y2Q_SIM missed telemetry once' in trace and b'H0_SKIPPED_ONE_PULSE' in trace
else:
    assert b'input_uA=570000' in out
if case in POWER_REFUSED:
    block = POWER_REFUSED[case].encode()
    assert b'extension='+block+b'\r' in out or b'extension='+block+b'\n' in out
    assert b'power_block='+block in out and b'admitted=1' not in out
    assert b'confirmed=1 admitted=0 adc_valid=1' in out and b'Y2Q extended' not in trace

reason = negative.get(case,failed.get(case,'host-complete'))
if case=='read-only':
    reason='mmcx-unproven'
    assert b'00000001,80000000,00004221,80004220,80000002 cc_read=0' in out
    assert b'trigger=0 completed=0' in out and b'Y2Q fifo' not in trace
    assert b'cpu=0 KiB=65536' in out and out.count(b'verify=ok')==15
if case in ('ccf','pstate','hold-failed'): reason='hold-failed'
if case in ('attach','late','spin'): reason='worker-timeout'
assert b'panel='+reason.encode()+b' ' in out,reason
if case=='observed':
    assert b'gcc_ahb_xo_hf_sf_qmip=00000001,80000000,00004221,80004220,80000002 cc_read=0' in out
    assert b'gcc_ahb_xo_hf_sf_qmip=00000001,00000001,00004221,80004220,80000002 cc_read=10' in out
if case=='spin':
    assert b'Y2Q simulated unresponsive cpu=1' in trace and b'failed to stop secondary CPUs' in trace
if case=='noadmit':
    assert b'confirmed=1 admitted=0 adc_valid=1' in out and b'Y2Q extended' not in trace
if case=='ssh':
    assert b'cpu=0 KiB=65536' in out and out.count(b'verify=ok')==15
    assert (log/'http.out').read_bytes().endswith(b'resident-ok\n') and (log/'denied').exists()
else:
    assert trace.count(b'Y2Q_MODEL write')==trace.count(b'Restarting system directly cpu=0')==1
    t = float(re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=',trace)[0])
    print(case,reason,t)

if case not in ADC:
    sys.exit(0)
log = (Path(sys.argv[1])/('vm-'+case)/'console.log').read_bytes()
want = ADC[case].encode()
assert b'Y2Q battery '+want+b' ' in log,(case,want)
states = re.findall(rb'^adc=(\S+) ',log,re.M)
if case not in ('adc-warm','adc-hot','adc-lost'):
    assert states[-1]==want,states
when,cause,due = re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=(.) due=(\d+)',log)[0]
when = float(when)
if case in REFUSED:
    assert b'Y2Q extended' not in log and cause==b'T' and due==b'552' and 552<=when<552.2
    assert b'admitted=1' not in log and b'extension=battery-temperature' in log and b'adc_valid=1' not in log
if case=='adc-warm':
    assert cause==b'B' and when<60
if case in ('adc-hot','adc-lost'):
    assert cause==(b'B' if case=='adc-hot' else b'T') and int(due)==cap and 575<=when<578.5
if case=='adc-stuck':
    assert b'Y2Q battery timeout ' in log
if case=='adc-glitch':
    assert b'Y2Q battery bus rc=-5' in log and b'confirmed=1 admitted=1 adc_valid=1' in log
print(case,want.decode(),when)
