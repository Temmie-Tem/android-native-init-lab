"""Validate the fixed command's reply on an already authenticated installed-SSH session."""
import hashlib
import hmac
import ipaddress
import re
import struct
import uuid

from . import lan


def verify_reply(body, *, challenge, earlier_boot, expected_sha256, init_inode, notice, plan,
                 source_port=None):
    """The caller pins the new host key, approved client, private interface and destination."""
    if not all(re.fullmatch('[0-9a-f]{64}', value) for value in (challenge, expected_sha256)):
        raise ValueError('invalid expected service digest or SSH challenge')
    if len(body) > 1024 or not body.endswith(b'\n'):
        raise ValueError('incomplete or oversized service proof')
    lines = body.split(b'\n')
    if len(lines) != 8 or lines[-2] != b'M4_SERVICE_SHA256 ' + expected_sha256.encode('ascii'):
        raise ValueError('local service receipt differs from the earlier write')
    boot = lines[2].decode('ascii')
    if str(uuid.UUID(boot)) != boot or boot == str(uuid.UUID(earlier_boot)) or boot != notice['boot']:
        raise ValueError('readback requires a different canonical boot ID')
    facts = dict(challenge=challenge, boot=boot, device=notice['device'], inode=2, exe=init_inode, station=notice['station'])
    lan.verify_reply(facts, plan, b'\n'.join(lines[:6]) + b'\n', source_port=source_port)
    return dict(boot=boot, file_sha256=expected_sha256)


def _authenticated_notice(packet, source, tag_name, payload_size, *, key, host_cidr, earlier_boot):
    """Return the signed on-link destination to the host's pinned SSH transport."""
    if len(key) != 32 or len(packet) != 84 + payload_size or packet[:8] != tag_name:
        raise ValueError('invalid LAN lease notice')
    body, tag = packet[:-32], packet[-32:]
    if not hmac.compare_digest(hmac.new(key, body, hashlib.sha256).digest(), tag):
        raise ValueError('unauthenticated LAN lease notice')
    boot = body[8:44].decode('ascii')
    host = ipaddress.IPv4Interface(host_cidr)
    station = ipaddress.IPv4Address(body[44:48])
    if (str(uuid.UUID(boot)) != boot or boot == str(uuid.UUID(earlier_boot)) or
            body[48:52] != host.ip.packed or station != ipaddress.IPv4Address(source) or
            not lan.valid_lan(host.ip) or station not in host.network or not lan.valid_lan(station) or
            station in (host.ip, host.network.network_address, host.network.broadcast_address)):
        raise ValueError('boot, peer or source of LAN lease notice differs')
    return dict(boot=boot, station=str(station)), body[52:]

def verify_lease_notice(packet, source, *, key, host_cidr, earlier_boot):
    notice, payload = _authenticated_notice(packet, source, b'S22LAN01', 8, key=key, host_cidr=host_cidr,
                                      earlier_boot=earlier_boot)
    device, = struct.unpack('>Q', payload)
    if not 0 < device <= 0xffffffff:
        raise ValueError('invalid admitted block device')
    return dict(notice, device=device)


def verify_release(packet, source, *, key, host_cidr, earlier_boot, notice, service, post_block_sha256):
    end, payload = _authenticated_notice(packet, source, b'S22END01', 84, key=key, host_cidr=host_cidr,
                                         earlier_boot=earlier_boot)
    digest, block, writes, blocks, uptime_ms = struct.unpack('>32s32sIQQ', payload)
    if (end != dict(boot=notice['boot'], station=notice['station']) or end['boot'] != service['boot'] or digest.hex() != service['file_sha256'] or
            block.hex() != post_block_sha256 or writes or blocks or not 60_000 <= uptime_ms < 555_000):
        raise ValueError('inconsistent read-only service release')
    return dict(boot=end['boot'], digest=digest.hex(), post_block_sha256=block.hex(),
                writes=writes, blocks=blocks, released_ms=uptime_ms)
