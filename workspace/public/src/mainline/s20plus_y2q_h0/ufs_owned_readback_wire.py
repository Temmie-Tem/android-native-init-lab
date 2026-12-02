"""Read-only cached NOP status on S20+ ACM. These frames confer no return authority."""
import re
import secrets

from acm_nonce_h0 import build_id
from ufs_owned_board_wire import SENT, UNSENT

NONCE = re.compile(rb"[0-9a-f]{32}")


def query_request(serial, operation_nonce):
    if not NONCE.fullmatch(operation_nonce):
        raise ValueError("invalid original operation nonce")
    build = build_id(serial)
    while True:
        challenge = secrets.token_hex(16).encode("ascii")
        if challenge != operation_nonce:
            return challenge, b" ".join((b"Y2Q7 Q", build, operation_nonce, challenge)) + b"\n"


def query_response(frame, serial, operation_nonce, challenge):
    if (not NONCE.fullmatch(operation_nonce) or not NONCE.fullmatch(challenge)
            or operation_nonce == challenge):
        raise ValueError("invalid readback nonces")
    prefix = b" ".join((b"\nY2Q7 S", build_id(serial), operation_nonce, challenge)) + b" "
    if not frame.startswith(prefix):
        raise ValueError("readback does not match this build, operation and query")
    match = re.fullmatch(rb"([a-z-]+) ([01])\n", frame[len(prefix):])
    if not match or match[1] not in (SENT if match[2] == b"1" else UNSENT):
        raise ValueError("invalid cached NOP outcome")
    return frame[len(prefix):-1]
