"""Private receipts survive pruning. No copy of the operator or network credentials."""
from pathlib import Path
import hashlib
import json
import shutil
import sys

work=Path(sys.argv[1]).resolve()
source=Path(__file__).resolve().parents[1]
assert __debug__ and work.parent==source.parents[4]/'private/analysis'
assert 'loader 417 unflatten 394 refused 23' in (work/'audit.log').read_text()
assert 'Exact uncompressed root' in (work/'host.log').read_text()
assert 'Parent pin in board object' in (work/'host.log').read_text()
guests=json.loads((work/'guest-results.json').read_text())
assert f'PASS {len(guests)} including phases' in (work/'results.log').read_text()
assert guests['plan']['rows']==9 and guests['hang']['rows']==3 and guests['lost']['seconds']<753

def digest(name):
    return hashlib.sha256((work/name).read_bytes()).hexdigest()

files=['packaged/AP.tar.md5','packaged/pair.json','s20','duration','return_seconds']
items=files+['packaged/boot.img','candidate/initrd.gz','candidate/board.dtb','candidate/ramfs/init','study']
for mode in ('board','model'):
    items += ['obj-'+mode+'/'+item for item in ('.config','System.map','arch/arm64/boot/Image')]
receipt={name:dict(bytes=(work/name).stat().st_size,sha256=digest(name)) for name in items}
assert receipt['packaged/boot.img']['bytes']==64<<20
(work/'build-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
shutil.copyfile(work/'candidate/handoff/result.json',work/'handoff-result.json')
files+=['build-receipt.json','handoff-result.json','guest-results.json','host.log','audit.log','results.log']
files+=[f'boards-{n}/cases.json' for n in range(5)]
(work/'SHA256SUMS').write_text(''.join(digest(name)+'  '+name+'\n' for name in files))
print('Receipt ready',digest(files[0]))
