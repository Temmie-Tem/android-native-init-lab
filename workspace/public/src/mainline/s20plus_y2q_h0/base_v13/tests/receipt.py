"""Release receipt. Run after the guest and handoff audits, before pruning."""
from pathlib import Path
import hashlib
import json
import shutil
import sys

p=Path(sys.argv[1]).resolve()
src=Path(__file__).resolve().parents[1]
assert p.parent==src.parents[4]/'private/analysis' and __debug__


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


guests=json.loads((p/'guest-results.json').read_text())
assert 'full' in guests and not guests['full']['expected_refusals']
assert 'loader 417 ' in (p/'audit.log').read_text()
assert 'Exact uncompressed root' in (p/'reproduce.log').read_text()
assert f'PASS {len(guests)} guest cases' in (p/'results.log').read_text()
inputs=['packaged/AP.tar.md5','packaged/pair.json','packaged/boot.img',
        'candidate/board.dtb','candidate/initrd.gz','candidate/ramfs/init','keeper','probe',
        's20','ct1-client','duration','return_seconds']
for k in ('board','model'):
    inputs.extend(f'obj-{k}/'+f for f in ['arch/arm64/boot/Image','.config','System.map'])
receipt={name:dict(bytes=(p/name).stat().st_size,sha256=sha(p/name)) for name in inputs}
(p/'build-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
shutil.copyfile(p/'candidate/handoff/result.json',p/'handoff-result.json')
files=['packaged/AP.tar.md5','packaged/pair.json','s20','ct1-client','duration',
       'return_seconds','build-receipt.json','guest-results.json','handoff-result.json']
(p/'SHA256SUMS').write_text(''.join(sha(p/name)+'  '+name+'\n' for name in files))
