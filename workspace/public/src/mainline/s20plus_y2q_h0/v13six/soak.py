"""Six virtual hours with real v1.3 units. This observer is VM-only."""
from pathlib import Path
import sys
import subprocess as sp

here = Path(__file__).resolve().parent
tests = here.parent/'base_v13/tests'
sys.path.insert(0, str(tests))
vm = tests/'vm.py'
code = vm.read_text()
assert __debug__ and sys.argv[2:] == ['soak']

def once(old, new):
    global code
    assert code.count(old)==1, old
    code = code.replace(old, new)

# Keep the real 21,600 s timer. Increase only the host wall-clock bounds.
once('==1800','==21600')
once("'4','630'", "'4','5100'")
once('time.monotonic()+625', 'time.monotonic()+5090')
assert code.count('timeout=640')==3
code = code.replace('timeout=640', 'timeout=5110')
pulse=(tests/'vm-pulse').read_text().replace(' -lt 1800',' -lt 21600')
pulse=pulse.replace('    heartbeat\n','''    if [ "${sec%.*}" -ge 3600 ] && [ "${skipped:-0}" = 0 ]; then
        echo H0_SKIPPED_ONE_PULSE
        skipped=1
    else
        heartbeat
    fi
''')
once("(tests/'vm-pulse').read_bytes()",repr(pulse))
# Sample the kernel and cgroup in a separate VM observer. No workload or
# flush between the actual production checks. Keep stdout identifier-free.
observer=(here/'monitor.sh').read_text()
def monitor(source):
    anchor=b'        if [ -f /run/light ]'
    assert source.count(anchor)==1
    result=source.split(anchor)[0]+observer.encode()
    sp.run(['dash','-n'],input=result,check=True)
    return result

once("add('vm-monitor',vm['vm-monitor'][0].replace(b' -lt 2 ]; do sleep 2;',b' -lt 6 ]; do sleep 10;'),0o700)",
     "add('vm-monitor',monitor(vm['vm-monitor'][0]),0o700)")
exec(compile(code,str(vm),'exec'),{'__file__':str(vm),'monitor':monitor})
