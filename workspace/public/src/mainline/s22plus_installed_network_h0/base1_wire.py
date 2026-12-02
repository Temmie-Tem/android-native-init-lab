"""Readiness, one host finish, and final gate evidence on the original stream."""
import errno
import hashlib
import hmac
import ipaddress
import struct
import uuid

if __package__:
    from . import lan
else:
    import lan

wire = lan.pid1.wire
READY = 200
FINISH = 144
FINAL = 324
SSH_END_MS = 505_000


def sha(data):
    return hashlib.sha256(data).digest()


def checked(frame, size, magic, kind, witness, key, identity):
    wire.check(len(frame) == size and frame[:136] == magic + witness[8:136]
               and hmac.compare_digest(frame[-32:], wire.tag(key, identity, kind, frame[:-32])),
               'invalid base-v1 frame or witness')


def readiness(module, post, record, witness, key, identity, binding):
    facts = lan.pid1.derive(module, post, witness, key, identity, binding)
    checked(record, READY, b'G0QRDY01', 33, witness, key, identity)
    when, wifi, usb, wlan = struct.unpack_from('<QIII', record, 136)
    endpoints = record[156:168]
    wire.check(facts['post_uptime_ms'] <= when < 540_000 and max(wifi, usb, wlan) <= 4095
               and (not wifi or wlan == wifi)
               and (facts['installed_pid1'] or (wifi, usb, wlan) == (errno.ENODEV,) * 3),
               'inconsistent base-v1 readiness')
    if wifi:
        wire.check(not any(endpoints), 'lease without Wi-Fi readiness')
    addr, gw, mask = (ipaddress.IPv4Address(endpoints[i:i+4]) for i in (0, 4, 8))
    if not wifi:
        lan.lease_network(addr, gw, mask)
    dev, inode, exe = struct.unpack_from('<QQQ', post, 152)
    return dict(facts, ready_ms=when, wifi_ok=not wifi, wifi_errno=wifi, usb_errno=usb, lan_errno=wlan,
                station=str(addr), gateway=str(gw), mask=str(mask),
                boot=str(uuid.UUID(bytes=binding.boot_id)), device=dev, inode=inode, exe=exe)


def attempts(facts, ready, *, usb_peer):
    """Order matters for finish and final records. Both use the same installed view."""
    names = ('usb', 'lan')
    return tuple(dict(facts, listening=facts[name+'_errno'] == 0,
                      station=usb_peer if name == 'usb' else facts['station'],
                      challenge=sha(b'S22PLUS-BASE-V1-SSH-' + name.encode('ascii') + ready).hex())
                 for name in names)


def finish_frame(ready, receipts, key, identity):
    body = b'G0QFIN01' + sha(ready)
    if len(ready) != READY or len(receipts) != 2:
        raise ValueError('base-v1 finish shape')
    for status, digest in receipts:
        if type(status) is not int or status not in (0, 1, 2) or len(digest) != 32 or not any(digest):
            raise ValueError('invalid base-v1 attempt receipt')
        body += struct.pack('<I', status) + digest
    return body + wire.tag(key, identity, 34, body)


def wait_status(raw):
    """Decode one raw Linux wait status from waitpid(): ('exited', code) or ('signaled', signal).

    Strict and identical to base1_result.h: exited iff only bits 8..15 may be set; signaled iff
    raw <= 0xff with signal 1..64 in bits 0..6 (bit 7, the core flag, only with a signal).
    """
    if type(raw) is int and 0 <= raw and not raw & ~0xff00:
        return 'exited', raw >> 8
    if type(raw) is int and 0 < raw <= 0xff and 1 <= raw & 0x7f <= 64:
        return 'signaled', raw & 0x7f
    raise ValueError('invalid raw wait status')


def clean_close(raw):
    """A verified slot's inetd sshd ends a client-closed session with exit 0 or cleanup_exit(255)."""
    return wait_status(raw) in (('exited', 0), ('exited', 255))


def final_result(facts, ready, finish, final, witness, key, identity):
    """Final record. Bytes 176/180 carry each listener child's raw wait status (0 when no child ran).

    Disposition 0 (not listening): 0, or any well-formed status of a listener that failed after fork.
    Disposition 1: any well-formed status. Disposition 2: exited 0 or 255 only.
    """
    checked(final, FINAL, b'G0QGAT01', 35, witness, key, identity)
    wire.check(len(finish) == FINISH and finish[:40] == b'G0QFIN01' + sha(ready)
               and hmac.compare_digest(finish[-32:], wire.tag(key, identity, 34, finish[:-32]))
               and final[144:176] == sha(finish), 'final gate does not bind the finish')
    when, = struct.unpack_from('<Q', final, 136)
    usb, wlan, error, writes = struct.unpack_from('<4I', final, 176)
    words = struct.unpack_from('<25I', final, 192)
    dispositions = struct.unpack_from('<I', finish, 40)[0], struct.unpack_from('<I', finish, 76)[0]
    for i, (status, raw, unavailable) in enumerate(zip(
            dispositions, (usb, wlan), (facts['usb_errno'], facts['lan_errno']))):
        try:
            decoded = wait_status(raw)
        except ValueError:
            decoded = None
        wire.check(status in (0, 1, 2) and (status == 0) == bool(unavailable) and decoded is not None
                   and (status != 2 or clean_close(raw))
                   and any(finish[44+36*i:76+36*i]), 'inconsistent base-v1 terminal SSH disposition')
    wire.check(facts['ready_ms'] <= when < 540_000 and error <= 4095, 'late or invalid final gate sample')
    if error:
        wire.check(not writes and not any(words), 'sample words present with an error')
        snapshot = None
    else:
        snapshot = wire.gate_snapshot(words)
        wire.check(writes <= snapshot['scsi_allowed'], 'admitted writes exceed all SCSI admissions')
        if facts['installed_pid1']:
            wire.check(snapshot['scsi_allowed'] > 0 and snapshot['devman_allowed'] > 0
                       and snapshot['caps_before'] > 0 and snapshot['auto_hibernate_disabled'],
                       'final gate lacks the already probed host')
        snapshot.update(scsi_write_ok=writes, words=list(words))
    write_free = snapshot is not None and writes == 0 and facts['installed_pid1']
    return dict(facts, final_ms=when, usb_ssh=dispositions[0] == 2, lan_ssh=dispositions[1] == 2,
                usb_child_wait_status=usb, lan_child_wait_status=wlan, gate_errno=error, gate=snapshot,
                write_free=write_free, recovery_return=writes == 0,
                verdict='INSTALLED_BASE_V1_OBSERVED' if write_free and facts['wifi_ok'] and dispositions == (2, 2)
                        else 'NO_PROOF',
                control_nonce=sha(facts['control_nonce'] + sha(ready) + sha(finish) + sha(final)))


def attempt_deadline(late_ns, witness_dispatch_ns, late_guest_ms):
    wire.check(type(late_guest_ms) is int and 60_000 <= late_guest_ms < 540_000,
               'invalid signed late BOOTTIME')
    return min(late_ns, witness_dispatch_ns + (SSH_END_MS - late_guest_ms) * 1_000_000)
