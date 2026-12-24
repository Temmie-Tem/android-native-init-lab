"""Check each actual module closure against the new Image and stage only needed outputs."""
from pathlib import Path
import os
import shutil
import subprocess as sp
import zlib
from watch import check

w = Path(os.environ['D'])/'s22'
obj = w/'obj'
lab = w/'src/lab'
config = obj/'.config'
image = obj/'arch/arm64/boot/Image'
raw = image.read_bytes()
if zlib.decompress(raw[raw.index(b'IKCFG_ST')+8:],31)!=config.read_bytes():
    raise ValueError('config value=IKCFG_ST mismatch limit=identical')
release = (obj/'include/config/kernel.release').read_text().strip()
for key in (b'S4_MEM',b'mccc_period_ps=',b'llcc_req='):
    if key not in raw:
        raise ValueError(f'{key} value=absent limit=present')
for f in (config, image, obj/'include/config/kernel.release', obj/'System.map',obj/'vmlinux.symvers'):
    dst = w/'kernel-build'/f.relative_to(obj)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(f,dst)
shutil.copyfile(image,w/'Image')


def audit(paths):
    symbols = {line.split()[1] for line in (obj/'vmlinux.symvers').read_text().splitlines()}
    needs = set()
    for path in paths:
        info = sp.check_output(['file',path],text=True)
        vermagic = sp.check_output(['modinfo','-F','vermagic',path],text=True).split()[0]
        if 'ARM aarch64' not in info or vermagic!=release:
            raise ValueError(f'{path.name} value={info} {vermagic} limit=arm64 {release}')
        for line in sp.check_output(['aarch64-linux-gnu-nm',path],text=True).splitlines():
            fields = line.split()
            if fields[0]=='U':
                needs.add(fields[-1])
            if fields[-1].startswith('__ksymtab_'):
                symbols.add(fields[-1][10:])
    print([p.name for p in paths],len(needs),sorted(needs-symbols))
    if needs-symbols:
        raise ValueError(f'unresolved value={len(needs-symbols)} limit=0')


common = [p for p in obj.rglob('*.ko') if p.name!='gunyah_wdt.ko']
for g in ('power','panel','wlan'):
    common.extend((lab/g).glob('*.ko'))
for g, folder in [('watch','kbuild'),('model','vm-modules')]:
    group = list((lab/g).glob('*.ko'))
    check(lab/g/"g0q_wdt_lifecycle.ko", release)
    audit(common+group)
    (w/folder).mkdir(exist_ok=True)
    for module in group+(common if g=='watch' else []):
        shutil.copyfile(module,w/folder/module.name)
for g in ('driver','pci','sd'):
    module, = (w/g).glob('*.ko')
    audit([module])
    (w/'storage'/g).mkdir(parents=True,exist_ok=True)
    shutil.copyfile(module,w/'storage'/g/module.name)
