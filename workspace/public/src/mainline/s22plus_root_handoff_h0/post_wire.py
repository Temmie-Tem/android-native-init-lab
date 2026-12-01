"""Decode the authenticated installed-root observation after the late witness."""
import hashlib
import hmac
import struct

FORMAT = struct.Struct('<QIIQQQQ')
DOMAIN = b'G0Q-DEBIAN-DOWNLOAD-RAM-v1'


def decode(raw, witness, key, identity, *, vm):
    if len(witness) != 168 or len(raw) != 216 or len(key) != 32 or len(identity) != 32:
        raise ValueError('invalid handoff frame length')
    def authentic(frame, kind):
        tag = hmac.digest(key, DOMAIN + identity + bytes([kind]) + frame[:-32], 'sha256')
        return hmac.compare_digest(frame[-32:], tag)
    if (witness[:8] != b'G030WIT1' or witness[8:40] != identity or not authentic(witness, 17) or
            raw[:8] != (b'G0QH0PID' if vm else b'G0QP1R01') or
            raw[8:136] != witness[8:136] or not authentic(raw, 30)):
        raise ValueError('handoff attestation belongs to a different operation')
    before = struct.unpack_from('<Q', witness, 128)[0]
    after, error, proved, device, root, executable, flags = FORMAT.unpack_from(raw, 136)
    if not 60000 <= before <= after < 540000 or error > 4095:
        raise ValueError('handoff result outside the observed boot or return window')
    if error:
        if any((proved, device, root, executable, flags)):
            raise ValueError('failed handoff contains execution proof')
    elif after >= 510000 or proved != 1 or not device or root != 2 or executable <= 2 or flags != 15:
        raise ValueError('incomplete read-only installed PID1 evidence')
    return dict(installed_pid1=bool(proved), errno=error, boottime_ms=after)


def return_nonce(module_record, post_record):
    return hashlib.sha256(hashlib.sha256(module_record).digest() +
                          hashlib.sha256(post_record).digest()).digest()
