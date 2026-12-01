"""Build the S20+ first-busy-register H0 candidate in its own output directory."""
import argparse
from pathlib import Path

import build_ufs_link_h0 as link

EXP = link.EXP.with_name("s20plus-y2q-ufs-busy-h0-20261202")
OUT = EXP / "candidate"
PATCH = link.SRC / "busy-report.patch"


def apply_busy_report(src):
    with PATCH.open("rb") as patch:
        link.base.run(["patch", "--batch", "--fuzz=0", "-p1"], cwd=src, stdin=patch)


def build(step):
    recipe = link.base.local_adapter(
        Path(link.__file__), "12849440b40b7354eb3b16e661f9c52a818d079f41a3cb2dae35d076fcbecb40",
        [('    ksys = src/', '    apply_busy_report(src)\n    ksys = src/'),
         ('profile="ufs-link-h0"', 'profile="ufs-busy-h0"')],
        {"apply_busy_report": apply_busy_report})
    recipe.EXP, recipe.OUT = EXP, OUT
    recipe.build(step)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("kernel", "package"))
    build(parser.parse_args().step)
