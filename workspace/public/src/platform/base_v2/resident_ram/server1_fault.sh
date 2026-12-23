set -e
while [ ! -f /home/lab/trigger ]; do sleep .25; done
for unit in honey-app honey-proxy; do
  pid=$(systemctl show --value -p MainPID "$unit.service")
  test "$pid" -gt 1
  grep -E '^(NoNewPrivs|CapEff|Seccomp|Cpus_allowed_list):' /proc/"$pid"/status
  kill -KILL "$pid"
  sleep 4
  for i in $(busybox seq 1 30); do
    sleep .4
    next=$(systemctl show --value -p MainPID "$unit.service")
    if test "$next" -gt 1 && test "$next" != "$pid"; then break; fi
  done
  test "$next" -gt 1
  test "$next" != "$pid"
  echo "RESTARTED $unit $pid $next"
done
sleep 5
python3 -IB - <<'PY'
import os,signal,time
from pathlib import Path
cg=Path('/sys/fs/cgroup/honey.slice/honey-app.service')
# systemd can remove the leaf between SIGKILL and waitpid. The proxy keeps
# the parent slice present and its hierarchical count includes both leaves.
events=cg.parent/'memory.events'
def kills():
    return int(dict(line.split() for line in events.read_text().splitlines())['oom_kill'])
assert kills()==0
assert (cg/'memory.max').read_text().strip()==str(160<<20)
child=os.fork()
if not child:
    Path('/proc/self/oom_score_adj').write_text('1000')
    (cg/'cgroup.procs').write_text(str(os.getpid()))
    os.setgroups([])
    os.setgid(981)
    os.setuid(981)
    buf=[]
    for _ in range(200):
        buf.append(bytearray(1<<20))
        time.sleep(.025)
    os._exit(1)
assert os.waitpid(child,0)[1]==signal.SIGKILL
assert kills()>=1
print('MEMORY_HIT',events.read_text(),flush=True)
PY
for i in $(busybox seq 1 30); do
  sleep .5
  if test -S /run/hdapp/http.sock && systemctl is-active --quiet honey-app && systemctl is-active --quiet honey-proxy; then break; fi
done
test -S /run/hdapp/http.sock
systemctl is-active --quiet honey-app
systemctl is-active --quiet honey-proxy
touch /run/after-oom
echo "AFTER_OOM"
while [ ! -e /home/lab/freeze ]; do sleep .25; done
echo 1 >/sys/fs/cgroup/system.slice/resident-http.service/cgroup.freeze
echo 'RAM frozen HTTP'
