"""Build the two-sample UFSHCI candidate using the retained read-only platform backend."""
import argparse
from pathlib import Path
import shutil

import build_ufs_run_sample_h0 as parent

EXP = parent.EXP.with_name("s20plus-y2q-ufs-h8-window-h0-20261202")
OUT = EXP / "candidate"


def install_sampler(src):
    parent.install_sampler(src)
    shutil.copyfile(parent.link.SRC / "h8-window.h", src / "kernel/y2q-link.h")


def build(step):
    recipe = parent.link.base.local_adapter(
        Path(parent.link.__file__), "12849440b40b7354eb3b16e661f9c52a818d079f41a3cb2dae35d076fcbecb40",
        [('    ksys = src/', '    install_sampler(src)\n    ksys = src/'),
         ('profile="ufs-link-h0"', 'profile="ufs-h8-window-h0"')],
        {"install_sampler": install_sampler})
    recipe.EXP, recipe.OUT = EXP, OUT
    recipe.build(step)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("kernel", "package"))
    build(parser.parse_args().step)
