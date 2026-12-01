"""Build an isolated S20+ candidate with a read-only UFSHCI sampler."""
import argparse
from pathlib import Path
import shutil

import build_ufs_link_h0 as link

EXP = link.EXP.with_name("s20plus-y2q-ufs-run-sample-h0-20261202")
OUT = EXP / "candidate"


def install_sampler(src):
    shutil.copyfile(link.SRC / "run-sample.h", src / "kernel/y2q-link.h")
    path = src / "kernel/y2q-ufs.h"
    source = path.read_text()
    first = source.index("static void y2q_write(")
    last = source.index("static int y2q_bind(", first)
    source = source[:first] + source[last:]
    source = link.base.sub(source, "y2q_hci_link(base);",
                           "y2q_sample_run(base, y2q_read, &y2q_report);")
    first = source.index("n = sysfs_emit(")
    last = source.index("mutex_unlock", first)
    path.write_text(source[:first] + "n = y2q_format_sample(buf, &y2q_report);\n\t" + source[last:])


def build(step):
    recipe = link.base.local_adapter(
        Path(link.__file__), "12849440b40b7354eb3b16e661f9c52a818d079f41a3cb2dae35d076fcbecb40",
        [('    ksys = src/', '    install_sampler(src)\n    ksys = src/'),
         ('profile="ufs-link-h0"', 'profile="ufs-run-sample-h0"')],
        {"install_sampler": install_sampler})
    recipe.EXP, recipe.OUT = EXP, OUT
    recipe.build(step)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("kernel", "package"))
    build(parser.parse_args().step)
