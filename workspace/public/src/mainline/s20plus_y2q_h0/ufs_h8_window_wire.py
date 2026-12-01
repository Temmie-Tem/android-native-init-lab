"""Decode the two sequential S20+ Hibern8 observations from one nonce-bound reply."""
import re

import ufs_run_sample_wire as prior

request = prior.request
REGISTERS = ("utrlrsr", "hcs", "interrupt", "ahit")


def response(frame, serial, nonce):
    if not re.fullmatch(rb"[0-9a-f]{32}", nonce):
        raise ValueError("invalid challenge")
    prefix = b"\nY2Q7 R " + prior.build_id(serial) + b" " + nonce + b" "
    if not frame.startswith(prefix):
        raise ValueError("different build or nonce")
    payload = frame[len(prefix):]
    if not payload.startswith(b"p "):
        stop = prior.response(frame, serial, nonce)
        if stop["state"] == "sample":
            raise ValueError("single sample in window reply")
        return stop
    if not re.fullmatch(rb"p 0 00000001(?: [0-9a-f]{8}){7}\n", payload):
        raise ValueError("invalid passive window")
    words = [int(v, 16) for v in payload.split()[2:]]
    before = dict(zip(REGISTERS, words[:4]))
    after = dict(zip(REGISTERS, words[4:]))
    cleared = before["interrupt"] & ~after["interrupt"]
    comparable = after["utrlrsr"] == 1 and cleared == 0
    added = after["interrupt"] & ~before["interrupt"]
    return dict(state="window", sent=0, before=before, after=after, comparable=comparable,
                is_bits_cleared=cleared,
                new_hibern8_enter=bool(added & 0x40) if comparable else None,
                new_hibern8_exit=bool(added & 0x20) if comparable else None)
