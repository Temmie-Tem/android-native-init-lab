"""Build an offline S20+ boot AP for one fixed PMIC read, without a UFS backend."""
import argparse
from pathlib import Path
import shutil

import build_ufs_link_h0 as link

EXP = link.EXP.with_name("s20plus-y2q-pon-preflight-h0-20261202")


def install(src):
    k = src/"kernel"
    shutil.copyfile(link.SRC/"pon-board.h", k/"y2q-ufs.h")
    shutil.copyfile(link.SRC/"pon-read.h", k/"y2q-pon-read.h")


def userspace(out):
    link.add_userspace(out)
    header = out/"nonce-acm.h"
    text = header.read_text()
    if text.count("Y2Q7 ") != 3:
        raise ValueError("unexpected predecessor wire format")
    header.write_text(text.replace("Y2Q7 ", "Y2QP "))


def build(step):
    recipe = link.base.local_adapter(
        Path(link.__file__), "12849440b40b7354eb3b16e661f9c52a818d079f41a3cb2dae35d076fcbecb40",
        [('    ksys = src/', '    install(src)\n    ksys = src/'),
         ('profile="ufs-link-h0"', 'profile="pon-read-only-h0"')], {"install": install})
    recipe.EXP, recipe.OUT = EXP, EXP/"candidate"
    recipe.add_userspace = userspace
    recipe.build(step)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("step", choices=("kernel", "package"))
    build(p.parse_args().step)
