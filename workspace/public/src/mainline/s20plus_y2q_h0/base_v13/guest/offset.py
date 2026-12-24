"""Read-only follow-up. Do not step the clock again."""
from pathlib import Path
import time
import nettime

try:
    base, count, spread = nettime.collect(nettime.floor(int(Path('/etc/build-epoch').read_text())))
    print((base+nettime.boot()-time.time_ns())//1_000_000)
except (ValueError, OSError) as exc:
    print(exc if isinstance(exc,ValueError) else 'check=clock value=error limit=quorum')
    raise SystemExit(1)
