"""Decode the first nonzero pre-command register reported by the S20+ busy candidate."""
import re

import ufs_link_wire as link

request = link.request


def response(frame, serial, nonce):
    common, separator, detail = frame.partition(b" busy=")
    if not separator:
        report = link.response(frame, serial, nonce)
        if report["state"] == "busy":
            raise ValueError("busy register is missing")
        return report

    report = link.response(common + b"\n", serial, nonce)
    match = re.fullmatch(rb"(IE|UTRLDBR|UTMRLDBR|UTRLRSR|UTMRLRSR):([0-9a-f]{8})\n", detail)
    if report["state"] != "busy" or not match or not int(match[2], 16):
        raise ValueError("invalid first busy register")
    return dict(report, busy_register=match[1].decode("ascii"), busy_value=int(match[2], 16))
