"""Test the packaged S20+ PID 1, fixed NOP and slot ownership on media-free QEMU."""
import argparse

import build_ufs_nop_h0 as build
import ufs_nop_wire as wire
import verify_ufs_link_h0 as vm

CASES = {
    "owned": (0, "nop-in", 1),
    "unowned": (1, "list-unowned", 0),
    "different-base": (2, "list-unowned", 0),
    "stopped": (3, "guard", 0),
    "board-power": (0, "power", 0),
    "wrong-build": (0, None, 0),
}


def verify(case):
    vm.EXP, vm.OUT, vm.wire = build.EXP, build.OUT, wire
    if case == "model":
        vm.model(nop=True)
        return
    mode, state, issued = CASES[case]
    expected = dict(state=state, issued=issued) if state else None
    vm.run(case, build.EXP / ("vm-" + case), (None, expected, 0), nop_mode=mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("model", *CASES))
    verify(parser.parse_args().case)
