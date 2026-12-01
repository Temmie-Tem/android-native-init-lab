"""Decode the one-shot NOP outcome from the build- and challenge-bound ACM frame."""
import re

from acm_nonce_h0 import build_id
from ufs_link_wire import request

UNSENT = {b"no-controller", b"register-failed", b"unbound", b"resource", b"power",
          b"clocks", b"version", b"guard", b"list-unowned"}
SENT = {b"nop-in", b"uncertain", b"bad-response"}


def response(frame, serial, nonce):
    prefix = b"\nY2Q7 R " + build_id(serial) + b" " + nonce + b" "
    if not re.fullmatch(rb"[0-9a-f]{32}", nonce) or not frame.startswith(prefix):
        raise ValueError("different NOP build or challenge")
    match = re.fullmatch(rb"([a-z-]+) ([01])\n", frame[len(prefix):])
    if not match:
        raise ValueError("incomplete NOP outcome")
    state, issued = match.groups()
    if state not in (SENT if issued == b"1" else UNSENT):
        raise ValueError("inconsistent NOP outcome")
    return dict(state=state.decode("ascii"), issued=int(issued))
