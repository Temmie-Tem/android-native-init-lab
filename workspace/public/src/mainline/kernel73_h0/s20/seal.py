"""Prepare a base v1.2 lean directory and verify it with the physical recovery receipts offline."""
from contextlib import ExitStack
import re
import tempfile
import os
from pathlib import Path
import sys

root, main, out = (Path(os.environ[k]) for k in ('R','M','A'))
sys.path[:0] = [str(root/'workspace/public/src'/p) for p in ('scripts/revalidation','')]
import s20plus_lean as lean
from mainline.s20plus_y2q_h0.base_v1.loader.container import split_boot


def expect(name, got, want):
    if got != want:
        raise ValueError(f'check={name} value={got} limit={want}')


expect('compare_mode',os.environ.get('KERNEL73_COMPARE30'),'1')
expect('compare_build',out.resolve(),root/'workspace/private/analysis/compare73-y2q')
pack = out/'packaged'
checks = lean.read(out/'checks.json')
expect('steady_due',checks['guests']['steady']['due'],1800)
for name in ('AP.tar.md5','boot.img','pair.json'):
    expect(name,lean.digest((pack/name).read_bytes()),checks['payload'][name])
image = (out/'obj-board/arch/arm64/boot/Image').read_bytes()
_, loader, ram, _ = split_boot((pack/'boot.img').read_bytes())
expect('board_release',set(re.findall(rb'Linux version ([-+.a-zA-Z0-9_]+)',image)),{b'7.3.11-y2q-acm-h0'})
expect('guardian_limit',image.count(b'Y2Q extended to 1800'),1)
expect('guardian_old',image.count(b'Y2Q extended to 3552'),0)
expect('embedded_Image',loader.endswith(image),True)
expect('embedded_initrd',lean.digest(ram),lean.digest((out/'candidate/initrd.gz').read_bytes()))
record = lean.read(pack/'pair.json')
expect('embedded_loader',lean.digest(loader),record['raw'])
expect('candidate_boot',checks['payload']['boot.img'],record['archives']['candidate']['decoded_boot']['sha256'])

baseline = main/'workspace/private/outputs/s20plus-lean-images/basev12'
task = lean.read(baseline/'task.json')
dest = root/'workspace/private/outputs/compare73-y2q'
expect('fresh_nonce',record['nonce'] != lean.read(baseline/'pair.json')['nonce'],True)
dest.mkdir(mode=0o700)
for name in ('pair.json','AP.tar.md5'):
    (dest/name).write_bytes((out/'packaged'/name).read_bytes())
    (dest/name).chmod(0o400)
pair = dest/'pair.json'
task['pair'] = dict(path=str(pair.relative_to(root)),sha256=lean.digest(pair.read_bytes()))
# Retain the baseline's 108 s return allowance. No unattended field or grant.
task['return_seconds'] = 1908
task.pop('unattended',None)
# load_task requires checkout-local paths. Use only the identified closed records.
with ExitStack() as cleanup:
    recovery = Path(task['recovery']['path'])
    refs = [recovery/(k+'.json') for k in task['recovery']['sha256']]
    for rel in [*refs,lean.b0.ROLLBACK_AP.relative_to(root)]:
        path = lean.private_path(root,root/rel,exists=False)
        if not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as f:
                cleanup.callback(path.unlink)
                f.write((main/rel).read_bytes())
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        probe = Path(tmp)/'task.json'
        lean.publish(probe,task)
        checked = lean.load_task(probe.relative_to(root))
lean.publish(dest/'task.json',task)
print('v1.2 candidate, rollback and recovery readback PASS',checked['return_seconds'],checked['ap']['sha256'])
