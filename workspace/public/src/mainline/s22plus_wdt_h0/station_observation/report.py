"""Decode a captured candidate descriptor; no device or network access."""
import argparse
import hashlib
import hmac
import json
from pathlib import Path
import re
import struct


def decode(product, key):
    match = re.fullmatch(r'WOBS1-([0-9a-f]{32})-(00|01|03|07|0f)-([0-9a-f]{2})-([0-9a-f]{32})-([0-9a-f]{32})', product)
    if not match or len(key) != 32:
        raise ValueError('invalid observation descriptor')
    body, tag = product.rsplit('-', 1)
    if not hmac.compare_digest(hmac.digest(key, body.encode('ascii'), 'sha256')[:16].hex(), tag):
        raise ValueError('descriptor authentication failed')
    boot, flags, status, digest, _ = match.groups()
    n = int(flags, 16)
    if boot == '0'*32:
        raise ValueError('inconsistent observation')
    return dict(boot=boot, association_confirmed=bool(n&1), address_confirmed=bool(n&2),
                first_send_entered=bool(n&4), datagram_accepted_locally=bool(n&8),
                service_status=int(status, 16), frame_digest=digest if n&4 else None)


def join_packet(report, packet, key, binding):
    if len(packet) != 164 or not report['first_send_entered']:
        raise ValueError('missing first send attempt or wrong frame size')
    if not hmac.compare_digest(hmac.digest(key, packet[:-32], 'sha256'), packet[-32:]):
        raise ValueError('invalid Wi-Fi frame MAC')
    if (packet[:9] != b'S22APTQ1\x05' or packet[9:25].hex() != report['boot'] or
            len(binding) != 32 or packet[57:89] != binding or packet[89:92] != b'\x00)\x01' or
            not 0 < struct.unpack('>Q', packet[92:100])[0] < 105000 or
            packet[100:132] != hashlib.sha256(b'W12/USB-route/1').digest() or
            hashlib.sha256(packet).digest()[:16].hex() != report['frame_digest']):
        raise ValueError('different boot, request or candidate')
    return True


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board',type=Path)
    parser.add_argument('descriptor',type=Path)
    parser.add_argument('--datagram',type=Path)
    opts=parser.parse_args()
    key=(opts.board/'wifi.key').read_bytes()
    report=decode(opts.descriptor.read_text().rstrip('\n'),key)
    report['matched_received_packet'] = (join_packet(report,opts.datagram.read_bytes(),key,
        (opts.board/'binding').read_bytes()) if opts.datagram is not None else None)
    print(json.dumps(report,sort_keys=True))
