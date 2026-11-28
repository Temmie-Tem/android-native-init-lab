"""Build the RAM/ACM observation candidate from the qualified reservation recipe."""
import argparse
from pathlib import Path
import subprocess
from types import SimpleNamespace

import build_tlmm_reserved_h0 as reserved
import tlmm_live_h0 as reader

base = reserved.prior.base
EXP = reserved.EXP.with_name("s20plus-y2q-tlmm-live-h0-20261129")
OUT = EXP / "candidate"


def ram_inputs(out, nonce):
    original = Path(base.__file__)
    old = '    elf = out/"ramfs/init"'
    new = '''    (out/"live-acm.h").write_bytes((HERE/"live-acm.h").read_bytes())
    with (HERE/"tlmm-live-init.patch").open("rb") as patch:
        run(["patch", "--batch", "--fuzz=0", "-p1"], cwd=out, stdin=patch)
''' + old
    producer = base.local_adapter(original, "447e2c4bcbe55e50d01cc347db671a1aaccbdb31083b16619923bafd1b352671",
                                  [(old, new)], {})
    meta = producer.ram_inputs(out, nonce)
    board = out / "board.dtb"
    if meta["board"] != reserved.OLD_BOARD:
        raise ValueError("unexpected source board")
    subprocess.run(["fdtput", "-ti", board, reserved.NODE, "gpio-reserved-ranges", "20", "4", "40", "4"], check=True)
    meta["board"] = base.sha(board.read_bytes())
    if meta["board"] != reserved.BOARD:
        raise ValueError("reservation board differs")
    return meta


def main(step):
    recipe = base.local_adapter(Path(reserved.prior.__file__),
        "51246556e40fa5cd1b9cc1c2ce2ec148be3b669ece8a93f2448d08d958b431d4", [
         ('    apply("tlmm-flush-hooks.patch")', '\n'.join('    apply("' + name + '")' for name in
          ("tlmm-flush-hooks.patch", "tlmm-gpio-hooks.patch", "tlmm-direction-hooks.patch",
           "tlmm-reserved-hooks.patch", "tlmm-live-hooks.patch"))),
         ('!= "' + reserved.OLD_BOARD + '"', '!= "' + reserved.BOARD + '"'),
         ('profile="tlmm-flush-h0"', 'profile="tlmm-live-h0"')], {})
    recipe.base = SimpleNamespace(**{**vars(base), "ram_inputs": ram_inputs})
    recipe.EXP, recipe.OUT, recipe.reader = EXP, OUT, reader
    (recipe.build_kernel if step == "kernel" else recipe.package)()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("kernel", "package"))
    main(parser.parse_args().step)
