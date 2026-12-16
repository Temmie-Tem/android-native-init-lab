"""Original host owner of one S22+ watchdog-family run (W12, W3 or a SESSION candidate). H0 code, no standalone entry.

The enclosing M4 runner owns the task, grant, candidate transfer, Download observation, original-A
transfer and health. This owner only answers the candidate's own requests inside that grant:

1. Wi-Fi switch permission (UDP 48479 on the bound LAN): the first authenticated request of the
   image's binding is consumed on disk (switch-consumed.json, exclusive) BEFORE 'R' is sent. Every
   later boot, an expired window, a stop or a host restart gets 'D' (recorded); silence is also closed.
   'R' admits the boot's one MAX77705 USB route write and its USB/NCM gadget.
2. USB/TLS experiment permit (NCM, TCP 47649): the authenticated boot must be the switch-permitted
   boot; the permit is consumed on disk (consumed.json, exclusive) BEFORE W12ALLOW is sent. Only that
   boot may open the watchdog.
3. Progress: one host acknowledgement per guest ping step (W12: 14 steps; W3: 3 steps). A stop or the
   end of the window turns the next acknowledgement into STOP; the guest then magic-closes.
4. SNAPSHOT has step 00, eleven records and W12SNAP1. It only checks UID and disabled state.
   CONDUIT has just step 00, three observations and W12PATH1. It never arms the watchdog.
   W12 ends with W12DONE1 (guest verified magic close, disabled STATUS, 33 s unpetted, disabled again).
   W3 requires a durable marker before W3STACK1, a fresh post-ACK status, child readiness on CPU 7,
   a pending-child report and denial of a distinct subsequent boot. This does not identify the reset cause.
5. SESSION (autonomous session candidates): the guest keeps the watchdog armed across its experiment and
   pings W12STEP1 as long as it runs; each step is acknowledged dynamically until the guest's own boot
   time SERVICE_END. W12DONE1 is the post-experiment disarm (done.json). If the connection ends or times
   out first (a hang, a bite, a lost link), session-lost.json is published and the Wi-Fi listener stays
   up through REENTRY_WINDOW so the re-entry boot's refusal is recorded. W12 and W3 are unchanged.

Every record is published exclusively in the operation's private folder and re-derived by proof().
Packets that reach the Wi-Fi listener but are not processed (unauthenticated, foreign, duplicate) get
no reply, as before, and a bounded diagnostic switch-rejected-NN.json (first REJECT_LIMIT only); the
listener leaves listener-summary.json when it stops. Neither record carries any authority.
"""
import hashlib
import ipaddress
import re
import struct
import socket
import threading
import time
import uuid

from s22plus_native_records_v3 import clock, host_boot, pin, publish, read, require, verify

WIFI_PORT = 48479
PORT = 47649
PURPOSE = hashlib.sha256(b'W12/USB-route/1').digest()
STEPS = {'SNAPSHOT': 1, 'CONDUIT': 1, 'W12': 14, 'W3': 3, 'SESSION': None}     # SESSION: dynamic, see SERVICE_END
STATUS = {'SNAPSHOT': 'AUTHENTICATED_W12_DISABLED_SNAPSHOT',
          'CONDUIT': 'AUTHENTICATED_W12_CONDUIT_ONLY',
          'W12': 'AUTHENTICATED_W12_ARM_PING_DISARM', 'W3': 'AUTHENTICATED_W3_PENDING_REENTRY_REFUSED',
          'SESSION': 'AUTHENTICATED_SESSION_CANDIDATE'}
SESSION_MAX_STEPS = 256
SECOND = 1_000_000_000
# Guest asks for the switch permission before its own boot time 110 s; the host window covers the
# candidate transfer and boot as well. A later request is refused.
PERMIT_WINDOW = 330 * SECOND
USB_WINDOW = 120 * SECOND
REENTRY_WINDOW = 240 * SECOND
# SESSION: the last acknowledged step is before guest boot time 780 s (the ten-minute guest budget
# under the 825 s guardian); the guest's boot time comes from its consumed switch request.
SERVICE_END = 780 * SECOND
FOLDER = 'watchdog'
# Diagnostics for packets the listener does not process: one fixed reason per check, first 64 only.
REJECT_LIMIT = 64
REJECT_REASONS = ('frame', 'mac', 'verb', 'task', 'station', 'port', 'duplicate', 'stage', 'purpose')
REJECT_FIELDS = {'reason', 'station', 'port', 'size', 'at'}
SUMMARY_FIELDS = {'packets', 'answered', 'rejected', 'errors', 'stopped', 'at'}
NETWORK = 'network-W'


def _lock(folder):
    import contextlib
    import fcntl

    @contextlib.contextmanager
    def held():
        with (folder/'permit.lock').open('ab') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield
    return held()


PANEL_MODULE = 'g0q_dsi0_panel_off.ko'
PANEL_R4 = 'b1bcb1e661f50f6fa0842539442992a26eda282de558a800e9abb3cf669181a6'


# SESSION profiles by exact ELF identity. The historical wire slot and
# file name stay unchanged. Only the offline decoder interprets PP1.
PANEL_POWER = {'hold': '9b5cb356c1ac390a4ce7840a1c997527acbe1ec3dc85939b39332e97233f27b5',
               'icc': 'ad232bb6df5a8a6c4b407aa5dc3c149366b48824de930ba3640d00b71db19c52',
               'mmcx': '8107bdb72415c070c46adf86334341956e3cf9143afd095adf7f0dbfc17a267a'}


def _panel_slot(value):
    digest = value.get('runtime_sources', {}).get(PANEL_MODULE, {}).get('sha256')
    if digest in PANEL_POWER.values():
        require(value.get('variant') == 'SESSION' and value.get('performance') == 'current'
                and value.get('idle_mode') == 'deep' and 'pc-power/pc_service_power.ko' in value['runtime_sources'],
                'invalid display consumer carrier')
        return True
    return _panel_r4(value)


def _panel_r4(value):
    # The original retained r4 module.
    return (value.get('variant') == 'SESSION' and
            value.get('runtime_sources', {}).get(PANEL_MODULE, {}).get('sha256') == PANEL_R4)


def _idle_mode(value):
    if 'idle_mode' not in value:
        return None
    require(_panel_slot(value) and value['idle_mode'] in ('wfi','deep') and
            'pc-power/pc_service_power.ko' in value['runtime_sources'], 'invalid idle experiment carrier')
    return value['idle_mode']


def variant_of(value):
    require(value.get('schema') == 's22plus-mainline-watchdog-delivery-v1' and value['variant'] in STEPS and
            value['steps'] == STEPS[value['variant']] and value['port'] == PORT and value['control_port'] == WIFI_PORT,
            'watchdog delivery differs')
    if value['variant'] == 'W3':
        require(value.get('diagnostics') == 'W3DIAG1', 'missing W3 diagnostic binding')
    if 'service_observer' in value or 'observed_keys' in value or 'station_start' in value:
        from s22plus_mainline_m4_v1 import v2_wire_release
        from s22plus_v2_attended_registry import OBS_SCOPE,BRIDGE_SCOPE
        enrolled=v2_wire_release(value)
        require(enrolled is not None and value.get('service_observer')=='SVO1' and
                ((enrolled.scope==OBS_SCOPE and 'station_start' not in value) or
                 (enrolled.scope==BRIDGE_SCOPE and value.get('station_start')=='USB1')),
                'observer outside its attended scope')
    _panel_slot(value)
    _idle_mode(value)
    _performance(value)
    _lan_profile(value)
    return value['variant']


def keys(value):
    key = verify(value['wifi_key']).read_bytes()
    task = verify(value['binding']).read_bytes()
    require(len(key) == len(task) == 32 and key != bytes(32) and task != bytes(32), 'watchdog image keys differ')
    return key, task


def open_owner(folder, *, request, value, cert, grant, bound):
    """Exclusive owner record for this operation. A restarted collector cannot reopen it."""
    from cryptography.hazmat.primitives import hashes
    plan = value['lan_plan']
    _, task = keys(value)
    end = bound['end_ns']
    meta = dict(variant=variant_of(value), task=task.hex(), image=value['runtime_sources']['initramfs']['sha256'],
                kernel=value['runtime_sources']['kernel']['sha256'], runner_task=request['task'], grant=request['grant'],
                operation=bound['operation'], host_boot=grant['host_boot'], from_ns=bound['from_ns'],
                last_permit_ns=min(end, bound['from_ns'] + PERMIT_WINDOW), end_ns=end,
                server_sha256=cert.fingerprint(hashes.SHA256()).hex(),
                wifi=dict(local=str(ipaddress.IPv4Interface(plan['host']).ip), network=str(ipaddress.IPv4Interface(plan['host']).network),
                          interface=plan['interface'], ifindex=plan['ifindex'], port=WIFI_PORT))
    if value.get('diagnostics') == 'W12DIAG1':
        require(meta['variant'] == 'W12', 'W12 records on foreign variant')
        meta['diagnostics'] = 'W12DIAG1'
    if meta['variant'] == 'W3':
        meta['diagnostics'] = 'W3DIAG1'
    if _panel_slot(value):
        meta['panel_r4'] = True
    if _idle_mode(value):
        meta['idle_mode'] = value['idle_mode']
    if _performance(value):
        meta['performance'] = value['performance']
    if _lan_profile(value):meta['lan_seconds']=value['lan_seconds']
    if value.get('lan_diagnostics') == 'stages-1':
        from s22plus_mainline_m4_v1 import registered_v2, v2_wire_release
        require(registered_v2(v2_wire_release(value)) and meta.get('lan_seconds') == 180,
                'LAN diagnostics require registered attended V2')
        meta['lan_diagnostics'] = 'stages-1'
        if value.get('service_observer')=='SVO1':
            meta['service_observer']='SVO1'
            if value.get('station_start')=='USB1':
                meta['station_start']='USB1'
    observer = _usb_observer(value)
    if observer:
        meta['usb_observer'] = observer
    publish(folder/'owner.json', meta)
    return meta


def stop(folder, reason):
    with _lock(folder):
        if not (folder/'stop.json').exists():
            publish(folder/'stop.json', dict(reason=reason, at=clock()))


def _station_ok(meta, station):
    net = ipaddress.IPv4Network(meta['wifi']['network'])
    ip = ipaddress.IPv4Address(station)
    return ip in net and ip not in (ipaddress.IPv4Address(meta['wifi']['local']), net.network_address, net.broadcast_address)


def _purpose(meta):
    if meta.get('station_start')=='USB1':
        from s22plus_v2_service_start import PURPOSE as ready
        return ready
    return PURPOSE


def _screen(folder, meta, key, packet, station, port):
    """(reason, None) for a packet that is not processed, or (None, (boot, nonce, ms)) for an
    authenticated PROGRESS stage-1 W12 switch request of this image from a station inside the LAN."""
    from mainline.s22plus_root_handoff_h0 import apt_wire as wire
    try:
        verb, boot, nonce, task, body = wire.request(key, packet)
    except ValueError as error:
        return ('mac' if str(error) == 'bad authentication' else 'frame'), None
    if verb != wire.PROGRESS:
        return 'verb', None
    if task.hex() != meta['task']:
        return 'task', None
    if not _station_ok(meta, station):
        return 'station', None
    if not 0 < port < 65536:
        return 'port', None
    if (folder/('switch-'+nonce.hex()+'-received.json')).exists():
        return 'duplicate', None
    if len(body) != wire.PROGRESS_BODY.size:  # e.g. an authenticated one-way stage frame: not a switch request
        return 'frame', None
    stage, ms, purpose = wire.PROGRESS_BODY.unpack(body)
    if stage != 1:
        return 'stage', None
    if purpose != _purpose(meta):
        return 'purpose', None
    return None, (boot, nonce, ms)


def _reject(folder, reason, packet, station, port):
    """Bounded diagnostic for a packet that gets no reply. No decision, no authority."""
    from mainline.s22plus_root_handoff_h0 import apt_wire as wire
    record = dict(reason=reason, station=station, port=port, size=len(packet), at=clock())
    if (folder/f'switch-rejected-{REJECT_LIMIT-1:02d}.json').exists():
        return  # bounded: once full, a flood costs no lock or directory scan
    if len(packet) <= wire.LIMIT:
        record['packet'] = packet.hex()
    with _lock(folder):
        seq = sum(1 for _ in folder.glob('switch-rejected-*.json'))
        if seq < REJECT_LIMIT:
            publish(folder/f'switch-rejected-{seq:02d}.json', record)


def switch_request(folder, meta, key, packet, station, port, sock):
    """One Wi-Fi switch request. Returns 'grant', 'deny' or None (not processed: no reply, and a
    bounded switch-rejected-NN.json diagnostic)."""
    from mainline.s22plus_root_handoff_h0 import apt_wire as wire
    reason, request = _screen(folder, meta, key, packet, station, port)
    if reason:
        _reject(folder, reason, packet, station, port)
        return None
    boot, nonce, ms = request
    received = publish(folder/('switch-'+nonce.hex()+'-received.json'),
                       dict(packet=packet.hex(), station=station, port=port, at=clock()))
    if 'station_start' in meta:
        from s22plus_v2_service_start import valid_ready
    boot_id = str(uuid.UUID(bytes=boot))

    def valid():
        return (not (folder/'stop.json').exists() and host_boot() == meta['host_boot'] and
                clock() < meta['last_permit_ns'] and _switch_time(meta, ms) and
                ('station_start' not in meta or valid_ready(folder,meta,boot_id,ms)))
    with _lock(folder):
        grant = False
        if valid():
            extra = dict(guest_ms=ms) if meta['variant'] == 'SESSION' else {}
            try:
                if 'station_start' in meta:extra['station_start']=meta['station_start']
                publish(folder/'switch-consumed.json', dict(received=received, boot=boot_id, nonce=nonce.hex(),
                                                            task=meta['task'], image=meta['image'], at=clock(), **extra))
                grant = True
            except FileExistsError:
                pass
        grant = grant and valid()
        if not grant:
            publish(folder/('switch-'+nonce.hex()+'-denied.json'), dict(received=received, boot=boot_id, at=clock()))
        sock.sendto(wire.reply(key, packet, b'R' if grant else b'D'), (station, port))
    return 'grant' if grant else 'deny'


def _exact(stream, n):
    data = bytearray()
    while len(data) < n:
        part = stream.recv(n - len(data))
        if not part:
            raise EOFError('watchdog session closed')
        data.extend(part)
    return bytes(data)


# W12 lifecycle on the existing same-boot TLS connection. Require the complete two-pass gate.
_W12_RECORD = struct.Struct('<4BIQQ168s')
_W12_SEQUENCE = ([(k, 0) for k in range(1, 11)] +
                 [(k, i) for i in range(14) for k in (11, 12)] +
                 [(k, 0) for k in range(13, 17)])


def _w12_check(rows, ctx, before):
    """Validate the prefix before CONT, and the complete transcript before DONE and on replay."""
    limit = 0 if before == 0 else 10 + before * 2 if before < 14 else len(_W12_SEQUENCE)
    require(len(rows) == limit, 'incomplete W12 observations')
    last = previous = ping = 0
    for row, (stage, step) in zip(rows, _W12_SEQUENCE):
        packet = bytes.fromhex(row['raw'])
        require(packet[:40] == b'W12DIAG1'+ctx and len(packet) == 40+_W12_RECORD.size,
                'foreign W12 observation')
        tag, kind, index, ok, error, start, end, body = _W12_RECORD.unpack(packet[40:])
        expected = 1 if stage <= 10 else step+1 if stage <= 12 else 14
        require(row['before'] == expected and (tag, kind, index, ok, error) == (254, stage, step, 1, 0)
                and last <= start <= end < 780000, 'failed or unordered W12 observation')
        raw = body.rstrip(b'\0')
        require(len(raw) < len(body), 'unterminated W12 datum')
        if stage == 3:
            require(re.fullmatch(rb'WREG2 REGISTERED uids=ff states=ff uid=19bd54bd,b37571b,946f609b,54539de6 pre=0,0,\d{1,20},\d{1,20}', raw) and
                    all(int(v) < 2**64 for v in raw.split(b"pre=")[1].split(b",")),
                    'W12 registration failed')
        elif stage in (4, 7, 12, 15, 16):
            require(re.fullmatch(rb'0 \d+ \d+ \d+', raw), 'invalid W12 status')
            _, flags, age, extra = map(int, raw.split())
            require(max(flags, age, extra) < 2**64, 'oversize W12 value')
            if stage == 12:
                require(flags in (1, 0x80000001) and age < 1000 and end-ping < 1000 and end-previous < 15000,
                        'stale or unexpected active W12 state')
                previous = ping
            else:
                require(flags == 0 and (stage != 16 or start-last >= 33000), 'W12 not stably disabled')
        else:
            require(raw == (b'32' if stage == 10 else b''), 'unexpected W12 datum')
            if stage == 8:
                previous = start
            if stage == 11:
                require(not step or start-last >= 5000, 'W12 ping too early')
                ping = start
        last = end


def _w12_next(tls, folder, ctx, rows, before):
    while True:
        head = _exact(tls, 8)
        if head != b'W12DIAG1':
            _w12_check(rows, ctx, before)
            return head
        require(len(rows) < len(_W12_SEQUENCE), 'excess W12 observations')
        packet = head + _exact(tls, 32+_W12_RECORD.size)
        require(packet[8:40] == ctx, 'wrong W12 context')
        row = dict(raw=packet.hex(), at=clock(), before=before)
        publish(folder/f'diag-{len(rows):02d}.json', row)
        rows.append(row)


def _w12_rederive(folder, permit, steps, done):
    paths = sorted(folder.glob('diag-*.json'))
    require([p.name for p in paths] == [f'diag-{i:02d}.json' for i in range(len(_W12_SEQUENCE))],
            'W12 observation set differs')
    rows = [read(p) for p in paths]
    _w12_check(rows, bytes.fromhex(permit['context']), 14)
    times = [s['at'] for s in steps] + [done['at']]
    last = times[0]
    for row in rows:
        i = row['before']
        require(max(last, times[i-1]) <= row['at'] <= times[i], 'W12 observation outside progress interval')
        last = row['at']
    return [pin(p) for p in paths]


def _w3_check(rows, ctx):
    """Three W12 timing-checked pings, fresh status after the ACK, child and parent witnesses."""
    require(len(rows) == 19, 'incomplete W3 observations')
    _w12_check(rows[:16], ctx, 3)
    ping = _W12_RECORD.unpack(bytes.fromhex(rows[14]['raw'])[40:])[5]
    last = _W12_RECORD.unpack(bytes.fromhex(rows[15]['raw'])[40:])[6]
    for row, expected in zip(rows[16:], ((12, 2), (17, 7), (18, 7))):
        packet = bytes.fromhex(row['raw'])
        require(row['before'] == 4 and packet[:40] == b'W12DIAG1'+ctx and len(packet) == 40+_W12_RECORD.size,
                'foreign W3 entry observation')
        tag, kind, step, ok, error, start, end, body = _W12_RECORD.unpack(packet[40:])
        require((tag, kind, step, ok, error) == (254, *expected, 1, 0) and last <= start <= end < 780000,
                'failed or unordered W3 entry observation')
        if kind == 12:
            raw = body.rstrip(b'\0')
            require(len(raw) < len(body) and re.fullmatch(rb'0 (1|2147483649) \d{1,3} \d{1,20}', raw)
                    and int(raw.split()[3]) < 2**64 and end-ping < 1000, 'stale or unsafe W3 handoff')
        else:
            require(not any(body) and start == end, 'unexpected W3 entry data')
            if kind == 17:
                require(end-ping < 1000, 'late W3 child')
            else:
                require(start-ping >= 2000 and start-last >= 1000, 'premature W3 pending report')
        last = end


def _w3_rederive(folder, permit, steps, marker, meta):
    paths = sorted(folder.glob('diag-*.json'))
    require([p.name for p in paths] == [f'diag-{i:02d}.json' for i in range(19)] and
            sorted(folder.glob('step-*.json')) == [folder/f'step-{i:02d}.json' for i in range(3)] and
            not any((folder/name).exists() for name in ('done.json', 'snapshot.json', 'path.json')),
            'W3 transcript differs')
    ctx = bytes.fromhex(permit['context'])
    rows = [read(p) for p in paths]
    _w3_check(rows, ctx)
    entry = read(folder/'stall-pending.json')
    require(entry['terminal'] == (b'W3ENTRY1'+ctx).hex() and entry['boot'] == permit['boot'] and
            marker['at'] <= entry['at'] < meta['end_ns'], 'unbound W3 entry')
    times = [s['at'] for s in steps] + [marker['at'], entry['at']]
    last = times[0]
    for row in rows:
        i = row['before']
        require(max(last, times[i-1]) <= row['at'] <= times[i], 'W3 observation outside progress interval')
        last = row['at']
    return dict(observations=[pin(p) for p in paths], pending_at=entry['at'],
                pending_receipt=pin(folder/'stall-pending.json'))


def _conduit_check(rows, ctx):
    """The read-only path is separate from W12DONE1 and the 14-ping proof."""
    require(len(rows) == 3, 'incomplete conduit observations')
    last = 0
    for k, row in enumerate(rows, 1):
        packet = bytes.fromhex(row['raw'])
        require(packet[:40] == b'W12DIAG1'+ctx and len(packet) == 40+_W12_RECORD.size,
                'foreign conduit observation')
        marker, kind, step, ok, error, start, end, body = _W12_RECORD.unpack(packet[40:])
        require((marker, kind, step, ok, error) == (254, k, 0, 1, 0) and last <= start <= end < 780000,
                'failed or unordered conduit observation')
        last = end
        if k < 3:
            require(not any(body), 'early conduit payload')
    m = re.fullmatch(rb'WPATH1 smccc=([0-9a-f]{8}) conduit=([012]) dt=(smc|hvc|disabled|missing|other)\0+', body)
    require(m, 'invalid conduit snapshot')
    version, conduit = int(m[1], 16), int(m[2])
    require(version >= 0x10000 and (version != 0x10000 or conduit == 0), 'inconsistent conduit snapshot')
    return dict(smccc_version=version, conduit=conduit, psci_method=m[3].decode('ascii'))


def _conduit_receive(tls, folder, ctx, meta, valid):
    rows = []
    for i in range(3):
        packet = _exact(tls, 40+_W12_RECORD.size)
        require(packet[:40] == b'W12DIAG1'+ctx, 'foreign conduit packet')
        row = dict(raw=packet.hex(), at=clock())
        publish(folder/f'diag-{i:02d}.json', row)
        rows.append(row)
    sample = _conduit_check(rows, ctx)
    end = _exact(tls, 40)
    with _lock(folder):
        require(end == b'W12PATH1'+ctx and valid(meta['end_ns']), 'missing or late conduit terminal')
        publish(folder/'path.json', dict(at=clock(), terminal=end.hex(), sample=sample))
    return 'observed'


def _conduit_proof(folder, permit, step, meta):
    paths = sorted(folder.glob('diag-*.json'))
    require([p.name for p in paths] == [f'diag-{i:02d}.json' for i in range(3)]
            and list(folder.glob('step-*.json')) == [folder/'step-00.json']
            and not (folder/'done.json').exists() and not (folder/'stall-marker.json').exists(),
            'conduit transcript differs')
    rows = [read(p) for p in paths]
    ctx = bytes.fromhex(permit['context'])
    sample = _conduit_check(rows, ctx)
    result = read(folder/'path.json')
    times = [step['at'], *(row['at'] for row in rows), result['at']]
    require(result['terminal'] == (b'W12PATH1'+ctx).hex() and result['sample'] == sample and
            times == sorted(times) and times[-1] < meta['end_ns'], 'unbound conduit result')
    return dict(conduit_snapshot=sample, observations=[pin(p) for p in paths], path_receipt=pin(folder/'path.json'))


def _snapshot_check(rows, ctx):
    """Accept only one ordered 8-CPU disabled snapshot. No watchdog operation follows."""
    require(len(rows) == 11 and len(ctx) == 32, 'incomplete snapshot')
    last = 0
    samples = []
    for i, row in enumerate(rows):
        packet = bytes.fromhex(row['raw'])
        require(packet[:40] == b'W12DIAG1'+ctx and len(packet) == 40+_W12_RECORD.size,
                'foreign snapshot observation')
        marker, kind, step, ok, error, start, end, body = _W12_RECORD.unpack(packet[40:])
        stage, cpu = (i+1, 0) if i < 3 else (17, i-3)
        require((marker, kind, step, ok, error) == (254, stage, cpu, 1, 0) and last <= start <= end < 780000,
                'failed or unordered snapshot observation')
        last = end
        if i < 3:
            expected = b'' if i < 2 else b'WSNAP1 CLEAN uid=ff status=ff'
            require(body == expected.ljust(168, b'\0'), 'incomplete or negative snapshot header')
            continue
        match = re.fullmatch(rb'cpu=([0-7]) uid=([0-9a-f]{16}(?:,[0-9a-f]{16}){3}) '
                             rb'status=([0-9a-f]{16}(?:,[0-9a-f]{16}){3})\0+', body)
        require(match and int(match[1]) == cpu, 'invalid CPU record')
        uid, status = ([int(x, 16) for x in group.split(b',')] for group in match.groups()[1:])
        require(uid == [0x19bd54bd, 0x0b37571b, 0x946f609b, 0x54539de6] and status[:2] == [0, 0],
                'unverified guest UID or disabled state')
        samples.append(dict(cpu=cpu, uid=uid, status=status))
    return samples


def _snapshot_receive(tls, folder, ctx, meta, valid):
    rows = []
    for i in range(11):
        packet = _exact(tls, 40+_W12_RECORD.size)
        require(packet[:40] == b'W12DIAG1'+ctx, 'foreign snapshot packet')
        row = dict(raw=packet.hex(), at=clock())
        publish(folder/f'diag-{i:02d}.json', row)
        rows.append(row)
    samples = _snapshot_check(rows, ctx)
    end = _exact(tls, 40)
    with _lock(folder):
        require(end == b'W12SNAP1'+ctx and valid(meta['end_ns']), 'missing or late snapshot terminal')
        publish(folder/'snapshot.json', dict(at=clock(), terminal=end.hex(), samples=samples))
    return 'observed'


def _snapshot_proof(folder, permit, step, meta):
    paths = sorted(folder.glob('diag-*.json'))
    require([p.name for p in paths] == [f'diag-{i:02d}.json' for i in range(11)]
            and list(folder.glob('step-*.json')) == [folder/'step-00.json']
            and not any((folder/name).exists() for name in ('path.json', 'done.json', 'stall-marker.json')),
            'snapshot transcript differs')
    ctx = bytes.fromhex(permit['context'])
    rows = [read(p) for p in paths]
    samples = _snapshot_check(rows, ctx)
    result = read(folder/'snapshot.json')
    times = [step['at'], *(row['at'] for row in rows), result['at']]
    require(result['terminal'] == (b'W12SNAP1'+ctx).hex() and result['samples'] == samples and
            times == sorted(times) and times[-1] < meta['end_ns'], 'unbound snapshot result')
    return dict(guest_snapshot=samples, observations=[pin(p) for p in paths],
                snapshot_receipt=pin(folder/'snapshot.json'))


def tls_exchange(tls, folder, meta, cert, *, virtual=False, channels=None, on_event=lambda kind, value: None):
    """One mutual-TLS experiment permit for the switch-permitted boot."""
    import secrets
    from cryptography.hazmat.primitives import hashes
    from mainline.s22plus_native_data_backup_h0.receive_tls import verify_route_signature, admit_route
    peer = cert.fingerprint(hashes.SHA256())
    require(tls.version() == 'TLSv1.3' and not tls.session_reused and
            hashlib.sha256(tls.getpeercert(binary_form=True)).digest() == peer and peer.hex() == meta['server_sha256'],
            'wrong watchdog TLS session')
    nonce = secrets.token_bytes(32)
    tls.sendall(b'W12REQ01'+nonce)
    msg = _exact(tls, 8+32+32+32+36+832)
    size = _exact(tls, 1)
    sig = _exact(tls, size[0])
    hello = msg+size+sig
    task = bytes.fromhex(meta['task'])
    boot = msg[104:140].decode('ascii')
    require(msg[:72] == b'W12HEL01'+task+nonce and any(msg[72:104]) and boot == str(uuid.UUID(boot)),
            'watchdog authentication context')
    route = dict(raw=msg[140:].hex(), signature=sig.hex(), boot_id=boot, nonce=nonce.hex(), peer=peer.hex())
    verify_route_signature(cert, route)
    if meta.get('station_start')=='USB1':
        from s22plus_v2_service_start import exchange
        if not virtual:
            admit_route(route)
        else:
            require(msg[140:]==b'\x02\0\0\0\x01'+bytes(827),'VM route')
        start_hello=publish(folder/('hello-'+nonce.hex()+'.json'), dict(hello=hello.hex(), at=clock()))
        def live_start(deadline):
            return not (folder/'stop.json').exists() and meta['host_boot']==host_boot() and clock()<deadline
        exchange(tls,folder,meta,cert,start_hello,boot,live_start)
    switch = read(folder/'switch-consumed.json')
    if switch['boot'] != boot or switch['task'] != meta['task'] or switch['image'] != meta['image']:
        stop(folder, 'USB identity differs from the one-time Wi-Fi permission')
        raise ValueError('foreign USB boot')
    hello_pin = (start_hello if meta.get('station_start')=='USB1' else
                 publish(folder/('hello-'+nonce.hex()+'.json'), dict(hello=hello.hex(), at=clock())))
    if not virtual:
        try:
            admit_route(route)
        except ValueError:
            stop(folder, 'USB route outcome uncertain')
            raise
    ctx = hashlib.sha256(hello).digest()

    def valid(deadline):
        return not (folder/'stop.json').exists() and meta['host_boot'] == host_boot() and clock() < deadline
    with _lock(folder):
        claimed = False
        if valid(meta['last_permit_ns'] + (0 if 'station_start' in meta else USB_WINDOW)):
            try:
                publish(folder/'consumed.json', dict(boot=boot, context=ctx.hex(), route=route, task=meta['task'],
                                                     image=meta['image'], hello=hello_pin, at=clock()))
                claimed = True
            except FileExistsError:
                pass
        if not claimed:
            tls.sendall(b'W12DENY1'+ctx)
            return 'denied'
        if on_event('after-consume', boot) == 'drop':
            return 'lost'
        if not valid(meta['end_ns']):
            return 'stopped'
        tls.sendall(b'W12ALLOW'+ctx)
    if meta['variant'] == 'SESSION':
        if channels is not None:
            channels.start(folder,meta,ctx)
        try:
            return _session_steps(tls, folder, meta, ctx, valid, on_event, channels)
        finally:
            if channels is not None:
                channels.close()
    steps = STEPS[meta['variant']]
    diagnostics = meta['variant'] == 'W12' and meta.get('diagnostics') == 'W12DIAG1'
    if meta['variant'] == 'W3':
        require(meta.get('diagnostics') == 'W3DIAG1', 'W3 diagnostics missing')
        diagnostics = True
    rows = []
    for i in range(steps):
        packet = _w12_next(tls, folder, ctx, rows, i) + _exact(tls, 33) if diagnostics else _exact(tls, 41)
        require(packet == b'W12STEP1'+ctx+bytes([i]), 'wrong progress step')
        on_event('step', i)
        with _lock(folder):
            go = valid(meta['end_ns'])
            publish(folder/f'step-{i:02d}.json', dict(step=i, at=clock(), decision='CONT' if go else 'STOP'))
            tls.sendall((b'W12CONT1' if go else b'W12STOP1')+ctx+bytes([i]))
        if not go:
            return 'stopped'
    if meta['variant'] == 'SNAPSHOT':
        return _snapshot_receive(tls, folder, ctx, meta, valid)
    if meta['variant'] == 'CONDUIT':
        return _conduit_receive(tls, folder, ctx, meta, valid)
    if meta['variant'] == 'W12':
        tls.settimeout(45)
        packet = _w12_next(tls, folder, ctx, rows, steps) + _exact(tls, 32) if diagnostics else _exact(tls, 40)
        require(packet == b'W12DONE1'+ctx and valid(meta['end_ns']), 'no verified disarm')
        publish(folder/'done.json', dict(at=clock()))
        return 'completed'
    require(meta['variant'] == 'W3' and _w12_next(tls, folder, ctx, rows, 3) + _exact(tls, 32) ==
            b'W3STALL1'+ctx, 'no fault-entry marker')
    on_event('before-marker', boot)
    with _lock(folder):
        if not valid(meta['end_ns']):
            return 'stopped-before-stall'
        publish(folder/'stall-marker.json', dict(boot=boot, last_step=steps-1, at=clock()))
        tls.sendall(b'W3STACK1'+ctx)
    # A sent ACK alone cannot establish reception or a pending stall child.
    tls.settimeout(7)
    for i in range(16, 19):
        packet = _exact(tls, 40+_W12_RECORD.size)
        require(packet[:40] == b'W12DIAG1'+ctx, 'foreign W3 packet')
        row = dict(raw=packet.hex(), at=clock(), before=4)
        publish(folder/f'diag-{i:02d}.json', row)
        rows.append(row)
    _w3_check(rows, ctx)
    end = _exact(tls, 40)
    with _lock(folder):
        require(end == b'W3ENTRY1'+ctx and valid(meta['end_ns']), 'missing or late W3 entry')
        publish(folder/'stall-pending.json', dict(at=clock(), boot=boot, terminal=end.hex()))
    return 'stalled'


def service_end(folder):
    """Host clock of guest boot time SERVICE_END, from the consumed switch request."""
    consumed = read(folder/'switch-consumed.json')
    received = read(verify(consumed['received']))
    # The switch listener authenticated this pinned wire record. Derive the
    # cutoff from its payload, never a separately editable copy of the time.
    from mainline.s22plus_root_handoff_h0 import apt_wire as wire
    packet = bytes.fromhex(received['packet'])
    require(len(packet) == wire.HEADER.size + wire.PROGRESS_BODY.size + 32, 'wrong switch length')
    magic, verb, boot, nonce, task, size = wire.HEADER.unpack_from(packet)
    stage, ms, purpose = wire.PROGRESS_BODY.unpack_from(packet, wire.HEADER.size)
    require(magic == wire.REQ and verb == wire.PROGRESS and size == wire.PROGRESS_BODY.size and
            stage == 1 and purpose == _purpose(consumed) and task.hex() == consumed['task'] and
            nonce.hex() == consumed['nonce'] and str(uuid.UUID(bytes=boot)) == consumed['boot'] and
            type(consumed.get('guest_ms')) is int and consumed['guest_ms'] == ms and 0 < ms < 110000,
            'switch timestamp or identity differs')
    return received['at'] - ms * 1_000_000 + SERVICE_END


def _panel_read(tls, folder, ctx, end, valid):
    """One raw sysfs line under the existing mutual TLS session. No acknowledgement."""
    require(_exact(tls, 40) == b'W12PNL01'+ctx, 'panel report context differs')
    size = int.from_bytes(_exact(tls, 2), 'big')
    require(0 < size < 1536, 'panel report size differs')
    raw = _exact(tls, size)
    require(raw.endswith(b'\n') and raw.count(b'\n') == 1 and valid(end), 'invalid or late panel report')
    publish(folder/'panel-r4.json', dict(context=ctx.hex(), at=clock(), raw=raw.hex()))


def _panel_receipt(folder, permit, steps, end):
    """Bind bytes to their slot. Offline panel_off.decode decides the DSI outcome."""
    receipt = pin(folder/'panel-r4.json')
    record = read(verify(receipt))
    raw = bytes.fromhex(record['raw'])
    require(len(steps) >= 2 and steps[0]['at'] <= record['at'] <= steps[1]['at'] < end and
            record['context'] == permit['context'] and 0 < len(raw) < 1536 and
            raw.endswith(b'\n') and raw.count(b'\n') == 1 and record['raw'] == raw.hex(),
            'panel report does not match active session')
    return receipt


def _idle_read(tls, folder, ctx, mode, steps):
    # One-way evidence between the last progress reply and mandatory DONE.
    # It cannot cause a grant, adjust deadlines or authorize another ping.
    require(steps > 1 and _exact(tls, 32) == ctx, 'idle report context differs')
    size = int.from_bytes(_exact(tls, 2), 'big')
    require(0 < size < 3072, 'idle report length differs')
    raw = _exact(tls, size)
    require(_idle_frame(raw, mode), 'idle report mode or framing differs')
    publish(folder/'idle.json', dict(context=ctx.hex(), steps=steps, at=clock(), raw=raw.hex()))
    return raw


def _idle_frame(raw, mode):
    return (mode in ('wfi','deep') and raw.startswith(b'I1 1 ' if mode=='deep' else b'I1 0 ') and
            raw.endswith(b'\n') and raw.count(b'\n') == 1 and 0 < len(raw) < 3072)


def _idle_receipt(folder, permit, steps, done, mode):
    # The offline decoder verifies the measurements. An attached report by
    # itself is not proof of deep-state entry or a power reduction.
    receipt = pin(folder/'idle.json')
    record = read(verify(receipt))
    raw = bytes.fromhex(record['raw'])
    require(_idle_frame(raw, mode) and record['raw'] == raw.hex() and record['context'] == permit['context']
            and record['steps'] == len(steps) > 1 and steps[-1]['at'] <= record['at'] <= done['at'],
            'idle report does not belong to the completed session')
    return receipt


def _performance(value):
    mode = value.get('performance')
    if mode is not None:
        require(mode in ('current', 'clocks', 'domains') and _idle_mode(value) == 'deep',
                'performance requires the deep SESSION')
    return mode


def _service_probe(folder, meta, ctx, step, end, valid):
    """One fixed, read-only service operation after a progress ACK. No retries or control decisions."""
    from pathlib import Path
    import device_action_raw_capture_v1 as raw
    import s22plus_installed_lan_observation_v1 as installed
    from mainline.s22plus_installed_network_h0 import lan

    start = clock()
    deadline = min(start + 3 * SECOND, end)
    def guard():
        require(valid(deadline), 'performance observation expired')

    root = Path(__file__).resolve().parents[5]
    r4 = root/'workspace/private/outputs/s22plus-oled-off-h0-20261207/r4'
    out = folder/f'perf-ssh-{step:02d}'
    out.mkdir(mode=0o700)
    facts = dict(step=step, started=start, context=ctx.hex(), status='UNAVAILABLE')
    try:
        guard()
        permit = read(folder/'consumed.json')
        switch = read(folder/'switch-consumed.json')
        address = read(verify(switch['received']))['station']
        require(permit['boot'] == switch['boot'] and permit['context'] == ctx.hex() and
                permit['task'] == switch['task'] == meta['task'] and
                permit['image'] == switch['image'] == meta['image'] and _station_ok(meta,address),
                'service identity differs')
        wifi = meta['wifi']
        network = ipaddress.IPv4Network(wifi['network'])
        plan = dict(interface=wifi['interface'],ifindex=wifi['ifindex'],
                    host=wifi['local']+'/'+str(network.prefixlen))
        def fixed(name,digest):
            receipt = pin((r4/name).resolve(strict=True))
            require(receipt['sha256']==digest,'retained service fixture changed')
            return read(verify(receipt))
        keys = fixed('ssh.json','1b4da927f0ebe7abb03327f5c07440c3716e4d2ada5baf642f3308c4877da642')
        body = fixed('service-input.json','23e4ef50b8a82e4d63d90baad19a00c826c596ddb30391097c5aae5a7764143b')['token']
        session = dict(station=address, challenge=hashlib.sha256(uuid.uuid4().bytes).hexdigest())
        options = dict(plan,client=str(verify(keys['client'])),known=str(verify(keys['known'])))
        argv = lan.command(session,options)[:-2]+['-o','HostKeyAlgorithms=ssh-ed25519','lab@'+address,'read-service']
        publish(out/'intent.json',dict(task=permit['task'],step=step,boot=permit['boot'],argv=argv,deadline=deadline))
        guard()
        facts['connect_start'] = clock()
        tcp,details = installed.bound_tcp(session,plan,deadline)
        with tcp:
            facts['connected'] = clock()
            publish(out/'connected.json',details)
            handle,passed = installed.ssh_over_socket(tcp,session['challenge'],argv,out,deadline,guard,bounded_proxy=True)
        facts['finished'] = clock()
        facts['capture'] = pin(handle.receipt_path)
        raw.require_success(handle)
        expected = ('1000\n1000\n'+permit['boot']+'\n'+body+'\n').encode()
        require(passed and raw.read_stdout(handle,maximum=2048)==expected,'wrong installed service response')
        guard()
        facts['status'] = 'VERIFIED'
    except Exception as error:
        facts['error'] = type(error).__name__
    publish(out/'result.json',facts)


# The optional fixed-response load is subordinate to the TLS owner. No
# caller-supplied path, address, duration, redirects or external executable.
LAN_BYTES = 1 << 20
LAN_ROW = struct.Struct('>QQQH32s')
LAN_LIMIT = 65536
LONG_UFS = 'da8a41d093dd77d085f437ba5b33add788d18fb3f272b0ec6f9b510c437964ec'
LONG_METER = '5c560d560d77d37bd539803a361d23b0707e485cd537033d52241751526061f8'


def _lan_profile(value):
    from s22plus_mainline_m4_v1 import v2_wire_release
    attended = v2_wire_release(value)
    if attended is not None:
        from s22plus_native_records_v3 import canonical
        require(hashlib.sha256(canonical(value)).hexdigest() == attended.seal and
                value['variant'] == 'SESSION' and value['lan_seconds'] == 180 and
                _panel_r4(value) and _performance(value) == 'current', 'wrong V2 attended delivery')
        return 180
    from s22plus_autonomous_cycle_v1 import SUSTAIN_INIT, SUSTAIN_MEMBERS
    runtime=value.get('runtime_sources',{})
    duration=SUSTAIN_INIT.get(runtime.get('init',{}).get('sha256'))
    if 'lan_seconds' not in value:
        require(not duration and runtime.get('g0q_ml030.ko',{}).get('sha256')!=LONG_UFS,
                'missing sustained profile')
        return None
    require(value['lan_seconds']==duration and
            runtime['transport']['sha256']==SUSTAIN_MEMBERS['transport'], 'wrong sustained init')
    duration = value['lan_seconds']
    runtime = value['runtime_sources']
    require(type(duration) is int and duration in (180,360,610) and _panel_r4(value) and
            _performance(value)=='current' and runtime['g0q_ml030.ko']['sha256']==LONG_UFS and
            runtime['pc-power/pc_service_power.ko']['sha256']==LONG_METER,
            'unqualified sustained LAN profile')
    return duration


LAN_PREFIX = 65536


def _prefix_headers(header):
    lines = bytes(header).split(b'\r\n')
    if not lines[0].startswith((b'HTTP/1.0 206 ', b'HTTP/1.1 206 ')):
        return False
    fields = {}
    for line in lines[1:]:
        key, sep, value = line.partition(b':')
        if not sep or not key or key.strip() != key or b' ' in key or b'\t' in key:
            return False
        fields.setdefault(key.lower(), []).append(value.strip(b' \t'))
    return (fields.get(b'content-range') == [b'bytes 0-65535/1048576'] and
            fields.get(b'content-length') == [b'65536'] and
            b'transfer-encoding' not in fields and b'content-encoding' not in fields)


def _fixed_web(address, local, interface, index, expected, check, *, prefix=False, trace=None):
    """One on-link connection and one fixed GET. Timeout applies to the whole exchange."""
    start=clock()
    until=start+2*SECOND
    # Update only the current request. No packet bodies, extra sockets or disk
    # writes in the progress path. This never extends the exchange deadline.
    if trace is not None:
        trace.update(start=start, phase='bind', wire_bytes=0, body_bytes=0)
    def guard(sock):
        check()
        left=until-clock()
        require(left>0 and socket.if_nametoindex(interface)==index,'LAN request expired or link changed')
        sock.settimeout(left/SECOND)
    peer=(address,8080)
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as tcp:
        tcp.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,interface.encode()+bytes(1))
        tcp.setsockopt(socket.SOL_SOCKET,socket.SO_DONTROUTE,1)
        tcp.bind((local,0))
        guard(tcp)
        if trace is not None:trace['phase']='connect'
        tcp.connect(peer)
        connected=clock()
        if trace is not None:trace.update(phase='peer', connected=connected)
        port=tcp.getsockname()[1]
        if trace is not None:trace['port']=port
        require(tcp.getpeername()==peer and tcp.getsockname()==(local,port) and port>0 and
                tcp.getsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,32).rstrip(bytes(1))==interface.encode()
                and tcp.getsockopt(socket.SOL_SOCKET,socket.SO_DONTROUTE)==1,'LAN endpoint changed')
        guard(tcp)
        size = LAN_PREFIX if prefix else LAN_BYTES
        part = b'Range: bytes=0-65535\r\n' if prefix else b''
        # The installed server ignores Range with HTTP/1.0. A full response
        # cannot count as a prefix, and a failed request has no fallback.
        version = b'1.1' if prefix else b'1.0'
        if trace is not None:trace['phase']='send'
        tcp.sendall(b'GET /sustain.bin HTTP/'+version+b'\r\nHost: '+address.encode()+
                    b'\r\n'+part+b'Connection: close\r\n\r\n')
        if trace is not None:trace.update(phase='first-byte',sent=clock())
        data=bytearray()
        offset=None
        while len(data)<size+4097:
            guard(tcp)
            block=tcp.recv(min(131072,size+4097-len(data)))
            if not block:
                break
            data.extend(block)
            if trace is not None:
                now=clock()
                trace.setdefault('first_byte',now)
                if offset is None:
                    sep=data.find(b'\r\n\r\n',0,4097)
                    if sep>=0:offset=sep+4
                body_bytes=0 if offset is None else len(data)-offset
                phase='headers' if offset is None else 'body' if body_bytes<size else 'eof'
                trace.update(phase=phase,last_byte=now,wire_bytes=len(data),body_bytes=body_bytes)
        ended=clock()
        if trace is not None:trace.update(phase='validate',ended=ended)
    header,sep,body=data.partition(b'\r\n\r\n')
    digest=hashlib.sha256(body).digest()
    require(ended<until and sep and len(header)<4093 and
            (_prefix_headers(header) if prefix else
             header.startswith((b'HTTP/1.0 200 ',b'HTTP/1.1 200 '))) and
            len(body)==size and digest==expected,'wrong LAN response')
    return LAN_ROW.pack(start,connected,ended,port,digest)


def _web_slot(earliest, deadline, cancel, guard):
    # Waiting consumes the existing budget. No catch-up burst after a delay.
    guard()
    now = clock()
    if max(now, earliest) + 2 * SECOND >= deadline:
        return False
    if now < earliest:
        require(not cancel.wait((earliest - now) / SECOND), 'LAN cancelled')
        guard()
        now = clock()
        require(now >= earliest, 'short LAN wait')
    return now + 2 * SECOND < deadline


def _web_load(folder,meta,ctx,step,end,valid,cancel,heartbeat,channels=None):
    """After the first SSH identity check only. No feedback into the watchdog."""
    import os
    path=folder/'lan-samples.bin'
    details=dict(step=step,context=ctx.hex(),count=0,status='INCOMPLETE')
    observe=meta.get('lan_diagnostics')=='stages-1'
    if observe:
        progress=dict(phase='first-ssh')
        series=hashlib.sha256()
    try:
        ssh=read(folder/f'perf-ssh-{step:02d}'/'result.json')
        permit=read(folder/'consumed.json')
        switch=read(folder/'switch-consumed.json')
        address=read(verify(switch['received']))['station']
        require(ssh['status']=='VERIFIED' and ssh['context']==permit['context']==ctx.hex() and
                ssh['step']==step and permit['boot']==switch['boot'] and
                permit['task']==switch['task']==meta['task'] and
                permit['image']==switch['image']==meta['image'] and _station_ok(meta,address),
                'LAN service identity differs')
        if observe:progress=dict(phase='prepare')
        wifi=meta['wifi']
        duration=meta['lan_seconds']
        require(duration in (180,360,610),'unsupported window')
        prefix = duration in (360, 610)
        size = LAN_PREFIX if prefix else LAN_BYTES
        expected=hashlib.sha256(permit['boot'].encode()+b'\n'+b'Z'*(size-37)).digest()
        ack=read(folder/f'step-{step:02x}.json')['at']
        deadline=min(ack+(duration+18)*SECOND,end-25*SECOND)
        def guard():
            require(not cancel.is_set() and valid(deadline) and clock()-heartbeat[0]<8*SECOND,
                    'lost active LAN owner')
        guard()
        # Fixed offered-load comparison. Waiting adds no requests or permits.
        interval = SECOND // 4 if duration in (360, 610) else 0
        details.update(min_period_ns=interval, response_bytes=size)
        publish(folder/'lan-intent.json',dict(context=ctx.hex(),image=permit['image'],step=step,
                local=wifi['local'],interface=wifi['interface'],ifindex=wifi['ifindex'],
                peer=[address,8080],deadline=deadline,expected=expected.hex(),seconds=duration,min_period_ns=interval,
                response_bytes=size))
        with path.open('xb',buffering=0) as out:
            sync=clock()
            earliest = 0
            while _web_slot(earliest, deadline, cancel, guard):
                require(details['count']<LAN_LIMIT,'request ceiling')
                if observe:progress=dict(sequence=details['count']+1)
                row=_fixed_web(address,wifi['local'],wifi['interface'],wifi['ifindex'],expected,guard,
                               prefix=prefix,**({'trace':progress} if observe else {}))
                if observe:progress['phase']='record'
                earliest = LAN_ROW.unpack(row)[0] + interval
                require(out.write(row)==len(row),'LAN evidence write')
                details['count']+=1
                if observe:
                    series.update(row)
                    progress=dict(phase='between')
                if clock()-sync>=5*SECOND:
                    os.fsync(out.fileno())
                    sync=clock()
            if observe:progress=dict(phase='flush',started=clock())
            os.fsync(out.fileno())
        guard()
        if observe:progress=dict(phase='finalize',started=clock())
        receipt=pin(path,maximum=LAN_ROW.size*LAN_LIMIT)
        if observe:guard()
        details.update(status='ENDED',samples=receipt)
    except Exception as error:
        if channels is not None and isinstance(error,TimeoutError) and observe:
            channels.timeout(progress)
        details['error']=type(error).__name__
        if observe:
            details['failure']=dict(progress, at=clock(), errno=getattr(error,'errno',None))
            details['completed_sha256']=series.hexdigest()
    publish(folder/'lan-result.json',dict(details,ended=clock()))


def _panel_completed(folder):
    # A long display handoff cannot continue on unavailable, skipped or
    # malformed observations. Raw bytes have already been published.
    try:
        from pathlib import Path
        path=Path(__file__).resolve().parent.parent/'s22plus_root_handoff_h0/panel_off.py'
        receipt=pin(path)
        if receipt['sha256']!='182500bd21e739a9974a3964294e95bfca7e9378222b5915d3fc5be651a2c901':
            return False
        from mainline.s22plus_root_handoff_h0 import panel_off
        if Path(panel_off.__file__).resolve()!=verify(receipt):
            return False
        return panel_off.decode(bytes.fromhex(read(folder/'panel-r4.json')['raw']),1).get('outcome')=='DONE'
    except Exception:
        return False


def _session_steps(tls, folder, meta, ctx, valid, on_event, channels=None):
    """SESSION: acknowledge W12STEP1 dynamically until W12DONE1 (post-experiment disarm)."""
    end = min(meta['end_ns'], service_end(folder))
    i = 0
    first_probe = None
    worker=None
    cancel=threading.Event()
    heartbeat=[0]
    panel_ok=True
    try:
        while True:
            head = _exact(tls, 8)
            if meta.get('performance') and head == b'W12PERF1':
                require(first_probe is None and i >= 2 and _exact(tls,32)==ctx, 'service marker differs')
                first_probe = i
                publish(folder/'perf-start.json',dict(step=i,context=ctx.hex(),at=clock()))
                head = _exact(tls,8)
            if meta.get('idle_mode') and head == b'W12IDL01':
                raw = _idle_read(tls, folder, ctx, meta['idle_mode'], i)
                head = _exact(tls, 8)
                if channels is not None:
                    from s22plus_observed_usb import terminal
                    early=terminal(raw)
                    require((early and channels.used.is_set() and head==b'W12HALT1') or
                            (raw.startswith(b'I1 1 L1 ') and head==b'W12DONE1'),'observer terminal mismatch')
                    if early:
                        publish(folder/'early-report.json',dict(steps=i,context=ctx.hex(),raw=raw.hex()))
                else:
                    require(head == b'W12DONE1', 'idle report must be final')
            elif meta.get('idle_mode'):
                require(head != b'W12DONE1', 'missing idle report')
            if head==b'W12DONE1' or (channels is not None and head==b'W12HALT1' and (folder/'early-report.json').is_file()):
                require(_exact(tls, 32) == ctx, 'wrong disarm context')
                publish(folder/'done.json', dict(at=clock(), steps=i))
                return 'completed'
            require(head == b'W12STEP1' and i < SESSION_MAX_STEPS and _exact(tls, 33) == ctx+bytes([i]),
                    'wrong progress step')
            on_event('step', i)
            with _lock(folder):
                go = valid(end) and panel_ok
                publish(folder/f'step-{i:02x}.json', dict(step=i, at=clock(), decision='CONT' if go else 'STOP'))
                tls.sendall((b'W12CONT1' if go else b'W12STOP1')+ctx+bytes([i]))
            if not go:
                return 'stopped'
            heartbeat[0]=clock()
            if (channels is None or not channels.used.is_set()) and first_probe is not None and i-first_probe in (0,2,4,6,8):
                _service_probe(folder,meta,ctx,i,end,valid)
                if 'lan_seconds' in meta and i==first_probe:
                    worker=threading.Thread(target=_web_load,daemon=True,
                        args=(folder,meta,ctx,i,end,valid,cancel,heartbeat,channels))
                    worker.start()
            i += 1
            if i == 1 and meta.get('panel_r4') is True:
                _panel_read(tls, folder, ctx, end, valid)
                if 'lan_seconds' in meta:
                    panel_ok=_panel_completed(folder)
    except (EOFError, OSError) as error:   # socket.timeout is an OSError: a hang, a bite or a lost link
        publish(folder/'session-lost.json', dict(at=clock(), steps=i, reason=type(error).__name__))
        return 'session-lost'
    finally:
        cancel.set()
        if worker is not None and worker.ident is not None:
            worker.join(3)


# Optional, one-way W3 evidence from the original boot. These packets are
# outside the request/response path and never enter the grant or proof logic.
_USB_NOTE = struct.Struct('>B4sBQ4I16B')
USB_EVENTS = ('', 'reply-error', 'not-accepted', 'accepted', 'adapter', 'gadget',
              'first-tick', 'decision', 'state-change', 'peer')
_USB_FIELDS = ('guest_ms', 'code', 'adapter_errno', 'io_errors', 'write_ms',
               'adapter', 'have_sample', 'gate', 'udc', 'ic_changed', 'writes', 'write_status',
               'echo', 'prewrite', 'bc', 'cc', 'st1', 'begin_bc', 'begin_cc', 'commands', 'rejected')


def _usb_observer(value):
    from s22plus_mainline_m4_v1 import v2_wire_release
    attended = v2_wire_release(value)
    if attended is not None:
        require(_lan_profile(value) == 180, 'wrong delayed pilot')
        return 'W3U1-32'
    from s22plus_autonomous_cycle_v1 import SUSTAIN_USB_INIT, SUSTAIN_DELAYED
    digest = value.get('runtime_sources', {}).get('init', {}).get('sha256')
    if value.get('variant') == 'SESSION':
        if digest == SUSTAIN_USB_INIT and _lan_profile(value) == 180:
            return 'W3U1'
        if digest in SUSTAIN_DELAYED and _lan_profile(value) == SUSTAIN_DELAYED[digest]:
            return 'W3U1-32'
    return None


def _observes_usb(meta):
    if meta['variant'] == 'SESSION':
        if meta.get('usb_observer') == 'W3U1-32':
            return meta.get('lan_seconds') in (180, 360, 610)
        return meta.get('lan_seconds') == 180 and meta.get('usb_observer') == 'W3U1'
    return meta['variant'] == 'W3'


def _switch_time(meta, ms):
    if meta.get('usb_observer') == 'W3U1-32':
        return 32000 <= ms < 105000
    return 0 < ms < 110000


def usb_observation(folder, meta, key, record):
    """Authenticate a single record. Missing or out-of-order packets imply no other facts."""
    from mainline.s22plus_root_handoff_h0 import apt_wire as wire
    packet = bytes.fromhex(record['packet'])
    # Reuse the fixed one-way 46-byte frame length, with a distinct payload tag.
    verb, boot, nonce, task, body = wire.request(key, packet, tree_terminal=True)
    require(_observes_usb(meta) and verb == wire.PROGRESS and len(body) == _USB_NOTE.size and
            task.hex() == meta['task'] and _station_ok(meta, record['station']) and
            0 < record['port'] < 65536, 'foreign W3 USB observation')
    ordinal, magic, index, *fields = _USB_NOTE.unpack(body)
    require(ordinal == 4 and magic == b'W3U1' and 0 < index < len(USB_EVENTS), 'unknown W3 USB observation')
    decision = read(folder/'switch-consumed.json')
    require(decision['task'] == meta['task'] and decision['image'] == meta['image'] and
            decision['boot'] == str(uuid.UUID(bytes=boot)) and nonce.hex() != decision['nonce'] and
            meta['from_ns'] <= decision['at'] <= record['at'] < meta['end_ns'], 'unbound W3 USB observation')
    sample = dict(zip(_USB_FIELDS, fields, strict=True))
    require(0 < sample['guest_ms'] < 780000 and sample['adapter'] <= 3 and sample['gate'] <= 11 and
            sample['udc'] in (*range(10), 254, 255) and sample['have_sample'] <= 1 and
            sample['ic_changed'] <= 1 and sample['writes'] <= 1 and sample['write_status'] <= 5 and
            sample['commands'] <= 32 and sample['write_ms'] <= sample['guest_ms'], 'invalid W3 USB fields')
    code = sample['code']
    require((index == 1 and code > 0) or index in (2, 5) or
            (index == 3 and code == ord('R')) or (index == 9 and code in (0, 1, 2)) or
            (index in (4, 6, 7, 8) and code == 0), 'invalid W3 USB event code')
    return dict(event=USB_EVENTS[index], **sample)


def _usb_note(folder, meta, key, packet, station, port):
    """Never answer, repeat a decision, or interrupt recovery for diagnostic loss."""
    if not _observes_usb(meta) or len(packet) != 169 or packet[91:96] != b'\x04W3U1':
        return False
    try:
        row = dict(packet=packet.hex(), station=station, port=port, at=clock())
        sample = usb_observation(folder, meta, key, row)
        target = folder/('usb-note-'+sample['event']+'.json')
        if not target.exists():
            publish(target, row)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return True


class _Listener:
    def __init__(self, folder, meta, key, sock):
        self.folder, self.meta, self.key, self.sock = folder, meta, key, sock
        self.finished = threading.Event()
        self.errors = []
        self.counts = dict(packets=0, answered=0, rejected=0, errors=0)
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        from mainline.s22plus_root_handoff_h0 import apt_wire as wire
        self.sock.settimeout(0.5)
        while not self.finished.is_set():
            try:
                packet, (station, port) = self.sock.recvfrom(wire.LIMIT+1)
            except socket.timeout:
                continue
            except OSError as error:
                self.errors.append(repr(error))
                return
            if self.finished.is_set():  # no record after the owner stopped listening
                return
            if _usb_note(self.folder, self.meta, self.key, packet, station, port):
                continue
            self.counts['packets'] += 1
            try:
                outcome = switch_request(self.folder, self.meta, self.key, packet, station, port, self.sock)
            except Exception as error:  # recorded; the guest stays closed without a reply
                self.counts['errors'] += 1
                self.errors.append(repr(error))
                return
            self.counts['answered' if outcome else 'rejected'] += 1

    def summary(self):
        return dict(self.counts, stopped=not self.thread.is_alive(), at=clock())


def require_wifi_interface(wifi):
    require(socket.if_nametoindex(wifi['interface']) == wifi['ifindex'], 'watchdog Wi-Fi peer link changed')


def _wifi_socket(meta):
    wifi = meta['wifi']
    require_wifi_interface(wifi)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, wifi['interface'].encode()+b'\0')
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_DONTROUTE, 1)
        sock.bind((wifi['local'], WIFI_PORT))
        return sock
    except BaseException:
        sock.close()
        raise


def collect(adapter, request, value, root, guard):
    """Live owner for the original grant. Returns proof() of its own records."""
    import s22plus_mainline_access_v1 as access
    from s22plus_mainline_backup_v1 import tls_context
    from mainline.s22plus_root_handoff_h0 import apt_release_owner, m4_collect
    variant = variant_of(value)
    grant, bound = apt_release_owner.binding(adapter, request, value)
    ctx, cert = tls_context(value)
    key, _ = keys(value)
    plan = adapter.configuration(request)['mainline_access']
    manifest = dict(candidate_id=value['ap']['sha256'], network=value['network'], port=PORT)
    folder = root/FOLDER
    guard()
    folder.mkdir(mode=0o700)
    meta = open_owner(folder, request=request, value=value, cert=cert, grant=grant, bound=bound)

    def live(deadline=meta['end_ns']):
        guard()
        require(host_boot() == meta['host_boot'] and clock() < deadline, 'watchdog observation expired')

    sock = _wifi_socket(meta)
    listener = _Listener(folder, meta, key, sock)
    listener.thread.start()
    network = root/NETWORK
    outcome = None
    try:
        # Only the separately registered bridge authenticates the USB endpoint first.
        while 'station_start' not in meta and not (folder/'switch-consumed.json').exists():
            live(meta['last_permit_ns'])
            require(not listener.errors, 'watchdog Wi-Fi listener failed')
            time.sleep(0.2)
        arrival = min(meta['end_ns'], clock() + USB_WINDOW)
        network.mkdir(mode=0o700)
        try:
            found = m4_collect.wait_endpoint(network, manifest, arrival, lambda: live(arrival))
            found = access.configure(plan, manifest, found, network, lambda: live(arrival), deadline_ns=arrival)

            def check(label):
                live()
                require(access.endpoint(access.capture_endpoint(network, 'usb-'+label), manifest) == found,
                        'watchdog NCM binding changed')
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tcp:
                tcp.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, found['interface'].encode()+b'\0')
                tcp.bind((manifest['network']['host_ip'], 0))
                check('before-connect')
                tcp.settimeout(5)
                tcp.connect((manifest['network']['device_ip'], PORT))
                with ctx.wrap_socket(tcp) as tls:
                    check('after-connect')
                    tls.settimeout(25)
                    def expire():
                        try:
                            tls.shutdown(socket.SHUT_RDWR)
                        except OSError:
                            pass
                    timer = threading.Timer(max(0, (meta['end_ns']-clock())/SECOND), expire)
                    timer.daemon = True
                    timer.start()
                    try:
                        channels=None
                        if value.get('service_observer')=='SVO1':
                            from s22plus_observed_usb import Channels
                            channels=Channels(value['observed_keys'],found['interface'],socket.if_nametoindex(found['interface']),
                                              manifest['network']['host_ip'],manifest['network']['device_ip'])
                        outcome = tls_exchange(tls, folder, meta, cert, channels=channels)
                    finally:
                        timer.cancel()
        finally:
            access.cleanup(m4_collect._PhaseNetwork(adapter, network), request)
        publish(folder/'exchange.json', dict(outcome=outcome, at=clock()))
        if outcome in ('stalled', 'session-lost'):
            # The bite resets the handset; its re-entry boot must find the permission consumed.
            mark = folder/('stall-marker.json' if outcome == 'stalled' else 'session-lost.json')
            until = min(meta['end_ns'], read(mark)['at'] + REENTRY_WINDOW)
            first = read(folder/'switch-consumed.json')['boot']
            while clock() < until and not listener.errors:
                guard()
                if any(read(p)['boot'] != first for p in folder.glob('switch-*-denied.json')):
                    break
                time.sleep(0.5)
    finally:
        listener.finished.set()
        listener.thread.join(10)  # recv timeout 0.5 s plus one in-flight request's disk publishes
        sock.close()
        if listener.errors:
            publish(folder/'listener-errors.json', dict(errors=listener.errors[:8], at=clock()))
        publish(folder/'listener-summary.json', listener.summary())
    return proof(adapter, request, value, root)


def _route_writes(route):
    from mainline.s22plus_canary_h0 import max77705_route_record as mx
    return mx.decode(bytes.fromhex(route['raw']), before_client=True)['route_writes']


def proof(adapter, request, value, root):
    """Re-derive the run from the owner's records only (no live state)."""
    from cryptography import x509
    from mainline.s22plus_root_handoff_h0 import apt_wire as wire
    from mainline.s22plus_native_data_backup_h0.receive_tls import verify_route_signature, admit_route
    variant = variant_of(value)
    key, task = keys(value)
    cert = x509.load_pem_x509_certificate(verify(value['credentials']['server.crt']).read_bytes())
    folder = root/FOLDER
    meta = read(folder/'owner.json')
    grant = read(verify(request['grant']))
    require(meta['variant'] == variant and meta['task'] == task.hex() and meta['runner_task'] == request['task'] and
            meta['grant'] == request['grant'] and meta['host_boot'] == grant['host_boot'] and
            meta['image'] == value['runtime_sources']['initramfs']['sha256'] and
            meta['end_ns'] <= grant['deadline_ns'], 'watchdog owner belongs to another run')
    received = {}
    for path in sorted(folder.glob('switch-*-received.json')):
        record = read(path)
        verb, boot, nonce, t, body = wire.request(key, bytes.fromhex(record['packet']))
        stage, ms, purpose = wire.PROGRESS_BODY.unpack(body)
        require(path.name == 'switch-'+nonce.hex()+'-received.json' and verb == wire.PROGRESS and t == task and
                stage == 1 and purpose == _purpose(meta) and _station_ok(meta, record['station']) and
                meta['from_ns'] <= record['at'] < meta['end_ns'], 'foreign switch request')
        received[nonce.hex()] = dict(boot=str(uuid.UUID(bytes=boot)), at=record['at'], receipt=pin(path), guest_ms=ms)
    consumed = read(folder/'switch-consumed.json')
    first = received[consumed['nonce']]
    require(consumed['received'] == first['receipt'] and consumed['boot'] == first['boot'] and
            consumed['task'] == meta['task'] and consumed['image'] == meta['image'] and
            first['at'] <= consumed['at'] < meta['last_permit_ns'] and _switch_time(meta, first['guest_ms']),
            'switch permission was not consumed before its reply')
    denials = []
    for path in sorted(folder.glob('switch-*-denied.json')):
        record = read(path)
        nonce = path.name[len('switch-'):-len('-denied.json')]
        require(nonce in received and nonce != consumed['nonce'] and record['received'] == received[nonce]['receipt'] and
                record['boot'] == received[nonce]['boot'], 'switch refusal differs')
        denials.append(dict(boot=record['boot'], at=record['at']))
    require(set(received) == {consumed['nonce']} | {p.name[len('switch-'):-len('-denied.json')]
                                                     for p in folder.glob('switch-*-denied.json')},
            'switch request without a decision')
    rejected = _rejections(folder, meta, key, received)
    permit = read(folder/'consumed.json')
    require(verify(permit['hello']).parent == folder, 'foreign hello record')
    hello = bytes.fromhex(read(verify(permit['hello']))['hello'])
    route = permit['route']
    verify_route_signature(cert, route)
    admit_route(route)
    require(permit['boot'] == consumed['boot'] == route['boot_id'] and permit['context'] == hashlib.sha256(hello).hexdigest()
            and hello[:40] == b'W12HEL01'+task and hello[104:140].decode('ascii') == permit['boot'] and
            permit['task'] == meta['task'] and permit['image'] == meta['image'] and consumed['at'] <= permit['at'] < meta['end_ns'],
            'experiment permit differs from the switch-permitted boot')
    if variant == 'SESSION':
        require(meta.get('panel_r4', False) is _panel_slot(value), 'panel carrier differs')
        require(meta.get('idle_mode') == _idle_mode(value), 'idle carrier differs')
        require(meta.get('performance') == _performance(value), 'performance carrier differs')
        require(meta.get('lan_seconds')==_lan_profile(value),'sustained profile differs')
        require(meta.get('service_observer')==value.get('service_observer'),'observer profile differs')
        require(type(consumed.get('guest_ms')) is int and consumed['guest_ms'] == first['guest_ms'],
                'switch timestamp differs from authenticated request')
        require(meta.get('usb_observer') == _usb_observer(value),
                'USB observer differs')
        require(meta.get('station_start')==value.get('station_start'),'wrong admission profile')
        facts=dict(_session_proof(folder, meta, permit, consumed, denials, route), switch_rejections=rejected)
        if meta.get('station_start')=='USB1':
            from s22plus_v2_service_start import rederive
            facts['station_start']=rederive(folder,cert,permit)
        return facts
    steps = [read(folder/f'step-{i:02d}.json') for i in range(STEPS[variant])]
    last = permit['at']
    for i, step in enumerate(steps):
        require(step['step'] == i and step['decision'] == 'CONT' and last <= step['at'] < meta['end_ns'],
                'progress acknowledgement differs')
        last = step['at']
    facts = dict(status=STATUS[variant], variant=variant, permitted_boot=permit['boot'], switch_grants=1,
                 experiment_permits=1, progress_acknowledgements=[s['at'] for s in steps],
                 denials=denials, route_writes=_route_writes(route), switch_rejections=rejected)
    if variant == 'SNAPSHOT':
        return dict(facts, **_snapshot_proof(folder, permit, steps[0], meta))
    if variant == 'CONDUIT':
        return dict(facts, **_conduit_proof(folder, permit, steps[0], meta))
    if variant == 'W12':
        done = read(folder/'done.json')
        require(last <= done['at'] < meta['end_ns'], 'disarm completion outside the run')
        require(meta.get('diagnostics') == value.get('diagnostics'), 'W12 observation version differs')
        if value.get('diagnostics') == 'W12DIAG1':
            facts['observations'] = _w12_rederive(folder, permit, steps, done)
        facts['disarm_verified_at'] = done['at']
        return facts
    marker = read(folder/'stall-marker.json')
    require(marker['boot'] == permit['boot'] and marker['last_step'] == STEPS[variant]-1 and
            last <= marker['at'] < meta['end_ns'], 'fault-entry marker differs')
    require(variant == 'W3' and meta.get('diagnostics') == value['diagnostics'] == 'W3DIAG1',
            'W3 observation version differs')
    facts.update(_w3_rederive(folder, permit, steps, marker, meta))
    reentry = [d for d in denials if d['boot'] != permit['boot'] and facts['pending_at'] < d['at'] < meta['end_ns']]
    require(reentry and len({d['boot'] for d in reentry}) == 1, 'missing or ambiguous W3 re-entry refusal')
    for path in sorted(folder.glob('switch-*-denied.json')):
        denial = read(path)
        if denial['boot'] == permit['boot']:
            continue
        arrival = received[path.name[len('switch-'):-len('-denied.json')]]
        require(facts['pending_at'] < arrival['at'] <= denial['at'] < meta['end_ns'] and
                0 < arrival['guest_ms'] < 110000, 'invalid W3 re-entry timing')
    facts.update(stall_marker_at=marker['at'], reentry_refused=bool(reentry),
                 reentry_boots=sorted({d['boot'] for d in reentry}))
    return facts


def _rejections(folder, meta, key, received):
    """Re-derive the bounded diagnostics of unprocessed packets and the listener summary."""
    from mainline.s22plus_root_handoff_h0 import apt_wire as wire
    names = sorted(p.name for p in folder.glob('switch-rejected-*.json'))
    require(names == [f'switch-rejected-{i:02d}.json' for i in range(len(names))] and len(names) <= REJECT_LIMIT,
            'switch rejection records are not contiguous')
    for name in names:
        record = read(folder/name)
        size = record.get('size')
        require(set(record) in (REJECT_FIELDS, REJECT_FIELDS | {'packet'}) and record['reason'] in REJECT_REASONS and
                type(size) is int and 0 <= size <= wire.LIMIT+1 and type(record['port']) is int and
                type(record['station']) is str and type(record['at']) is int and meta['from_ns'] <= record['at'],
                'switch rejection record differs')
        if size <= wire.LIMIT:
            packet = bytes.fromhex(record['packet'])
            require(len(packet) == size and
                    _screen(folder, meta, key, packet, record['station'], record['port'])[0] == record['reason'],
                    'switch rejection reason differs')
        else:
            require('packet' not in record and record['reason'] == 'frame', 'oversized switch packet differs')
    path = folder/'listener-summary.json'
    if path.exists():
        summary = read(path)
        settled = summary['answered'] + summary['rejected'] + summary['errors'] if set(summary) == SUMMARY_FIELDS else -1
        require(set(summary) == SUMMARY_FIELDS and all(type(summary[k]) is int and summary[k] >= 0
                                                        for k in ('packets', 'answered', 'rejected', 'errors')) and
                type(summary['stopped']) is bool and type(summary['at']) is int and meta['from_ns'] <= summary['at'] and
                # A listener still inside one request at the snapshot has counted that packet only.
                (summary['packets'] == settled or not summary['stopped'] and summary['packets'] == settled + 1) and
                summary['answered'] <= len(received) <= summary['answered'] + summary['errors'] and
                summary['rejected'] >= len(names) and (summary['rejected'] == len(names) or len(names) == REJECT_LIMIT),
                'Wi-Fi listener summary differs from its records')
    return len(names)


def _session_proof(folder, meta, permit, consumed, denials, route):
    end = min(meta['end_ns'], service_end(folder))
    names = sorted(p.name for p in folder.glob('step-*.json'))
    require(names == [f'step-{i:02x}.json' for i in range(len(names))] and len(names) <= SESSION_MAX_STEPS,
            'session progress records are not contiguous')
    steps = [read(folder/name) for name in names]
    last = permit['at']
    for i, step in enumerate(steps):
        require(step['step'] == i and step['decision'] == 'CONT' and last <= step['at'] < end,
                'session progress acknowledgement differs')
        last = step['at']
    done, lost = (folder/'done.json').exists(), (folder/'session-lost.json').exists()
    require(done != lost, 'a session run ends with exactly one of disarm or loss')
    facts = dict(status=STATUS['SESSION'], variant='SESSION', permitted_boot=permit['boot'], switch_grants=1,
                 experiment_permits=1, progress_acknowledgements=[s['at'] for s in steps], denials=denials,
                 route_writes=_route_writes(route), guest_ms_at_switch=consumed['guest_ms'], service_end_ns=end)
    if done:
        value = read(folder/'done.json')
        require(last <= value['at'] < meta['end_ns'] and value['steps'] == len(steps), 'session disarm differs')
        if meta.get('panel_r4') is True:
            facts['panel_report'] = _panel_receipt(folder, permit, steps, end)
        if meta.get('idle_mode'):
            facts['idle_report'] = _idle_receipt(folder, permit, steps, value, meta['idle_mode'])
        if 'lan_seconds' in meta:
            # These are observations only. A missing or failed HTTP series
            # is never an instruction to replay, re-arm or delay recovery.
            facts['lan_observations']={k:pin(folder/k) for k in
                ('lan-intent.json','lan-result.json') if (folder/k).is_file()}
        facts.update(session_end='DISARMED', disarm_verified_at=value['at'])
        if meta.get('service_observer')=='SVO1':
            from s22plus_observed_usb import receipt
            facts['service_observer']=receipt(folder,permit,facts)
        return facts
    value = read(folder/'session-lost.json')
    require(last <= value['at'] < meta['end_ns'] and value['steps'] == len(steps), 'session loss record differs')
    reentry = [d for d in denials if d['boot'] != permit['boot'] and d['at'] > value['at']]
    facts.update(session_end='CONNECTION_LOST', lost_at=value['at'], lost_reason=value['reason'],
                 reentry_refused=bool(reentry), reentry_boots=sorted({d['boot'] for d in reentry}))
    return facts
