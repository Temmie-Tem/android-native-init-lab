"""Replay fixed retained register samples through the packaged ARM64 PID 1 over USB2 ACM."""
import argparse

import build_ufs_run_sample_h0 as build
import ufs_run_sample_wire as wire
import verify_ufs_link_h0 as vm


def snapshot(task, hcs, interrupt):
    return ([1, 0, 0, 0, 1, task, hcs, interrupt],
            dict(state="sample", sent=0, utrlrsr=1, utmrlrsr=task, hcs=hcs, interrupt=interrupt), 8)


def gate(index, name, value):
    inputs = [1, 0, 0, 0, 1, 1, 0x10f, 0x400]
    inputs[index] = value
    return inputs, dict(state="gate", sent=0, register=name, value=value), index + 1


CASES = {
    "ml054-pattern": snapshot(1, 0x10f, 0x400),
    "ready-no-presence": snapshot(0, 8, 0),
    "present-with-errors": snapshot(1, 0x3f, 0x484),
    "zero-status": snapshot(0, 0, 0),
    "mixed-high-bits": snapshot(0x80000000, 0xf000010f, 0x80000060),
    "ie": gate(1, "IE", 1),
    "transfer-doorbell": gate(2, "UTRLDBR", 0xffffffff),
    "task-doorbell": gate(3, "UTMRLDBR", 0x80000000),
    "stopped": gate(4, "UTRLRSR", 0),
    "different-run-value": gate(4, "UTRLRSR", 3),
    "disabled": ([0] * 8, dict(state="hce-off", sent=0), 1),
    "absent": (None, dict(state="no-controller", sent=0), 0),
    "wrong-build": (None, None, 0),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("model", *CASES))
    case = parser.parse_args().case
    vm.EXP, vm.OUT, vm.wire = build.EXP, build.OUT, wire
    if case == "model":
        vm.model(run_sample=True)
    else:
        vm.run(case, build.EXP / ("vm-" + case), CASES[case])
