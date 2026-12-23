"""Existing BOOT-v4 container and loader tests, no delivery or runner registration."""
from pathlib import Path
import sys
import os
import shutil

D, R, M, H, S = [Path(os.environ[k]) for k in ('D','R','M','H','S')]
sys.path.insert(0,str(S))
import server5 as s

w = D/'s22'
os.environ.update(GIT_OPTIONAL_LOCKS='0', DEBUGINFOD_URLS='')
if sys.argv[1]=='build':
    s.four.WORK = w
    s.four.KERNEL = w/'kernel-build'
    s.four.RAM = H/'scratch/ram30'
    s.four.CONFIG = 'e6afee02514fb15e0d1baea3fb9d07103e5a86f779a0471dc971b12564dd3c7e'
    (w/'overlay').mkdir(exist_ok=True)
    shutil.copyfile(w/'board.dtb',w/'overlay/merged.dtb')
    s.four.loader(init_sha=s.sha(w/'capped/board-final/init'))
elif sys.argv[1]=='pack':
    import package
    package.CARRIER = w/'carrier'
    # The original packager reads fixed worktree-local paths. Create missing
    # inputs only for the duration of its own hash and readback checks.
    created = []
    try:
        for name in ['tools/magisk-v30.7/magiskboot','tools/lz4/root/usr/bin/lz4',
                     'outputs/s22plus_magisk_root_boot_only/boot.img']:
            p = R/'workspace/private'/name
            if not p.exists():
                p.parent.mkdir(parents=True,exist_ok=True)
                with p.open('xb') as f:
                    created.append(p)
                    f.write((M/'workspace/private'/name).read_bytes())
                p.chmod(0o700 if name.startswith('tools/') else 0o600)
        package.pack()
    finally:
        for p in created:
            p.unlink()
