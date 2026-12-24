"""The six-hour controls stop sending pulses after cooling has recovered."""
from pathlib import Path
import sys

base=Path(__file__).resolve().parents[1]/'base_v13/tests'
sys.path.insert(0,str(base))
guest=base/'guest.py'
code=guest.read_text()
assert sys.argv[2:]==['cooled'] and code.count("else str(cap))")==1
# Run the full 40-second episode, then stop only the simulated USB client.
code=code.replace("else str(cap))","else '675')")
exec(compile(code,str(guest),'exec'),{'__file__':str(guest)})
