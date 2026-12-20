"""Run the two unchanged SK02 RAM harnesses with the BV21 admission header."""
import os
import shutil
import sys
from provision import DEST, EARLY, LAB, SK, base, read, require, sha, only
import qualify_ram as ram


def run(board,mode):
    require(mode in ("user","standalone") and board.parent==DEST and
            board.resolve()==board, "expected board and RAM mode")
    receipt=read(board/"build-sk02.json")
    root=LAB/("guard-"+mode)
    root.mkdir(mode=0o700)
    code=root/"inputs"
    code.mkdir()
    guard="ram_guard.h"
    require(sha(board/guard)==receipt["generated"][guard],"guard mismatch")
    shutil.copyfile(board/guard,code/guard)
    shutil.copyfile(ram.SOAK/"guard.h",code/"guard.h")
    # Exercise the exact new 35 s edge on the existing stale-input case.
    fixture="ram_guard_test.c"
    test=only((SK/fixture).read_text(),
        "w.battery_ms = 5000;", "w.battery_ms = 35000;")
    if EARLY:
        test=only(test,"origin+43420*NS_S","origin+2020*NS_S")
    (code/fixture).write_text(test)
    if mode=="standalone":
        dep="vmdeps/independent"
        shutil.copytree(base.OUT/ram.ROOT.name/dep,root/dep,symlinks=True)
    ram.ROOT=root
    ram.SRC=base.ROOT
    ram.HERE=code
    ram.qualify(mode)


if __name__=="__main__":
    os.umask(0o077)
    run(DEST/sys.argv[1],sys.argv[2])
