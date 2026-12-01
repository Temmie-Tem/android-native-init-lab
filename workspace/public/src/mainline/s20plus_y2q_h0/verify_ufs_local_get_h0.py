"""Exercise the packaged local GET producer, mailbox guards and ACM receiver on the host."""
import argparse
import json
import re

import build_ufs_local_get_h0 as build
import ufs_local_get_wire as wire
import verify_ufs_link_h0 as vm

SELECTORS = (0x41, 0x1571, 0x1568, 0x1583, 0x1560, 0x1580, 0x41)
H8 = (1, 0x11, 1, 1, 2, 2, 1)
OTHER = (4, 0x11, 4, 3, 1, 2, 4)


def success(values, fault=0, initial=0x400, returned=None):
    return [*values, fault, 1, 0, initial, 0], dict(state="attributes", issued=7, initial_is=initial,
                                                    **dict(zip(wire.FIELDS, returned or values)))


def stop(fault, reason, issued, last, code=0, initial=0x400):
    return [*H8, fault, 1, 0, initial, 0], dict(state="stop", reason=reason, issued=issued,
                                                initial_is=initial, last_is=last, result=code)


CASES = {
    "h8": success(H8),
    "asymmetric": success(OTHER, initial=0),
    "first-get-wakes": success(H8, 6, returned=(4, *H8[1:-1], 4)),
    "fsm-changed": success((*H8[:-1], 4)),
    "delayed": success(OTHER, 10),
    "sticky": stop(1, "baseline", 0, 0x400),
    "timeout": stop(2, "completion", 1, 0),
    "result-error": stop(3, "result", 1, 0x400, 1),
    "uic-error": stop(4, "completion", 1, 0x404),
    "run-lost": stop(5, "guard", 1, 0x400),
    "hibern8-exit": stop(7, "completion", 1, 0x420),
    "seventh-error": stop(8, "result", 7, 0x400, 1),
    "reasserted-before-issue": stop(9, "baseline", 0, 0x400),
    "native-get": stop(11, "result", 1, 0x400, 1, initial=0),
    "mixed-initial": stop(0, "baseline", 0, 0x404, initial=0x404),
    "run-off": ([*H8, 0, 0, 0, 0x400, 0], dict(state="guard", issued=0)),
    "auto-h8": ([*H8, 0, 1, 100, 0x400, 0], dict(state="guard", issued=0)),
    "doorbell": ([*H8, 0, 1, 0, 0x400, 1], dict(state="guard", issued=0)),
    "absent": (None, dict(state="no-controller", issued=0)),
    "board-power": (None, dict(state="power", issued=0)),
    "wrong-build": (None, None),
}


def verify(case):
    vm.EXP, vm.OUT, vm.wire = build.EXP, build.OUT, wire
    if case == "model":
        vm.model(local_get=True)
        return
    out = build.EXP / ("vm-" + case)
    cells, expected = CASES[case]
    vm.run(case, out, (cells, expected, 0), local_get=True)
    lines = (out / "console.log").read_bytes()
    trace = re.findall(rb"GET_(IS|WRITE) ([0-9a-f]+)(?: ([0-9a-f]+))?", lines)
    writes = [(int(a,16),int(b,16)) for kind,a,b in trace if kind == b"WRITE"]
    issued = expected["issued"] if expected else 0
    wanted = []
    for i, selector in enumerate(SELECTORS[:issued]):
        if i or cells[10]:
            wanted.append((0x20,0x400))
        wanted.extend([(0x94,selector << 16),(0x98,0),(0x9c,0),(0x90,1)])
    if case == "sticky":
        wanted = [(0x20,0x400)]
    if case == "reasserted-before-issue":
        wanted = [(0x20,0x400),(0x94,0x410000),(0x98,0),(0x9c,0)]
    assert writes == wanted, writes
    for i,(kind, reg, value) in enumerate(trace):
        if kind == b"WRITE" and int(reg,16) == 0x90:
            assert trace[i-1] == (b"IS",b"00000000",b""), "missing zero before issue"
    if expected:
        result = json.loads((out/"result.json").read_bytes())
        assert result["state"] == expected
        assert result["media_commands"] == 0
    print("Verified candidate write sequence:", writes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("model", *CASES))
    verify(parser.parse_args().case)
