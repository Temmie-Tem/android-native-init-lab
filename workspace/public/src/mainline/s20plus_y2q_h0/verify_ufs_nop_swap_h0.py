"""ARM64 VM-only UFS list replacement, using the retained PID 1 over USB ACM."""
import argparse
import hashlib
import re
import sys

import build_ufs_nop_h0 as prior
import verify_ufs_link_h0 as vm
from acm_nonce_h0 import build_id
from ufs_link_wire import request

EXP = prior.EXP.with_name("s20plus-y2q-ufs-nop-swap-h0-20261202")
AP = "144c9e7e7277eeef9c7103bd02e25563dd687861c34e2a2607dd342964dd9d7f"
CASES = {"swapped": (0, "nop-restored", 1), "missing-owner": (1, "guard", 0),
         "stopped": (2, "guard", 0), "wrong-build": (0, None, 0)}
VALID = {b"guard 0", b"hold 0", b"hold 1", b"unsent-restored 0",
         b"unproved-restored 1", b"nop-restored 1", b"resource 0"}


def decode_report(frame, serial, nonce, valid):
    if not re.fullmatch(rb"[0-9a-f]{32}", nonce):
        raise ValueError("invalid challenge")
    prefix = b"\nY2Q7 R " + build_id(serial) + b" " + nonce + b" "
    if not frame.startswith(prefix) or not frame.endswith(b"\n"):
        raise ValueError("different build, nonce or framing")
    payload = frame[len(prefix):-1]
    if payload not in valid:
        raise ValueError("invalid swap result")
    state, issued = payload.split()
    return dict(state=state.decode(), issued=int(issued))


def response(frame, serial, nonce):
    return decode_report(frame, serial, nonce, VALID)


def check_writes(case, events):
    writes = []
    for line in events:
        if line.startswith("ufs_mmio_write "):
            match = re.fullmatch(r"ufs_mmio_write addr 0x([a-f0-9]+) data 0x([a-f0-9]+) size 4", line)
            assert match, line
            writes.append(tuple(int(field, 16) for field in match.groups()))
    if case == "wrong-build":
        assert not writes
        return
    # Previous VM owner initializes the empty controller before the experiment.
    assert [reg for reg, value in writes[:5]] == [0x34, 0x90, 0x50, 0x54, 0x60]
    assert writes[:2] == [(0x34, 1), (0x90, 0x16)]
    old = writes[2:4]
    assert writes[4] == (0x60, int(case != "stopped"))
    if case == "swapped":
        new = writes[6:8]
        assert old != new and [reg for reg, value in new] == [0x50, 0x54]
        assert writes[5:] == [(0x60, 0), *new, (0x60, 1), (0x58, 1),
                              (0x60, 0), *old, (0x60, 1)]
    else:
        assert len(writes) == 5


def verify(case):
    assert hashlib.sha256((prior.EXP/"packaged/AP.tar.md5").read_bytes()).hexdigest() == AP
    vm.OUT, vm.EXP, vm.wire = prior.OUT, EXP, sys.modules[__name__]
    if case == "model":
        vm.model(nop_swap=True)
        return
    mode, state, issued = CASES[case]
    expected = dict(state=state, issued=issued) if state else None
    vm.run(case, EXP/("vm-" + case), (None, expected, 0), nop_mode=mode, swap_input=prior.EXP)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", choices=("model", *CASES))
    verify(p.parse_args().case)
