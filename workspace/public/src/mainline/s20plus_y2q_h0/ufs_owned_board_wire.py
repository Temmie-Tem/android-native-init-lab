"""Fixed outcomes emitted by the one-way NOP board backend and its outer power/probe path."""
import re

from acm_nonce_h0 import build_id
from ufs_link_wire import request

UNSENT = {b"no-controller", b"register-failed", b"unbound", b"resource", b"power",
          b"clocks", b"version", b"guard", b"hold"}
SENT = {b"nop-stopped", b"timeout-hce-off", b"hold"}


def response(frame, serial, nonce):
    prefix = b"\nY2Q7 R " + build_id(serial) + b" " + nonce + b" "
    if not re.fullmatch(rb"[0-9a-f]{32}", nonce) or not frame.startswith(prefix):
        raise ValueError("foreign build or nonce")
    m = re.fullmatch(rb"([a-z-]+) ([01])\n", frame[len(prefix):])
    if not m or m[1] not in (SENT if m[2] == b"1" else UNSENT):
        raise ValueError("invalid board response")
    return dict(state=m[1].decode("ascii"), issued=int(m[2]))
