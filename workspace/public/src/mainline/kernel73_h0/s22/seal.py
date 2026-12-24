"""Run 22 delivery format, with the normal offline station and one-member checks."""
import os
from pathlib import Path
import sys

r, main, src = (Path(os.environ[k]) for k in ('R','M','S'))
sys.path.insert(0,str(src))
import server4
import watch
import delivery

work = r/'workspace/private/scratch/server473/s22'
dest = r/'workspace/private/outputs/compare73-g0q'
delivery.WORK, delivery.LEAN = work, work/'lean'
delivery.READERS = server4.base.SRC/'scripts/revalidation'
lean, peer = delivery.reader()
release = (work/'kernel-build/include/config/kernel.release').read_text().strip()
module = work/'kbuild/g0q_wdt_lifecycle.ko'
watch.check(module,release)
ram = server4.sk.unpack((work/'capped/board-final/init.cpio.gz').read_bytes())
for name,valid in [('registration',ram['reg.ko'][0]==module.read_bytes()),
                   ('run22_init',server4.sha(work/'capped/board-final/init')==
                    '1bb148c0c828d3cb034b7d1e5a10ae7eef794018123da77485aa4151765305b3')]:
    if not valid:
        raise ValueError(f'check={name} value=mismatch limit=identical')
delivery.create(work/'capped/board-final',work/'carrier/package',dest,peer.station.ARMED_STUDY)
fields = delivery.read(dest/'station-fields.json')
old = delivery.read(main/'workspace/private/outputs/s22plus-lean-images/server4/task.json')
for key in ('boot_sha256','ap','station'):
    if fields[key] == old[key]:
        raise ValueError(f'check=fresh_{key} value=reused limit=distinct')
# The importer creates task.json in the receiving checkout. Do not collide with it.
template = {k:old[k] for k in ('target','scope','recovery_evidence','min_battery_pct')}
delivery.check(template | fields)
print('run 22 task fields and station replay PASS')
