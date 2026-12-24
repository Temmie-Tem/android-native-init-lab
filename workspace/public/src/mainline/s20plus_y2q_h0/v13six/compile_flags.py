"""Compile-only pin generation. No alternative DT or AP is published."""
import fcntl
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
from unittest.mock import patch
import power

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'base_v13'))
import build as b
os.nice(10)
tmp=b.p/'tmp/flags'
src=tmp/'linux'
with (b.LOCKS/'jobs/kbuild.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    if not src.exists():
        tmp.mkdir()
        shutil.copytree(b.src,src,symlinks=True)
        for name in ('06-guest.patch','05-fixture.patch'):
            sp.run(['patch','--batch','--fuzz=0','-s','-p1','-R'],cwd=src,
                   input=(b.base/'patches'/name).read_bytes(),check=True)
    with patch.object(b.b,'out',tmp),patch.object(b.b,'src',src):
        out=tmp/'obj-board'
        for mode in ['off',*power.files,'off']:
            power.apply(src,mode)
            try:
                if not out.exists():
                    b.b.kernel('board',flags=b.flags,pins=b.pins)
                else:
                    with (tmp/'board.log').open('ab') as log:
                        sp.run(['make','-s','-j6','-C',src,'O='+str(out),'ARCH=arm64',
                                'CROSS_COMPILE=aarch64-linux-gnu-','Image'],check=True,
                               stdout=log,stderr=sp.STDOUT)
                assert b.r.sha(out/'.config')==b.pins['board']
                digest=b.r.sha(out/b.IMAGE)
                print(mode,digest,flush=True)
                if mode=='off':
                    assert digest==b.HASH['board']
                else:
                    assert b'Y2Q six selected power trial start' in (out/b.IMAGE).read_bytes()
            finally:
                power.apply(src,mode,reverse=True)
