"""Offline BV21 memory request and response bytes. No transport or service credit."""
import hmac
import re
import secrets
import struct


def request(key, due):
    if len(key) != 32 or due < 0 or due % 60:
        raise ValueError("expected per-boot key and slot")
    token = b"M/00000000/" + secrets.token_hex(16).encode()
    tag = hmac.digest(key, token + struct.pack(">I", due), "sha256").hex().encode()
    return token, b"GET /" + token + b"/" + tag + b" HTTP/1.0\r\n\r\n"


def decode(raw, token, key, expected_boot):
    header, sep, body = raw.partition(b"\r\n\r\n")
    if (not sep or header != f"HTTP/1.0 200 OK\r\nContent-Length: {len(body)}".encode()
            or not 64 < len(body) < 64 + 128*1024 or len(key) != 32
            or not re.fullmatch(rb"M/00000000/[0-9a-f]{32}", token)
            or not hmac.compare_digest(body[-32:], hmac.digest(key, token + body[:-32], "sha256"))):
        raise ValueError("invalid memory response")
    magic, boot, _, _, stop = struct.unpack_from("<4s16sIII", body)
    data = body[32:-32]
    if (magic != b"BV21" or not any(boot) or boot != expected_boot or stop > 5
            or not data.startswith(b"DTMEM1 boot_ms=") or not data.endswith(b"END DTMEM1\n")):
        raise ValueError("foreign boot or incomplete snapshot")
    return data
