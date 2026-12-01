"""Decode only completed local attributes from a build- and nonce-bound S20+ reply."""
import re

from acm_nonce_h0 import build_id
from ufs_link_wire import request

FIELDS = ("tx0_fsm_first", "pa_pwrmode", "tx_gear", "rx_gear",
          "active_tx_lanes", "active_rx_lanes", "tx0_fsm_last")
PREP_STOPS = {b"no-controller", b"register-failed", b"unbound", b"resource",
              b"clocks", b"power", b"version", b"guard"}


def response(frame, serial, nonce):
    prefix = b"\nY2Q7 R " + build_id(serial) + b" " + nonce + b" "
    if not re.fullmatch(rb"[0-9a-f]{32}", nonce) or not frame.startswith(prefix):
        raise ValueError("different build or nonce")
    payload = frame[len(prefix):]
    if re.fullmatch(rb"m7 (00000000|00000400)( [0-9a-f]{8}){7}\n", payload):
        initial, *values = (int(v, 16) for v in payload.split()[1:])
        return dict(state="attributes", issued=7, initial_is=initial, **dict(zip(FIELDS, values)))
    state, sep, tail = payload.partition(b" ")
    if state in PREP_STOPS and sep and tail == b"0\n":
        return dict(state=state.decode(), issued=0)
    m = re.fullmatch(rb"stop (guard|baseline|completion|result) ([0-7]) ([0-9a-f]{8}) ([0-9a-f]{8}) ([0-9a-f]{2})\n", payload)
    if m:
        reason = m[1].decode()
        issued, initial, last, code = [int(field, 16) for field in m.groups()[1:]]
        if initial not in (0, 0x400):
            valid = reason in ("baseline", "guard") and issued == 0 and last == initial and code == 0
        elif reason == "result":
            valid = issued > 0 and last == 0x400 and code != 0
        elif reason == "completion":
            valid = issued > 0 and last != 0x400 and code == 0
        elif reason == "baseline":
            valid = issued < 7 and last != 0 and code == 0
        else:
            # A guard can fail with the preceding completion or after the
            # new baseline was cleared. There is no eighth command setup.
            valid = (code == 0 and last in (0, 0x400) and
                     (issued != 7 or last == 0x400) and (issued != 0 or last in (0, initial)))
        if valid:
            return dict(state="stop", reason=reason, issued=issued, initial_is=initial, last_is=last, result=code)
    raise ValueError("inconsistent or incomplete local GET reply")
