"""Run the packaged S20+ PID 1 and the passive window sampler over virtual USB2 ACM."""
import argparse
import json
import re

import build_ufs_h8_window_h0 as build
import ufs_h8_window_wire as wire
import verify_ufs_link_h0 as vm
from verify_ufs_run_sample_h0 import gate

OFFSETS = [0x34, 0x24, 0x58, 0x78, 0x60, 0x30, 0x20, 0x18, 0x60, 0x30, 0x20, 0x18]
START = (1, 0x10f, 0x400, 0)


def window(first, last, enter, exit_bit, cleared=0):
    expected = dict(state="window", sent=0, before=dict(zip(wire.REGISTERS, first)),
                    after=dict(zip(wire.REGISTERS, last)), comparable=enter is not None,
                    is_bits_cleared=cleared, new_hibern8_enter=enter, new_hibern8_exit=exit_bit)
    return [1, 0, 0, 0, *first, *last], expected, len(OFFSETS)


CASES = {
    "unchanged": window(START, START, False, False),
    "enter": window(START, (1, 0x10f, 0x440, 0), True, False),
    "exit": window(START, (1, 0x10f, 0x420, 0), False, True),
    "both": window(START, (1, 0x10f, 0x460, 0), True, True),
    "sticky-enter": window((1, 0x10f, 0x440, 100), (1, 0x10f, 0x440, 100), False, False),
    "old-enter-new-exit": window((1, 0x10f, 0x440, 0), (1, 0x10f, 0x460, 0), False, True),
    "high-bits": window((1, 0x8000010f, 0x80000400, 0xffffffff),
                        (1, 8, 0xa0000404, 0x80000001), False, False),
    "run-changed": window(START, (0, 8, 0x440, 0), None, None),
    "is-cleared": window(START, (1, 0x10f, 0x40, 0), None, None, cleared=0x400),
    "absent": (None, dict(state="no-controller", sent=0), 0),
    "board-power": (None, dict(state="power", sent=0), 0),
    "wrong-build": (None, None, 0),
}
for case, index, register, value in (
        ("ie", 1, "IE", 1), ("transfer-doorbell", 2, "UTRLDBR", 0xffffffff),
        ("task-doorbell", 3, "UTMRLDBR", 1), ("stopped", 4, "UTRLRSR", 0),
        ("unexpected-run", 4, "UTRLRSR", 3)):
    cells, expected, reads = gate(index, register, value)
    CASES[case] = (cells + [0] * 4, expected, reads)
CASES["disabled"] = ([0] * 12, dict(state="hce-off", sent=0), 1)


def verify(case):
    vm.EXP, vm.OUT, vm.wire = build.EXP, build.OUT, wire
    if case == "model":
        vm.model(h8_window=True)
        return
    out = build.EXP / ("vm-" + case)
    fixture = CASES[case]
    vm.run(case, out, fixture, sample_offsets=OFFSETS)
    gaps = re.findall(rb"Y2Q_WINDOW_GAP_NS (\d+)", (out/"console.log").read_bytes())
    if fixture[2] == len(OFFSETS):
        assert len(gaps) == 1 and int(gaps[0]) >= 100_000_000, gaps
    else:
        assert not gaps
    result = json.loads((out/"result.json").read_bytes())
    result["gap_ns"] = int(gaps[0]) if gaps else None
    (out/"result.json").write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("model", *CASES))
    verify(parser.parse_args().case)
