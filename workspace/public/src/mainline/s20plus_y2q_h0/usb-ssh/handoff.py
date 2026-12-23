"""Model both ends of the moved firmware ramdisk on the six stock DTs."""
from pathlib import Path
import argparse
import os
import subprocess as sp
import sys
from build_ssh import BASE, read


def run(d, folder, cases):
    src = read(BASE / "board-handoff.py", "1092c76d56c75d37bf8f8fa75c17a9b5d1fdbcf3332ff0de88cdf6924fa79af2").decode()
    def change(old, new):
        nonlocal src
        assert src.count(old) == 1
        src = src.replace(old, new)
    line = " put('/chosen','linux,initrd-end',0,cfg['IN_RD_END'])"
    change(line, " put('/chosen','linux,initrd-start',0,cfg['IN_RD'])\n" + line)
    change("sock=str(p/'scratch/mux-gdb.sock')", "sock='handoff.sock'")
    change("proc=sp.Popen(args,stdout=f,stderr=f,env=env)",
           "proc=sp.Popen(['timeout','-k','3','44',*args],stdout=f,stderr=f,env=env)")
    change("proc.wait(timeout=5)", "proc.wait(timeout=8)")
    script = d / (folder + "-handoff.py")
    with script.open("x") as f:
        f.write(src)
    # The short socket lives in the new mode-0700 experiment directory.
    sp.run([sys.executable, "-B", script, "candidate", folder, *cases], cwd=d, check=True)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dir", type=Path)
    parser.add_argument("folder")
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    d = args.dir.resolve(strict=True)
    assert d.parent == BASE.parent and d != BASE and Path(args.folder).name == args.folder and __debug__
    os.environ["TMPDIR"] = str(d / "tmp")
    run(d, args.folder, args.cases)
