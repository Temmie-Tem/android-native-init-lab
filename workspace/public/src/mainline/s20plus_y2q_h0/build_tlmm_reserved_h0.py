"""Build the y2q upstream GPIO-reservation trial with sparse boundary receipts."""
import argparse
import hashlib
from pathlib import Path
import subprocess

import build_tlmm_flush_h0 as prior
import tlmm_reserved_h0 as reader

EXP = prior.EXP.with_name("s20plus-y2q-tlmm-reserved-h0-20261129")
OUT = EXP / "candidate"
NODE = "/soc@0/pinctrl@f100000"
OLD_BOARD = "541e220217f8bf0b65d4c18743a4ae6f8e7c35d6e5d9bc4497cda99655b433b8"

BOARD = "9b8ea2ea75290134a0af4611f8873c2131246af0f7d3a70d7ced004754245019"

def reserve(meta):
    board = OUT / "board.dtb"
    if meta["board"] != OLD_BOARD or hashlib.sha256(board.read_bytes()).hexdigest() != OLD_BOARD:
        raise ValueError("unexpected predecessor board")
    subprocess.run(["fdtput", "-ti", board, NODE, "gpio-reserved-ranges", "20", "4", "40", "4"], check=True)
    meta["board"] = hashlib.sha256(board.read_bytes()).hexdigest()


def recipe():
    return prior.base.local_adapter(
        Path(prior.__file__), "51246556e40fa5cd1b9cc1c2ce2ec148be3b669ece8a93f2448d08d958b431d4",
        [('    match_initrd_extent(meta)', '    match_initrd_extent(meta)\n    reserve(meta)'),
         ('    apply("tlmm-flush-hooks.patch")', '\n'.join('    apply("' + name + '")' for name in
          ("tlmm-flush-hooks.patch", "tlmm-gpio-hooks.patch", "tlmm-direction-hooks.patch", "tlmm-reserved-hooks.patch"))),
         ('!= "' + OLD_BOARD + '"', '!= EXPECTED_BOARD'),
         ('profile="tlmm-flush-h0"', 'profile="tlmm-reserved-h0"')], {"reserve": reserve, "EXPECTED_BOARD": BOARD})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("kernel", "package"))
    args = parser.parse_args()
    build = recipe()
    build.EXP, build.OUT, build.reader = EXP, OUT, reader
    (build.build_kernel if args.step == "kernel" else build.package)()
