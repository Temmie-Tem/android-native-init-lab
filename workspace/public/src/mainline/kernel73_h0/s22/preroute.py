"""Compile the optional early ACM diagnostic separately from the comparison init."""
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

D, V, S = [Path(os.environ[k]) for k in ('D','V','S')]
sys.path.insert(0,str(S))
import server5

with tempfile.TemporaryDirectory(dir=D/'tmp') as tmp:
    dest = Path(tmp)
    for f in (D/'s22/capped/board-final').iterdir():
        if f.suffix in ('.h','.inc','.c'):
            shutil.copyfile(f,dest/f.name)
    sp.run(['patch','--batch','--forward','--fuzz=0','-p1','-i',V/'perf/ncm-preroute.patch'],
           cwd=dest,check=True)
    server5.base.compile_init(dest,1800,[])
    sp.run(['file',dest/'init'],check=True)
    print('diagnostic only',server5.sha(dest/'init'))
