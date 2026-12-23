"""Low-priority host work with per-job disk monitoring and a shared stop marker."""
import os
from pathlib import Path
import shutil
import signal
import subprocess as sp
import sys
import time

d = Path(os.environ['D'])
marker = d/'DISK_STOP'


def budget(measure=True):
    free = shutil.disk_usage(d).free
    if free < 18*2**30:
        return f'check=free_bytes value={free} min={18*2**30}'
    if measure:
        roots = [d,Path(os.environ['A']),Path(os.environ['C']),Path(os.environ['A']).with_name('s20-u7cw')]
        # Kbuild renames .tmp files during the walk. A disappeared entry
        # has no blocks to count. Treat other errors as a failed measurement.
        result = sp.run(['du','-s','-B1',*(p for p in roots if p.exists())],
                        capture_output=True,text=True,env=dict(os.environ,LC_ALL='C'))
        errors = result.stderr.splitlines()
        if result.returncode and (not errors or any('No such file or directory' not in line for line in errors)):
            return f'check=disk_scan value={result.returncode} limit=0'
        used = sum(int(row.split()[0]) for row in result.stdout.splitlines())
        if used > 13_000_000_000:
            return f'check=generated_bytes value={used} limit=13000000000'


def stop(reason):
    marker.write_text(reason+'\n')
    sys.exit(reason)


if marker.exists():
    sys.exit(marker.read_text())
if reason := budget():
    stop(reason)
proc = sp.Popen(['nice','-n','15',*sys.argv[1:]],start_new_session=True)
i = 0
while proc.poll() is None:
    if reason := budget(i%10==0):
        os.killpg(proc.pid,signal.SIGTERM)
        proc.wait()
        stop(reason)
    time.sleep(1)
    i += 1
sys.exit(proc.returncode)
