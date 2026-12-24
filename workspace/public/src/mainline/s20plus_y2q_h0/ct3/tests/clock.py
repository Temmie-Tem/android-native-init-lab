"""Independent second TCG clock to distinguish initrd cost from response time."""
from pathlib import Path
import sys

here=Path(__file__).resolve().parents[2]/'base_v1/tests'
sys.path.insert(0,str(here))
sys.path.insert(0,str(here.parent))
from slot import acquire
lock=acquire()
path=here/'fixture.py'
source=path.read_text()
for original,new in [("shift=2,sleep=off","shift=1,sleep=off"),
                     ("o = d/('vm-'+case)","o = d/'vm-readback-clock'")]:
    assert source.count(original)==1
    source=source.replace(original,new)
assert sys.argv[2:]==['p-readback']
exec(compile(source,str(path),'exec'),dict(__file__=str(path)))
