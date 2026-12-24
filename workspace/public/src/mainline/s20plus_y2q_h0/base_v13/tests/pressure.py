"""Accelerated VM-only pressure. Run in the disposable container after the count test."""
import errno
import os
from pathlib import Path
import subprocess as sp
import time


def pid(unit):
    val=sp.check_output(['systemctl','show','-p','MainPID','--value',unit],text=True).strip()
    assert int(val)>1
    return val


def full(path):
    # Require a separate small tmpfs. No load on a disk, /run or the root.
    info=os.statvfs(path.parent)
    assert info.f_blocks*info.f_frsize==8<<20
    with path.open('xb',buffering=0) as out:
        try:
            for _ in range(2050):
                out.write(bytes(4096))
            raise RuntimeError('not full')
        except OSError as exc:
            assert exc.errno==errno.ENOSPC
    assert os.statvfs(path.parent).f_bavail==0


units=['honey-app','honey-proxy','ct-ssh','systemd-journald']
original=[pid(u) for u in units]
# Rotate actual journal files before applying bounded ENOSPC.
for i in range(6):
    sp.run(['journalctl','--rotate'],check=True,timeout=6)
journal=Path('/run/log/ct4-VM-only')
sealed=Path('/var/lib/hdlogs/data/logs/ingest/requests-20260101-20260101T000000000000Z-20260101T000001000000Z.sealed.jsonl')
try:
    full(sealed)
    full(journal)
    with open('/report','a') as out:
        out.write('pressure=full\n')
    for _ in range(35):
        if Path('/pressure-checked').is_dir():
            break
        time.sleep(1)
    assert Path('/pressure-checked').is_dir()
    assert original==[pid(u) for u in units]
    assert not sealed.exists()
finally:
    journal.unlink(missing_ok=True)
    sealed.unlink(missing_ok=True)
print('ENOSPC_BOTH_UNITS_STABLE')
