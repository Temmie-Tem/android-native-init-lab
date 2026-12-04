"""Two-boot host exchange on an already pinned M4 TLS socket, inside one attended owner.

The caller owns USB/port selection, absolute shutdown of the socket at the owner
deadline, and exact authority/recovery checks immediately before each control.
"""
import hashlib
import secrets
import ssl
import struct
import uuid

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from mainline.s22plus_native_data_backup_h0 import receive_tls
from s22plus_native_records_v3 import publish, read, require, verify

READY = struct.Struct('>32s32sIIIQ')
CLOSED = struct.Struct('>32s32s32sIIQQ')
# READY: identity, block hash, tree rows, gate writes, proof flags, guest milliseconds.
# Flags 0..3: pinned geometry, clean no-replay ext4, checked tree, read-only media.
# A additionally requires positive exclusive release after the initial inspection.
READY_FLAGS = {b'A': 31, b'B': 15}
# CLOSED: identity, block hash, file hash, flags, gate writes, gate blocks, BOOTTIME ms at exclusive release.
# Flags 0..4: service reaped, ordinary unmount, exclusive reopen, gate closed, clean RO.
CLOSED_FLAGS = 31


def sha(data):
    return hashlib.sha256(data).digest()


def signed(stream, cert, prefix, label, size):
    exact = receive_tls.frame.exact
    require(exact(stream, 8) == label, 'unexpected M4 proof')
    body = exact(stream, size)
    n = exact(stream, 1)[0]
    require(8 <= n <= 72, 'M4 signature length')
    signature = exact(stream, n)
    cert.public_key().verify(signature, prefix + label + body, ec.ECDSA(hashes.SHA256()))
    return body, signature


def validate_ready(ready, phase, identity, block):
    part, actual, rows, writes, flags, stamp = READY.unpack(ready)
    require((part, actual, rows, writes, flags) ==
            (identity, block, 9080 if phase == b'A' else 9081, 0, READY_FLAGS[phase]), 'M4 protected admission')
    require(60_000 <= stamp < 495_000, 'insufficient guest time after admission')
    return stamp


def validate_closed(closed, phase, identity, block, value, start_ms):
    part, after, file_hash, flags, writes, blocks, stamp = CLOSED.unpack(closed)
    require(part == identity and file_hash == sha(value) and flags == CLOSED_FLAGS, 'M4 release evidence')
    require(start_ms <= stamp < 555_000, 'M4 release time')
    if phase == b'A':
        require(stamp < start_ms + 60_000, 'M4 exclusive release after window expiry')
        require(0 < writes <= blocks and after != bytes(32), 'M4 write counters or digest')
    else:
        require(writes == blocks == 0 and after == block, 'readback boot changed media')
    return after


def boot_id(raw):
    value = raw.decode('ascii')
    require(str(uuid.UUID(value)) == value, 'noncanonical boot ID')
    return raw


def file_value(nonce, boot, fs_uuid):
    return b'-'.join((nonce[:16].hex().encode(), boot, fs_uuid.hex().encode()))


def _retained_phase(folder, cert, task, identity, initial, fs_uuid, previous=None):
    phase, label, action = (b'B', b'M4READ01', 'return') if previous else (b'A', b'M4WRITE1', 'reboot')
    prefix = 'm4-'+phase.decode().lower()
    intent = read(folder/('m4-'+action+'-intent.json'))
    closure_path = verify(intent['closure'])
    require(closure_path == folder/(prefix+'-closed.json'), 'foreign M4 receipt')
    closure = read(closure_path)
    issued_path = verify(closure['permit'])
    require(issued_path == folder/(prefix+'-permit.json'), 'foreign permit')
    permit = read(issued_path)
    start_path = verify(permit['start'])
    require(start_path == folder/(prefix+'-start.json'), 'foreign start')
    start = read(start_path)
    peer = cert.fingerprint(hashes.SHA256())
    require(start['task'] == task.hex() and start['peer'] == peer.hex(), 'different M4 task or candidate')
    boot = boot_id(start['boot'].encode())
    nonce = bytes.fromhex(start['challenge'])
    require(len(nonce) == 32 and nonce != bytes(32), 'wrong retained challenge')
    route = start['route']
    require(route['boot_id'] == start['boot'] and route['nonce'] == nonce.hex() and route['peer'] == peer.hex(),
            'different retained route')
    receive_tls.verify_route_signature(cert, route)
    receive_tls.admit_route(route)
    if previous:
        old_boot, value, block = previous
        require(boot != old_boot, 'retained B reused boot A')
    else:
        value, block = file_value(nonce, boot, fs_uuid), initial
    ctx = b'S22-FYG8-M4-v1' + peer + task + nonce + boot + phase + identity + block + value
    ready = bytes.fromhex(permit['ready'])
    stamp = validate_ready(ready, phase, identity, block)
    cert.public_key().verify(bytes.fromhex(permit['signature']), ctx+b'M4READY1'+ready, ec.ECDSA(hashes.SHA256()))
    closed = bytes.fromhex(closure['closed'])
    after = validate_closed(closed, phase, identity, block, value, stamp)
    message = ctx + ready + label + b'M4CLOSE1' + closed
    cert.public_key().verify(bytes.fromhex(closure['signature']), message, ec.ECDSA(hashes.SHA256()))
    require(intent['ack_digest'] == sha(message).hex(), 'different M4 end intent')
    return boot, value, after


def prior_boot(folder, cert, task, identity, initial, fs_uuid):
    """Re-verify A's signed release and consumed reboot intent before B, even after a host restart."""
    return _retained_phase(folder, cert, task, identity, initial, fs_uuid)


def exchange(conn, cert, folder, task, identity, initial, fs_uuid, phase, admit_effect):
    """No connect, retries, module loading or direct device commands. Folder is the existing owner's private journal."""
    previous = prior_boot(folder, cert, task, identity, initial, fs_uuid) if phase == b'B' else None
    return _exchange(conn, cert, folder, task, identity, initial, fs_uuid, phase, admit_effect, previous)


def _exchange(conn, cert, folder, task, identity, initial, fs_uuid, phase, admit_effect, previous):
    require((phase == b'B') == (previous is not None), 'wrong M4 proof for this phase')
    require(phase in (b'A', b'B') and all(len(x) == 32 and x != bytes(32) for x in (task, identity, initial))
            and len(fs_uuid) == 16, 'invalid M4 binding')
    peer = cert.fingerprint(hashes.SHA256())
    require(isinstance(conn, ssl.SSLSocket) and conn.version() == 'TLSv1.3' and not conn.session_reused and
            sha(conn.getpeercert(binary_form=True)) == peer, 'wrong TLS session or device certificate')
    nonce = secrets.token_bytes(32)
    prefix = 'm4-'+phase.decode().lower()
    with conn.makefile('rb') as stream:
        conn.sendall(b'M4START1'+task+nonce)
        exact = receive_tls.frame.exact
        require(exact(stream, 104) == b'M4HELLO1'+peer+task+nonce, 'wrong M4 hello')
        boot = boot_id(exact(stream, 36))
        if previous:
            old_boot, value, block = previous
            require(boot != old_boot, 'boot B reused boot A')
        else:
            value, block = file_value(nonce, boot, fs_uuid), initial
        route = receive_tls.receive_route(stream, cert, nonce, boot)
        receive_tls.admit_route(route)
        selection = phase+identity+block+value
        ctx = b'S22-FYG8-M4-v1'+peer+task+nonce+boot+selection
        start = publish(folder/(prefix+'-start.json'), dict(boot=boot.decode(), task=task.hex(),
                        peer=peer.hex(), challenge=nonce.hex(), route=route))
        admit_effect('protected-media' if phase == b'A' else 'read-only-mount', boot)
        conn.sendall(b'M4MEDIA1'+selection)
        ready, signature = signed(stream, cert, ctx, b'M4READY1', READY.size)
        start_ms = validate_ready(ready, phase, identity, block)
        label = b'M4WRITE1' if phase == b'A' else b'M4READ01'
        permit = publish(folder/(prefix+'-permit.json'), dict(start=start, ready=ready.hex(), signature=signature.hex()))
        admit_effect('one-write' if phase == b'A' else 'readback', boot)
        grant = label + sha(ctx+ready)
        if phase == b'A':
            grant += struct.pack('>Q', start_ms + 60_000)
        conn.sendall(grant)
        closed, signature = signed(stream, cert, ctx+ready+label, b'M4CLOSE1', CLOSED.size)
        validate_closed(closed, phase, identity, block, value, start_ms)
        closure = publish(folder/(prefix+'-closed.json'), dict(permit=permit, closed=closed.hex(), signature=signature.hex()))
        digest = sha(ctx+ready+label+b'M4CLOSE1'+closed)
        action = 'reboot' if phase == b'A' else 'return'
        publish(folder/('m4-'+action+'-intent.json'), dict(closure=closure, ack_digest=digest.hex()))
        admit_effect(action, boot)
        conn.sendall((b'M4REBOOT' if phase == b'A' else b'M4RETURN')+digest)
        return closure


def retained_result(folder, cert, task, identity, initial, fs_uuid):
    """Re-derive both service receipts; original Android return/health is checked by the owner separately."""
    previous = prior_boot(folder, cert, task, identity, initial, fs_uuid)
    boot, value, block = _retained_phase(folder, cert, task, identity, initial, fs_uuid, previous)
    return dict(status='AUTHENTICATED_SERVICE_FILE_RETAINED', write_boot=previous[0].decode(), read_boot=boot.decode(),
                file_sha256=sha(value).hex(), post_block_sha256=block.hex(), read_boot_writes=0)
