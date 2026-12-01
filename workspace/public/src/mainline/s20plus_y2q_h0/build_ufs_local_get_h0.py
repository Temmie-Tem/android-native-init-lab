"""Build the S20+ retained-link local DME_GET candidate on the host."""
import argparse
from pathlib import Path
import shutil

import build_ufs_link_h0 as link

EXP = link.EXP.with_name("s20plus-y2q-ufs-local-get-h0-20261202")
OUT = EXP / "candidate"


def install_get(src):
    shutil.copyfile(link.SRC / "local-get.h", src / "kernel/y2q-link.h")
    backend = src / "kernel/y2q-ufs.h"
    s = backend.read_text()
    start = s.index("n = sysfs_emit(")
    end = s.index("mutex_unlock", start)
    backend.write_text(s[:start] + "n = y2q_get_format(buf, &y2q_report);\n\t" + s[end:])


def build(step):
    recipe = link.base.local_adapter(
        Path(link.__file__), "12849440b40b7354eb3b16e661f9c52a818d079f41a3cb2dae35d076fcbecb40",
        [('    ksys = src/', '    install_get(src)\n    ksys = src/'),
         ('profile="ufs-link-h0"', 'profile="ufs-local-get-h0"')], {"install_get": install_get})
    recipe.EXP, recipe.OUT = EXP, OUT
    recipe.build(step)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("kernel", "package"))
    build(parser.parse_args().step)
