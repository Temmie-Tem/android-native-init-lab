"""Package the SM-G986N owned-list NOP platform backend for offline qualification."""
import argparse
from pathlib import Path

import build_ufs_link_h0 as link

EXP = link.EXP.with_name("s20plus-y2q-ufs-owned-board-h0-20261202-r2")
OUT = EXP / "candidate"


def install_board(src, checked_reset=False):
    k = src / "kernel"
    definitions, marker, _ = (link.SRC/"nop.h").read_text().partition("static bool y2q_nop_owner(")
    if not marker:
        raise ValueError("missing prior slot layout")
    if checked_reset:
        definitions = "#define Y2Q_CHECKED_RESET 1\n" + definitions
        (k/"y2q-checked-reset.h").write_bytes((link.SRC/"checked-reset.h").read_bytes())
    (k/"y2q-link.h").write_text(definitions + (link.SRC/"nop-list.h").read_text() +
                                (link.SRC/"nop-owned.h").read_text())
    path = k/"y2q-ufs.h"
    s = path.read_text()
    start, end = s.index("static u32 y2q_read("), s.index("static int y2q_bind(")
    s = s[:start] + (link.SRC/"board-nop-owned.h").read_text() + "\n" + s[end:]
    s = link.base.sub(s, ".probe = y2q_bind,", ".probe = y2q_bind,\n\t.shutdown = y2q_owned_shutdown,")
    s = link.base.sub(s, "case 0x210: case 0x300: case 0x310:", "case 0x300:")
    s = link.base.sub(s, "y2q_hci_link(base);", "y2q_board_nop(dev, base);")
    start, end = s.index("n = sysfs_emit("), s.index("mutex_unlock", s.index("n = sysfs_emit("))
    path.write_text(s[:start] + 'n = sysfs_emit(buf, "%s %u\\n", y2q_report.state, y2q_report.issued);\n\t' + s[end:])


def add_cached_status(out):
    link.add_userspace(out)
    header = out/"nonce-acm.h"
    source = link.base.sub(header.read_text(), "static void respond_once",
                           (link.SRC/"cached-status.h").read_text() + "\nstatic void respond_once")
    source = link.base.sub(source, 'park("REPLY_FAILED", errno);', 'break;')
    source = link.base.sub(source, 'park(sent == (size_t)len ? "REPLY_COMPLETE" : "REPLY_TIMEOUT", 0);',
                           'dprintf(2, "Y2Q_FIRST_WRITE %zu/%d\\n", sent, len);\n'
                           '    cached_status(fd, challenge, status, (int)n, deadline);')
    header.write_text(source)


def build(step, cached_status=False, checked_reset=False):
    profile = "ufs-owned-board-readback-h0" if cached_status else "ufs-owned-board-h0"
    if checked_reset:
        profile = "ufs-owned-checked-reset-h0"
    recipe = link.base.local_adapter(
        Path(link.__file__), "12849440b40b7354eb3b16e661f9c52a818d079f41a3cb2dae35d076fcbecb40",
        [('    ksys = src/', '    install_board(src)\n    ksys = src/'),
         ('profile="ufs-link-h0"', f'profile="{profile}"')], {"install_board": lambda src: install_board(src, checked_reset)})
    recipe.EXP, recipe.OUT = EXP, OUT
    if cached_status or checked_reset:
        name = "ufs-checked-reset" if checked_reset else "ufs-owned-board-readback"
        recipe.EXP = EXP.with_name(f"s20plus-y2q-{name}-h0-20261202")
        recipe.OUT = recipe.EXP/"candidate"
        recipe.add_userspace = add_cached_status
    recipe.build(step)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("kernel", "package"))
    parser.add_argument("--cached-status", action="store_true")
    parser.add_argument("--checked-reset", action="store_true", help="H0 reset assertion on confirmed HCE timeout")
    args = parser.parse_args()
    build(args.step, args.cached_status, args.checked_reset)
