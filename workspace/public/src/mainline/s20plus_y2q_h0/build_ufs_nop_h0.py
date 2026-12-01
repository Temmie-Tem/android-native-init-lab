"""Build the host-only S20+ retained-list NOP prototype."""
import argparse
from pathlib import Path
import shutil

import build_ufs_link_h0 as link

EXP = link.EXP.with_name("s20plus-y2q-ufs-nop-h0-20261202")
OUT = EXP / "candidate"


def install_nop(src):
    shutil.copyfile(link.SRC / "nop.h", src / "kernel/y2q-link.h")
    backend = src / "kernel/y2q-ufs.h"
    text = backend.read_text()
    start = text.index("static u32 y2q_read(")
    end = text.index("static int y2q_bind(", start)
    text = text[:start] + text[end:]
    text = link.base.sub(text, "y2q_hci_link(base);", "y2q_nop_once(base, NULL, &y2q_report);")
    start = text.index("n = sysfs_emit(")
    end = text.index("mutex_unlock", start)
    backend.write_text(text[:start] + 'n = sysfs_emit(buf, "%s %u\\n", y2q_report.state, y2q_report.issued);\n\t' + text[end:])


def build(step):
    recipe = link.base.local_adapter(
        Path(link.__file__), "12849440b40b7354eb3b16e661f9c52a818d079f41a3cb2dae35d076fcbecb40",
        [('    ksys = src/', '    install_nop(src)\n    ksys = src/'),
         ('profile="ufs-link-h0"', 'profile="ufs-nop-h0"')], {"install_nop": install_nop})
    recipe.EXP, recipe.OUT = EXP, OUT
    recipe.build(step)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("kernel", "package"))
    build(parser.parse_args().step)
