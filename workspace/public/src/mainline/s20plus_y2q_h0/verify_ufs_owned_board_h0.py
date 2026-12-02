"""Run the packaged board PID 1 with the shared transaction in a virtual USB/UFS kernel."""
import argparse
import sys

import build_ufs_owned_board_h0 as board
import verify_ufs_link_h0 as vm
import verify_ufs_nop_owned_h0 as prior
from ufs_owned_board_wire import request, response

CASES = {**prior.CASES, "board-power": (0, "power", 0)}
check_terminal = prior.check_terminal


def check_writes(case, events):
    if case == "board-power":
        assert not any(s.startswith("ufs_mmio_write ") for s in events)
    else:
        prior.check_writes(case, events)


def verify(case):
    vm.OUT, vm.EXP, vm.wire = board.OUT, board.EXP, sys.modules[__name__]
    if case == "model":
        vm.model(owned_board=True)
        return
    mode, state, issued = CASES[case]
    expected = dict(state=state, issued=issued) if state else None
    vm.run(case, board.EXP/("vm-"+case), (None, expected, 0), nop_mode=mode,
           swap_input=board.EXP, owned=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", choices=("model", *CASES))
    verify(p.parse_args().case)
