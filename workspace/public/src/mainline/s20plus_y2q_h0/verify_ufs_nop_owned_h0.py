"""Exercise the one-way S20+ NOP and return decision on a diskless ARM64 VM."""
import argparse
import hashlib
import re
import sys

import verify_ufs_nop_swap_h0 as swap
from ufs_link_wire import request

EXP = swap.EXP.with_name("s20plus-y2q-ufs-nop-owned-h0-20261202")
CASES = {"nop-stop": (0, "nop-stopped", 1), "late-stop": (1, "timeout-hce-off", 1),
         "hce-stuck": (2, "hold", 1), "stopped": (3, "guard", 0),
         "wrong-build": (0, None, 0)}
VALID = {b"nop-stopped 1", b"timeout-hce-off 1", b"hold 1", b"hold 0", b"guard 0", b"resource 0"}


def response(frame, serial, nonce):
    return swap.decode_report(frame, serial, nonce, VALID)


def check_writes(case, events):
    mmio = []
    for line in events:
        if line.startswith("ufs_mmio_"):
            m = re.fullmatch(r"ufs_mmio_(read|write) addr 0x([a-f0-9]+) data 0x([a-f0-9]+) size 4", line)
            assert m, line
            mmio.append((m[1], int(m[2], 16), int(m[3], 16)))
    writes = [(reg, value) for op, reg, value in mmio if op == "write"]
    if case == "wrong-build":
        assert not writes
        return
    old = writes[2:4]
    assert [reg for reg, _ in old] == [0x50, 0x54]
    assert writes[:5] == [(0x34, 1), (0x90, 0x16), *old, (0x60, int(case != "stopped"))]
    if case == "stopped":
        assert len(writes) == 5
        return
    new = writes[6:8]
    assert [reg for reg, _ in new] == [0x50, 0x54] and old != new
    expected = [(0x60, 0), *new, (0x60, 1), (0x58, 1), (0x60, 0)]
    if case == "late-stop":
        expected.append((0x34, 0))
        i = mmio.index(("write", 0x34, 0))
        assert mmio[i+1:i+3] == [("read", 0x34, 0), ("read", 8, 0x400)]
    assert writes[5:] == expected
    if case == "hce-stuck":
        i = mmio.index(("write", 0x58, 1))
        hce = [value for op, reg, value in mmio[i:] if op == "read" and reg == 0x34]
        assert len(hce) > 2 and set(hce) == {1}


def check_terminal(case, log):
    off = case == "late-stop"
    grant = case in ("nop-stop", "late-stop")
    expected = (f"Y2Q_OWNED_END run=0 hce={int(not off)} db=0 old={int(case == 'stopped')} "
                f"intact=1 return={int(grant)} version=400").encode()
    assert log.count(expected) == 1
    assert log.count(b"Y2Q_FIXTURE_DROP_HCE_DISABLE") == int(case == "hce-stuck")


def verify(case):
    prior = swap.prior
    assert hashlib.sha256((prior.EXP/"packaged/AP.tar.md5").read_bytes()).hexdigest() == swap.AP
    vm = swap.vm
    vm.OUT, vm.EXP, vm.wire = prior.OUT, EXP, sys.modules[__name__]
    if case == "model":
        EXP.mkdir(parents=True, exist_ok=True)
        vm.model(nop_owned=True)
        return
    mode, state, issued = CASES[case]
    expected = dict(state=state, issued=issued) if state else None
    vm.run(case, EXP/("vm-"+case), (None, expected, 0), nop_mode=mode, swap_input=prior.EXP, owned=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("model", *CASES))
    verify(parser.parse_args().case)
