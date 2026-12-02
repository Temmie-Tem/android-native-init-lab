"""Decode one same-boot PM8150 configuration snapshot; no UFS or return authority."""
import re
import secrets

from acm_nonce_h0 import build_id


def request(serial):
    nonce = secrets.token_hex(16).encode()
    return nonce, b"\nY2QP L " + build_id(serial) + b" " + nonce + b"\n"


def response(frame, serial, nonce):
    prefix = b"\nY2QP R " + build_id(serial) + b" " + nonce + b" "
    if not re.fullmatch(rb"[a-f0-9]{32}", nonce) or not frame.startswith(prefix):
        raise ValueError("foreign PON frame")
    body = frame[len(prefix):]
    error = re.fullmatch(rb"pon-unavailable (-[1-9][0-9]{0,2})\n", body)
    if error:
        rc = int(error[1])
        if rc not in (-19, -16, -11, -5):
            raise ValueError("unknown PON result")
        return dict(state="unavailable", errno=rc)
    m = re.fullmatch(rb"pon-v1 ([0-9a-f]{2}) (04) ([0-9a-f]{24}) ([0-9a-f]{10})\n", body)
    if not m:
        raise ValueError("invalid PON snapshot")
    keys = bytes.fromhex(m[3].decode())
    reasons = bytes.fromhex(m[4].decode())
    return dict(state="snapshot", revision=int(m[1],16), subtype=4, key_registers=keys.hex(),
                both_s2_mode=keys[10] & 15, both_s2_enabled=bool(keys[11] & 128),
                power_s2_enabled=bool(keys[3] & 128), resin_s2_enabled=bool(keys[7] & 128),
                pon_reason=reasons[0], warm_reason=reasons[1], poff_reason=reasons[2],
                off_sequence=reasons[3], s3_reason=reasons[4])
