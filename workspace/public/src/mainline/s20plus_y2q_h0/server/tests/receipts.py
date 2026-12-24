"""Check actual console events and timings against the inherited base requirements."""
import hashlib
import json
from pathlib import Path
import re
import sys

base=Path(__file__).resolve().parents[2]/'base_v1'
d=Path(sys.argv[1]).resolve()
pair=json.loads((d/'packaged/pair.json').read_text())
cap=int((d/'duration').read_text())
live={'ssh','lan'}
if cap==1800:
    times=dict.fromkeys('normal crash freeze soc-high cell-high'.split(),552)
    times.update(steady=cap,cooled=cap)
    early={'hot':('H',8,9),'missing':('L',20,21),'p-readback':('B',6,8),
           'p-changed':('B',10,12),'adc-hot':('B',575,579),'adc-lost':('T',575,579),
           'minimum':('T',560,561)}
    live.add('radio')
else:
    assert cap==21600
    times={'blind':552,'invalid-cap':552}
    early={}
early.update(sustained=('T',620,621),expire=('T',570,581))
body=(base/'tests/audit.py').read_text().split('checks = {}\n')[1].split('result = dict(guests=')[0]
body=body.replace("|{'lost-write'}","").replace('3552',str(cap))
body=body.replace("r.sha(f/'console.log')","hashlib.sha256(log).hexdigest()")
checks={}
exec(compile(body,'base-guest-checks','exec'))
for case in checks:
    f=d/('vm-'+case)
    raw=(f/'console.log').read_bytes()
    if case=='lan':
        assert b'VM_LAN_READY' in raw and (f/'home.ok').exists()
    if case=='ssh':
        assert b'HEALTH_OK' in (f/'ssh.out').read_bytes()
    if case=='cooled':
        assert b'level=0 ' in raw.split(b'Y2Q_LIMIT domain=0 level=4 ')[1]
    if case in ('sustained','minimum'):
        assert b'Y2Q stay return check=cooling' in raw
    if case=='blind':
        assert b'human=lit' in raw and b'Y2Q extended' not in raw
    if case=='invalid-cap':
        assert b'extension=duration' in raw and b'Y2Q extended' not in raw
    if case in ('cooled','steady','sustained','minimum','expire'):
        assert b'Y2Q shadow dpu_quiet=1' in raw and b'verdict=unknown human=dark' in raw
        assert checks[case]['due']==cap
    assert (d/f'test-{case}.log').read_text().startswith(case+' complete')
(d/'guest-results.json').write_text(json.dumps(checks,indent=2)+'\n')
print(cap,'seconds:',len(checks),'guest checks passed')
