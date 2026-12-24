"""S22+ offline comparison. Only the local scratch tree and outputs are writable."""
import hashlib
import os
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
SRC=HERE.parents[3]
ROOT=SRC.parents[2]
PRIVATE=ROOT/'workspace/private'
MAIN=ROOT.parent/'android-native-init-lab/workspace/private'
OLD=ROOT.parent/'android-native-init-lab-diskroot/workspace/private'
BASE=SRC/'platform/base_v2'
HOME=BASE/'home_server'
DISK=BASE/'diskroot'
X=PRIVATE/'scratch/ufs73'
OUT=PRIVATE/'outputs/s22plus-server7-73-inputs'
LOCK=Path('/tmp/claude-1000/s/771088834033/scratchpad/vm7.lock')
IMAGE72='9dcea78f01c8cf57a5cab1d6a8b4313516cfbc0b258c6421f8f3272451edeb42'
os.umask(0o077)
X.mkdir(parents=True,exist_ok=True)
os.environ.update(TMPDIR=str(X),VM7_LOCK=str(LOCK),PYTHONDONTWRITEBYTECODE='1')
sys.path[:0]=[str(HOME),str(DISK),str(SRC),str(SRC/'scripts/revalidation')]


def check(name,actual,expected):
    if actual!=expected:
        raise ValueError(f'check={name} value={actual} limit={expected}')


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def baseline():
    image=X/'72/Image'
    if not image.exists():
        from s22plus_autonomous_inspect_v1 import unpack_boot
        ap=OLD/'outputs/server7-30/AP.tar.md5'
        check('run35',digest(ap),'527d09baed9264f7665e1c36c04059f876529acf0442e90301e53c722078710c')
        b=unpack_boot(ap.read_bytes())['kernel']
        starts=(m.start()-56 for m in re.finditer(b'ARM\x64',b))
        data,=(b[i:i+44308992] for i in starts if i>=0 and hashlib.sha256(b[i:i+44308992]).hexdigest()==IMAGE72)
        image.parent.mkdir(exist_ok=True)
        with image.open('xb') as f:
            f.write(data)
    check('baseline',digest(image),IMAGE72)
    return image


def pins():
    from bundle import verify
    return verify(OUT)
