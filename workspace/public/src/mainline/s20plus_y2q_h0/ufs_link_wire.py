"""One build- and nonce-bound S20+ link request and its complete ACM report."""
import re
import secrets

from acm_nonce_h0 import build_id


def request(serial):
    nonce = secrets.token_hex(16).encode()
    return nonce, b"\nY2Q7 L "+build_id(serial)+b" "+nonce+b"\n"


def classify(sent, before, interrupt, code, after):
    if not sent:
        if code or after:
            return set()
        if before & 0x30:
            return {"hcs-error"} if not interrupt else set()
        if before & 1:
            return {"present"} if not interrupt else set()
        if before & 8:
            return {"stale"} if interrupt else set()
        if interrupt:
            return set()
        if before:
            return {"not-ready"}
        return {"no-controller","register-failed","unbound","power","clocks","resource","version","hce-off","busy","not-ready"}
    if before & 0x31 or not before & 8:
        return set()
    if interrupt & ~0x504:
        return {"error"} if not code and not after else set()
    if not interrupt & 0x400:
        return {"timeout"} if not code and not after else set()
    if after & 0x30:
        return {"hcs-after"}
    if code:
        return {"result"}
    if not after & 1:
        return {"no-device"}
    return {"linked-with-uic-error" if interrupt & 4 else "linked"}


def response(frame, serial, nonce):
    if not re.fullmatch(rb"[a-f0-9]{32}", nonce):
        raise ValueError("invalid challenge")
    m = re.fullmatch(rb"\nY2Q7 R ([a-f0-9]{32}) ([a-f0-9]{32}) ([a-z-]+) ([01]) "
                     rb"([0-9a-f]{8}) ([0-9a-f]{8}) ([0-9a-f]{2}) ([0-9a-f]{8})\n",frame)
    if not m or m[1] != build_id(serial) or m[2] != nonce:
        raise ValueError("incomplete or uncorrelated link report")
    state = m[3].decode()
    values = [int(field,16) for field in m.groups()[3:]]
    if state not in classify(*values):
        raise ValueError("link state contradicts the reported registers")
    return dict(state=state, **dict(zip(("sent","before","interrupt","code","after"),values)))
