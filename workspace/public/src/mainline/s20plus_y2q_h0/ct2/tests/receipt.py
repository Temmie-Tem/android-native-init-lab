"""Keep reproducible input and output hashes after pruning private object trees."""
import sys
import json
import hashlib
from pathlib import Path
import shutil

p=Path(sys.argv[1])
def rec(f):
    return dict(bytes=f.stat().st_size,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
files=['packaged/AP.tar.md5','packaged/pair.json','packaged/boot.img','candidate/board.dtb',
       'candidate/initrd.gz','candidate/ramfs/init','keeper','ct1-client']
for kernel in ('board','model'):
    files += ['obj-'+kernel+'/'+name for name in ('arch/arm64/boot/Image','.config','System.map')]
out={f:rec(p/f) for f in files}
(p/'build-receipt.json').write_text(json.dumps(out,indent=2)+'\n')
shutil.copyfile(p/'candidate/handoff/result.json',p/'handoff-result.json')
