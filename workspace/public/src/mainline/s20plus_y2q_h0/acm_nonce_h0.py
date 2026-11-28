"""S20+ one-request ACM wire format; nonce freshness is supplied by the host."""
import re
import secrets

from tlmm_live_h0 import report


def build_id(serial):
    match = re.fullmatch(r"y2q-([0-9a-f]{32})", serial)
    if not match:
        raise ValueError("unexpected ACM build serial")
    return match[1].encode("ascii")


def request(serial):
    challenge = secrets.token_hex(16).encode("ascii")
    return challenge, b"\nY2Q6 Q " + build_id(serial) + b" " + challenge + b"\n"


def response(frame, serial, challenge):
    if not re.fullmatch(rb"[0-9a-f]{32}", challenge):
        raise ValueError("invalid host nonce")
    match = re.fullmatch(rb"\nY2Q6 R ([0-9a-f]{32}) ([0-9a-f]{32}) ([0-9a-f]{3})\n", frame)
    if not match or match[1] != build_id(serial) or match[2] != challenge:
        raise ValueError("incomplete or uncorrelated ACM reply")
    state = int(match[3], 16)
    facts = report(state)
    if facts["outer_return"] is None:
        raise ValueError("incomplete first flush in PID1 reply")
    return state, facts
