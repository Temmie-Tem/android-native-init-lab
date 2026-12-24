"""One-shot supervisor service. Only CT4 may step CLOCK_REALTIME."""
from pathlib import Path
import re
import subprocess
import sys


def acquire(floor):
    result=subprocess.run(['/usr/bin/python3','-IB','/nettime.py',floor],
                          timeout=12,stdout=subprocess.PIPE,text=True)
    lines=result.stdout.splitlines()
    for line in lines:
        print(line,flush=True)
    if result.returncode or not lines or not re.fullmatch(
            r'source=ntp peers=[3-6] spread_ms=\d+ step_ms=-?\d+ residual_us=-?\d+', lines[-1]):
        raise RuntimeError('check=utc measured=no_final_quorum limit=success')
    for dst in (Path('/slot/time'),Path('/run/server1.utc')):
        tmp=dst.with_name('.'+dst.name)
        tmp.write_text(lines[-1]+'\n')
        tmp.replace(dst)


if __name__=='__main__':
    acquire(sys.argv[1])
