"""Reconstruct the production newc byte for byte, using the same private identity.
Only the work directory is writable. Never generate, replace or log keys here.
"""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess as sp
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import build
from ramdisk import c,d,keys
from config import DURATIONS

donor,operators=map(Path,sys.argv[2:])
cap=int((d/'duration').read_text())
profile,=[key for key,val in DURATIONS.items() if val==cap]
expected=sp.check_output(['zstd','-dc',c/'initrd.gz'])
assert build.runtime(donor,loader_only=True).endswith((d/'obj-board'/build.IMAGE).read_bytes())
with tempfile.TemporaryDirectory(dir=d/'tmp') as tmp:
    out=Path(tmp)
    work=out/'candidate'
    (work/'ramfs').mkdir(parents=True)
    for name in ('link.h','build-id.h','board.dtb'):
        shutil.copyfile(c/name,work/name)
    def pinned(name):
        assert name in ('ct-operator','ct-host')
        return keys/name
    real_write=Path.write_bytes
    def check_write(path,data):
        if path==keys/'ct-known':
            assert path.read_bytes()==data
            return len(data)
        assert path.is_relative_to(out)
        return real_write(path,data)
    with patch.object(build,'p',out),patch.object(build,'c',work),patch.object(build.r,'c',work), \
         patch.object(build,'key',pinned),patch.object(Path,'write_bytes',check_write):
        build.make(donor,operators,profile,True)
    assert (work/'board.dtb').read_bytes()==(c/'board.dtb').read_bytes()
    assert sp.check_output(['zstd','-dc',out/'test.zst'])==expected
    print('Exact uncompressed root, DT and board Image',profile,hashlib.sha256(expected).hexdigest())
