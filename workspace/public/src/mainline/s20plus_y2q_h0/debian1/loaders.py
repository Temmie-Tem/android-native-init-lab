"""Execute station2's six-tree x 64-slot handoff and rejection cases."""
import concurrent.futures
import json
from pathlib import Path
import subprocess as sp
import sys
import ramdisk as r

d = r.d
src = Path(sys.argv[4]).resolve(strict=True)
script = r.read(r.station/'handoff.py','d1a35f7bd1c05796c71b16885b78900611d75d7cedcc97fd2b3b65d2bd5a4a07').decode()
script = script.replace("d=stage.parent/",f"d=Path({str(src/'analysis')!r})/")
assert '["timeout","-k","3","48",*args]' in script
(d/'handoff.py').write_text(script)
def run(i):
    out = d/f'boards-{i}'
    with (d/f'boards-{i}.log').open('xb') as log:
        sp.run([sys.executable,'-B',d/'handoff.py','candidate',out,str(i)],cwd=d,
               stdout=log,stderr=log,check=True)
    return json.loads((out/'cases.json').read_text())
if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        results = sum(pool.map(run,range(5)),[])
    rows = {r['case']:r for r in results}
    assert len(rows)==len(results)
    for i in range(6):
        for n in range(64):
            assert rows[f'mix-{i}-{n:02}']['unflatten_returned']
    assert rows['wrong-initrd']['expected_abort']=='reject_initrd'
    print(len(rows), 'cases,',sum(x['unflatten_returned'] for x in results),'unflatten returned')
