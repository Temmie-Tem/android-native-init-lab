"""M2 phase, finish and final frames on the original authenticated stream.

New versioned frames only (G0QM2PH2 / G0QM2FN1 / G0QM2FL4, HMAC kinds 40/41/42). The base-v1
(G0QRDY01/G0QFIN01/G0QGAT01) and SMP (G0QCPU01) decoders are untouched and keep their meaning.
"""
import errno
import hashlib
import hmac
import ipaddress
import struct

if __package__:
    from ..s22plus_installed_network_h0 import base1_wire, lan
else:
    import base1_wire
    import lan

wire = base1_wire.wire
PHASE_BODY, FINISH_BODY, FINAL_BODY = 284, 148, 504
PHASE, FINISH, FINAL = PHASE_BODY + 32, FINISH_BODY + 32, FINAL_BODY + 32
KIND_PHASE, KIND_FINISH, KIND_FINAL = 40, 41, 42
BASELINE_READY, DOWN, REBOUND = 1, 2, 3
PHASE_NAMES = {BASELINE_READY: 'BASELINE_READY', DOWN: 'DOWN', REBOUND: 'REBOUND'}
STATUS = {0: 'OK', 1: 'ADMISSION_FAILED', 2: 'STATION_FAILED', 3: 'LISTENER_FAILED', 4: 'CARRIER_NOT_DROPPED',
          5: 'DECONFIG_INCOMPLETE', 6: 'REASSOCIATION_TIMEOUT', 7: 'LEASE_REJECTED', 8: 'WORKER_DIED',
          9: 'RUN_EXHAUSTED', 10: 'PHASE_LATE', 11: 'OBSERVER_MISMATCH', 12: 'STALE_ASSOCIATION'}
# Fully observed negatives that keep the topic open; everything else that is not a pass is NO_PROOF.
EXPECTED_NEGATIVES = {'STATION_FAILED', 'CARRIER_NOT_DROPPED', 'DECONFIG_INCOMPLETE', 'REASSOCIATION_TIMEOUT',
                      'LEASE_REJECTED', 'WORKER_DIED', 'RUN_EXHAUSTED', 'STALE_ASSOCIATION'}
# D6, guest CLOCK_BOOTTIME ms
DEADLINES = dict(admit=165_000, lan1=195_000, down=215_000, usb=245_000, reassoc=300_000, lease2=340_000,
                 lan2=370_000, stop=405_000, done=410_000, final=450_000, ret=465_000)
PHASE_DEADLINE = {BASELINE_READY: DEADLINES['admit'], DOWN: DEADLINES['down'], REBOUND: DEADLINES['lease2']}
SLOT_HOST_MS = 12_000
SLOTS = (('lan-1', 'lan'), ('usb-outage', 'usb'), ('lan-2', 'lan'))
CHK = dict(supervisor=0x01, namespace=0x02, address=0x04, carrier=0x08, lan_listener=0x10, route=0x20,
           usb_listener=0x40)
REQUIRED = 0x3F


def sha(data):
    return hashlib.sha256(data).digest()


def chain(digest, frame):
    wire.check(len(digest) == 32, 'return chain digest')
    return sha(digest + sha(frame))


def _tagged(frame, size, magic, kind, witness, key, identity, *, header=True):
    prefix = magic + witness[8:136] if header else magic
    wire.check(type(frame) is bytes and len(frame) == size and frame[:len(prefix)] == prefix and
               hmac.compare_digest(frame[-32:], wire.tag(key, identity, kind, frame[:-32])),
               'invalid M2 frame, witness or HMAC')


def required_checks(phase, usb_errno):
    return REQUIRED | (CHK['usb_listener'] if phase != REBOUND and not usb_errno else 0)


def phase_frame(frame, witness, key, identity, *, predecessor, expected, after_ms):
    """Decode one signed phase record bound to its predecessor chain head."""
    _tagged(frame, PHASE, b'G0QM2PH2', KIND_PHASE, witness, key, identity)
    when, phase, status, error, gen = struct.unpack_from('<QIIII', frame, 136)
    ip, gw, mask = (ipaddress.IPv4Address(frame[i:i + 4]) for i in (160, 164, 168))
    checks, sup = struct.unpack_from('<II', frame, 172)
    sup_start, ns = struct.unpack_from('<QQ', frame, 180)
    (tasks, module_errno, usb_errno, events, carrier, flags, down_samples, bfree, ffree, blocks, files,
     bsize) = struct.unpack_from('<12I', frame, 196)
    old_ip = ipaddress.IPv4Address(frame[244:248])
    wire.check(frame[248:280] == predecessor, 'M2 phase does not bind its predecessor')
    wire.check(phase == expected and status in STATUS and max(error, module_errno, usb_errno) <= 4095
               and after_ms <= when < DEADLINES['done'], 'M2 phase order, status or time')
    reassoc_ms, = struct.unpack_from('<I', frame, 280)
    if not status and phase == REBOUND:
        wire.check(0 < reassoc_ms < DEADLINES['reassoc'] and after_ms <= reassoc_ms <= when,
                   'M2 reconnect verification outside its signed window')
    else:
        wire.check(reassoc_ms == 0, 'M2 unexpected reconnect timestamp')
    name = STATUS[status]
    if status == 0:
        wire.check(when < PHASE_DEADLINE[phase] and checks & required_checks(phase, usb_errno) ==
                   required_checks(phase, usb_errno) and sup > 1 and sup_start and ns and 1 <= tasks < 65535
                   and error == 0 and events == (2 if phase == REBOUND else 1), 'M2 phase lacks its observer checks or deadline')
        if phase == DOWN:
            wire.check(gen == 1 and not any(frame[160:172]) and int(old_ip) and not flags & 0x1
                       and carrier in (0, 0x80000000 | errno.EINVAL),
                       'M2 DOWN must carry the retired address and a down link')
        else:
            wire.check(gen == (1 if phase == BASELINE_READY else 2) and int(old_ip) == 0, 'M2 lease generation')
            lan.lease_network(ip, gw, mask)
            wire.check(int(gw) and flags & 1 and carrier == 1, 'M2 station link and gateway')
    else:
        wire.check(gen == 0 and not any(frame[160:172]) and error, 'M2 terminal phase carries a lease or no errno')
    return dict(phase=PHASE_NAMES[phase], reassoc_ms=reassoc_ms, status=name, errno=error, guest_ms=when, generation=gen,
                station=str(ip), gateway=str(gw), mask=str(mask), old_station=str(old_ip), checks=checks,
                supervisor_pid=sup, supervisor_start=sup_start, worker_ns=ns, worker_tasks=tasks,
                module_errno=module_errno, usb_errno=usb_errno, association_events=events,
                carrier=('errno', carrier & 0x7fffffff) if carrier & 0x80000000 else ('value', carrier),
                if_flags=flags, down_samples=down_samples,
                run=dict(bfree=bfree, ffree=ffree, blocks=blocks, files=files, bsize=bsize),
                sha256=sha(frame).hex(), chain=chain(predecessor, frame))


def challenge(name, frame):
    """Per-slot challenge: link name and ordinal bound to the signed phase that opened the slot."""
    return sha(b'S22PLUS-M2-SSH-' + name.encode('ascii') + sha(frame)).hex()


def finish_frame(last_phase, receipts, key, identity):
    body = b'G0QM2FN1' + sha(last_phase)
    wire.check(len(last_phase) == PHASE and len(receipts) == 3, 'M2 finish shape')
    for status, digest in receipts:
        if type(status) is not int or status not in (0, 1, 2) or len(digest) != 32 or not any(digest):
            raise ValueError('invalid M2 slot receipt')
        body += struct.pack('<I', status) + digest
    return body + wire.tag(key, identity, KIND_FINISH, body)


def _status(raw):
    if raw == 0xffffffff:
        return ('not_started', None)
    if raw == 0xfffffffe:
        return ('unknown', None)
    try:
        return base1_wire.wait_status(raw)
    except ValueError:
        return None


def final_record(final, finish, last_phase, witness, key, identity, phases):
    """Decode the final record and classify the run from it and the decoded phases."""
    _tagged(final, FINAL, b'G0QM2FL4', KIND_FINAL, witness, key, identity)
    wire.check(len(finish) == FINISH and finish[:40] == b'G0QM2FN1' + sha(last_phase) and
               hmac.compare_digest(finish[-32:], wire.tag(key, identity, KIND_FINISH, finish[:-32])) and
               final[144:176] == sha(finish), 'M2 final does not bind the finish')
    when, = struct.unpack_from('<Q', final, 136)
    dispositions = [struct.unpack_from('<I', finish, 40 + 36 * i)[0] for i in range(3)]
    slots = []
    for i, (name, link) in enumerate(SLOTS):
        opened, eligible, wrong, raw, survivors, open_ms, close_ms = struct.unpack_from('<7I', final, 176 + 28 * i)
        offered = len(phases) > i and phases[i]['status'] == 'OK'
        wire.check(dispositions[i] in (0, 1, 2) and (dispositions[i] == 0) == (not offered), 'M2 slot disposition')
        decoded = _status(raw)
        wire.check(decoded is not None and opened in (0, 1) and eligible in (0, 1)
                   and (opened or not (eligible or wrong or raw or survivors)), 'M2 malformed slot record')
        if opened:
            wire.check(open_ms <= close_ms and close_ms - open_ms <= 15_000, 'M2 slot exceeded its budget')
        slots.append(dict(slot=name, link=link, disposition=dispositions[i], opened=bool(opened), eligible=eligible,
                          wrong_peers=wrong, session_wait_status=raw, session=list(decoded), survivors=survivors,
                          open_ms=open_ms, close_ms=close_ms,
                          clean=bool(opened and eligible and decoded in (('exited', 0), ('exited', 255)) and survivors == 0)))
    names = ('station', 'supplicant', 'dhcp_gen1', 'dhcp_gen2', 'usb_listener', 'lan_listener', 'owner')
    waits = dict(zip(names, struct.unpack_from('<7I', final, 260)))
    decoded_waits = {k: _status(v) for k, v in waits.items()}
    wire.check(all(v is not None for v in decoded_waits.values()), 'M2 malformed lifecycle wait status')
    survivors, flags, stopped_status, orphans = struct.unpack_from('<4I', final, 288)
    capacity = dict(zip(('ready_bfree', 'ready_ffree', 'peak_bfree', 'peak_ffree', 'stop_bfree', 'stop_ffree',
                         'blocks', 'files', 'bsize'), struct.unpack_from('<9I', final, 304)))
    probe = dict(zip(('ran', 'remount_sys', 'mount_sysfs', 'reboot', 'init_module', 'mknod', 'kill_observer',
                      'kill_recovery'), struct.unpack_from('<8I', final, 340)))
    phase_count, terminal, gate_errno, writes = struct.unpack_from('<4I', final, 372)
    words = struct.unpack_from('<25I', final, 388)
    terminal_errno, stopped_ms, association_total, monitor_errno = struct.unpack_from('<IIII', final, 488)
    wire.check(monitor_errno <= 4095, 'M2 monitor errno')
    wire.check(phase_count == len(phases) and terminal in STATUS and gate_errno <= 4095
               and when < DEADLINES['final'] and when >= phases[-1]['guest_ms'], 'M2 final count, time or status')
    if gate_errno:
        wire.check(not writes and not any(words), 'M2 sample words present with an error')
        gate = None
    else:
        gate = wire.gate_snapshot(words)
        wire.check(writes <= gate['scsi_allowed'], 'admitted writes exceed all SCSI admissions')
        gate.update(scsi_write_ok=writes, words=list(words))
    lifecycle = dict(monitor_errno=monitor_errno, stopped_ms=stopped_ms, association_total=association_total, waits=waits, decoded={k: list(v) for k, v in decoded_waits.items()},
                     ns_tasks_after=survivors & 0xffff, owner_survivors=survivors >> 16,
                     supervisor_exited=bool(flags & 1), stopped_seen=bool(flags & 2), done_seen=bool(flags & 4),
                     stopped_status=STATUS.get(stopped_status, stopped_status), orphans=orphans)
    cleanup = (lifecycle['supervisor_exited'] and lifecycle['stopped_seen'] and lifecycle['done_seen'] and
               phases[-1]['guest_ms'] <= stopped_ms < DEADLINES['stop'] and stopped_ms <= when and
               lifecycle['ns_tasks_after'] == 0 and lifecycle['owner_survivors'] == 0 and
               decoded_waits['owner'] == ('exited', 0) and all(s['survivors'] == 0 for s in slots)
               and all(v[0] != 'unknown' for v in decoded_waits.values()) and stopped_status == terminal)
    write_free = gate is not None and writes == 0
    terminal_name = STATUS[terminal]
    all_ok = len(phases) == 3 and all(p['status'] == 'OK' for p in phases) and terminal == 0 and association_total == 2
    all_ok = all_ok and all(v[0] in ('exited', 'signaled') for v in decoded_waits.values())
    if not monitor_errno and all_ok and cleanup and write_free and dispositions == [2, 2, 2] and all(s['clean'] for s in slots):
        verdict = 'PASS_INSTALLED_SERVICE_RECONNECT_V1'
    elif (not monitor_errno and association_total <= 2 and terminal_name in EXPECTED_NEGATIVES and cleanup and write_free and phases[-1]['status'] == terminal_name
          and all(dispositions[i] == 2 and slots[i]['clean'] for i in range(len(phases) - 1))
          and terminal_errno == phases[-1]['errno'] and stopped_status == terminal
          and (terminal_name != 'RUN_EXHAUSTED' or terminal_errno == errno.ENOSPC)
          and (terminal_name != 'REASSOCIATION_TIMEOUT' or
               (len(phases) == 3 and phases[1]['status'] == 'OK' and terminal_errno == errno.ETIMEDOUT
                and phases[-1]['guest_ms'] >= DEADLINES['reassoc']))):
        verdict = 'EXPECTED_NEGATIVE_' + terminal_name
    else:
        verdict = 'NO_PROOF'
    if gate is not None and writes:
        verdict = 'SAFETY_FAILURE_ADMITTED_WRITES'
    return dict(final_ms=when, slots=slots, lifecycle=lifecycle, capacity=capacity, probe=probe,
                phases_published=phase_count, terminal=terminal_name, terminal_errno=terminal_errno,
                gate_errno=gate_errno, gate=gate, write_free=write_free, cleanup=cleanup, verdict=verdict,
                finish_sha256=sha(finish).hex(), final_sha256=sha(final).hex())


def slot_deadline(late_ns, witness_dispatch_ns, late_guest_ms, opened_guest_ms):
    """Host cap for one slot: guest open + 12 s mapped conservatively onto the host clock.

    The host sent the late query before the guest read it, so dispatch + (G - t1) never falls after
    the host instant at which the guest clock reads G. The guest TERM at open + 13 s therefore always
    follows the host cap."""
    wire.check(type(late_guest_ms) is int and 60_000 <= late_guest_ms < opened_guest_ms, 'invalid signed times')
    return min(late_ns, witness_dispatch_ns + (opened_guest_ms + SLOT_HOST_MS - late_guest_ms) * 1_000_000)


__all__ = ['phase_frame', 'finish_frame', 'final_record', 'chain', 'challenge', 'slot_deadline', 'errno']
