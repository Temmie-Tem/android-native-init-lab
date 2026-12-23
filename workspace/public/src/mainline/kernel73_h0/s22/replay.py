"""Replay completed S2/S2b receipts and exercise the unchanged gate in host memory."""
from pathlib import Path
import json
import os
import subprocess as sp
import sys
import tempfile

M, V, D = [Path(os.environ[k]) for k in ('M','V','D')]
disk = M.with_name(M.name+'-diskroot')/'workspace'
suite = V/'diskroot'
sys.path.insert(0,str(suite))
import slot_replay
import slot_driver
import slot_checks

decoder = disk/'public/src/platform/base_v2/diskroot/read_pair.py'
private = disk/'private'
if decoder.read_bytes() != (suite/'read_pair.py').read_bytes():
    raise ValueError('check=decoder value=changed limit=same source')
# Look up only the three closed images from the retained offline delivery pins.
runs = M/'workspace/private/runs/s22plus-lean'


def find(name):
    boot = json.loads((private/'outputs'/name/'delivery.json').read_text())['boot']['sha256']
    matches = [p.parent for p in runs.glob('*/result.json')
               if json.loads((p.parent/'task.json').read_text())['boot_sha256']==boot]
    return max(matches,key=lambda p:(p/'result.json').stat().st_mtime_ns)


previous,writer,cold = map(find,['diskroot-s2','diskroot-s2b','diskroot-coldb'])
old = sp.run([sys.executable,'-B',decoder,'--v2',previous],capture_output=True,text=True)
record = json.loads(old.stdout)
print('S2',record)
print(f"check=S2_completion_phase value={record['phase']} limit=7 errno={record['errno']} "
      f"elapsed_ms={record['end']-record['start']} window={record['window']}")
# Only relocate the unchanged older record reader, whose base is __file__.
slot_replay.read_pair.__file__ = str(decoder)
board = private/'diskroot4/s3/board-final'
if (board/'battery.inc').read_bytes()!=(D/'s22/capped/board-final/battery.inc').read_bytes():
    raise ValueError('check=battery_replay value=different limit=identical')
with tempfile.TemporaryDirectory(dir=D/'tmp') as scratch:
    tmp = Path(scratch)
    slot_checks.ROOT = tmp
    (tmp/'checks').mkdir()
    (tmp/'s3').symlink_to(private/'diskroot4/s3')
    slot_driver.ROOT = private/'diskroot4'
    slot_driver.SERVICE = private/'diskroot5'
    slot_checks.main()
    # slot_replay is deliberately read-only except for its private compiler directory.
    original = (suite/'slot_replay.py').read_text()
    original = original.replace("g=PRIVATE/'diskroot4'","g=donor/'diskroot4'")
    original = original.replace("checks=g.parent/'diskroot5/checks'","checks=scratch/'checks'")
    original = original.replace("PRIVATE.parents[1].parent","donor.parents[1].parent")
    scope = dict(slot_replay.__dict__,donor=private,scratch=tmp)
    exec(compile(original,str(suite/'slot_replay.py'),'exec'),scope)
    scope['main'](writer,cold)
