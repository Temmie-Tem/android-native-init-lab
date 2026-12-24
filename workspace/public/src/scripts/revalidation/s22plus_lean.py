"""Inactive FYG8 RAM boot trial. Independent ACM, optional BV21 station.

run(task_path, grant_path) reads private JSON. The task supplies target (V3
serial/topology), scope, ap (path/size/sha256), boot_sha256, acm_serial,
return_seconds, min_battery_pct and retained V3 recovery_evidence. Optional
station is a path/size/sha256 reference to the BV21 delivery. A repeat may
reference this data through the digest of a retained closed task.
The operator alone supplies
workspace/private/s22plus-lean-session.json with device (target.TARGET),
target, scope, end_unix (seconds), attendance (attended, unattended or mixed:
attended only when run is called with present=True) and hands_off
(paths of physical results the operator confirms needed no intervention).
Optional storage consent narrows one session. The caller must verify the
sealed writer, actual on-phone limits, prior evidence and storage stops.
"""
import os
from pathlib import Path
import threading
import time
import uuid

import consumed_candidate_registry_v1 as registry
import lean_boot
from lean_boot import _exclusive, _local_rejection, _unused_restore, check_away
import s22plus_boot_only_f1_transport as transport
import s22plus_boot_verify as boot
import s22plus_native_target_io_v3 as target
import s22plus_native_task_v3 as tasks
from s22plus_early_station_v1 import load_acm
from mainline.s22plus_root_handoff_h0.m4_collect import ANDROID_RESERVE
from s22plus_native_records_v3 import (
    SessionError, canonical, clock, digest, pin, private_path, publish, read, read_bytes, require, sync_dir, verify,
)

ROOT = Path(__file__).resolve().parents[5]
CONTRACT = 'docs/operations/S22PLUS_LEAN_CONTRACT.md'
SESSION = 'workspace/private/s22plus-lean-session.json'
RUNS = lean_boot.S22
BOOT_SIZE = 96 << 20
ADB = Path('/usr/bin/adb')
NS = 10**9
SETTLE = 10*NS
LANE = target.lane.SOURCE_TOPOLOGY
USB_ROOT = Path('/sys/bus/usb/devices')
RESERVE = 'restore.space'


def _selected():
    text = read_bytes(ROOT/'AGENTS.md').decode()
    table = text.split('\n## Binding Target Registry\n')
    require(len(table) == 2, 'missing or ambiguous registry')
    section = table[1].split('\n## ', 1)[0].strip().split('\n\n', 1)[0]
    header = '| Target | Current state | Binding target contract | Live process |\n| --- | --- | --- | --- |'
    require(section.startswith(header+'\n') and all(r.startswith('| ') for r in section.splitlines()),
            'expected active target table')
    rows = [r for r in section.splitlines() if 'Galaxy S22+' in r or 'SM-S906N' in r]
    require(rows == ['| Samsung Galaxy S22+ FYG8 (`SM-S906N` / `g0q` / `S906NKSS7FYG8`) '
                     f'| [GOAL.md](GOAL.md) | [S22+ lean contract]({CONTRACT}) '
                     '| [Lean runner](workspace/public/src/scripts/revalidation/s22plus_lean.py) |']
            and read_bytes(ROOT/CONTRACT).startswith(b'# S22+ lean contract\n'),
            'lean contract is not selected')


def _grant(path):
    require(private_path(ROOT, path) == ROOT/SESSION and not path.stat().st_mode & 0o077,
            'expected private operator session')
    value = read(path)
    require(set(value) - {'hands_off', 'ap_sha256', 'checked_runs', 'storage'} == {'device', 'target', 'scope', 'end_unix', 'attendance'},
            'unexpected session fields')
    return value


def load_task(path):
    """Resolve immutable BV21 inputs only. No old control, grant or result is reused."""
    task = read(private_path(ROOT, Path(path)))
    if 'repeat_from' not in task:
        return task
    require(set(task)-{'unattended'} == {'repeat_from', 'scope', 'min_battery_pct', 'return_seconds',
                          'ap_sha256', 'boot_sha256', 'delivery_sha256'}, 'unexpected repeat fields')
    source = task['repeat_from']
    closed = private_path(ROOT, ROOT/source['path'])
    require(closed.name == 'closed.json' and pin(closed)['sha256'] == source['sha256'],
            'wrong retained closure')
    prior = read(closed)
    require(prior['terminal_state'] == 'ANDROID_CLOSED_HEALTHY'
            and prior['task'] == pin(closed.with_name('task.json')), 'wrong retained task')
    old = read(verify(prior['task']))
    delivery = old['N']['qualification']
    private_path(ROOT, Path(delivery['path']))
    require(delivery['sha256'] == task['delivery_sha256'], 'wrong retained delivery')
    value = read(verify(delivery))
    require(value['ap'] == old['N']['ap'] and value['ap']['sha256'] == task['ap_sha256']
            and value['boot']['sha256'] == task['boot_sha256'], 'wrong retained image')
    return dict(target=old['target'], recovery_evidence=old['recovery_evidence'], station=delivery,
                ap=value['ap'], acm_serial=value['network']['serial'], boot_sha256=task['boot_sha256'],
                **{k: task[k] for k in ('scope', 'min_battery_pct', 'return_seconds', 'unattended') if k in task})


def _storage(task, grant, mode):
    """Compare the declared image limits with explicit operator consent only."""
    consent, image = grant.get('storage'), task.get('storage')
    fields = {'scope', 'blocks', 'flushes'}
    for name, value, keys in (('grant', consent, fields | {'end_unix', 'away'}), ('task', image, fields)):
        require(type(value) is dict and set(value) == keys,
                f'check=storage_{name} value={"missing" if value is None else "invalid"} limit={sorted(keys)}')
    require(isinstance(consent['scope'], str) and consent['scope'].strip() and image['scope'] == consent['scope'],
            'check=storage_scope value=mismatch limit=exact_nonblank')
    away = consent['away']
    require(type(away) is bool and (mode == 'attended' or away),
            f'check=storage_away value={away if type(away) is bool else type(away).__name__} '
            f'limit={"boolean" if mode == "attended" else "true"}')
    for key, actual, limit in (('blocks', image['blocks'], consent['blocks']),
                               ('flushes', image['flushes'], consent['flushes']),
                               ('end_unix', consent['end_unix'], grant['end_unix'])):
        require(type(limit) is int and limit > 0 and type(actual) is int and 0 < actual <= limit,
                f'check=storage_{key} value={actual if type(actual) is int else type(actual).__name__} '
                f'limit=1..{limit if type(limit) is int else type(limit).__name__}')
    now = time.time()
    require(now < consent['end_unix'], f"check=storage_expiry value={now} limit=<{consent['end_unix']}")


def _authorize(task, grant, present=False):
    """Return how this run counts. `present` repeats the operator's own word for this run."""
    mode = grant['attendance']
    if mode == 'mixed':
        mode = 'attended' if present is True else 'unattended'
    if 'storage' in grant or 'storage' in task:
        _storage(task, grant, mode)
    require(set(task)-{'station', 'unattended', 'storage'} == {'min_battery_pct', 'target', 'scope', 'ap', 'boot_sha256', 'acm_serial', 'return_seconds',
                          'recovery_evidence'}, 'unexpected task fields')
    require(grant['device'] == target.TARGET and grant['target'] == task['target']
            and set(task['target']) == {'serial', 'topology'} and task['target']['topology'] == LANE
            and mode in ('attended', 'unattended')
            and isinstance(task['scope'], str) and task['scope'].strip()
            and ('ap_sha256' not in grant or grant['ap_sha256'] == task['ap']['sha256'])
            and grant['scope'] == task['scope'], 'device, scope or attendance mismatch')
    require(type(grant['end_unix']) is int and time.time() < grant['end_unix'], 'expired session')
    require(type(task['return_seconds']) is int and 0 < task['return_seconds'] <= 72*3600+3300
            and type(task['min_battery_pct']) is int and 1 <= task['min_battery_pct'] <= 100
            and isinstance(task['acm_serial'], str) and task['acm_serial'].strip(),
            'missing independent diagnostic or invalid return window')
    if mode == 'unattended':
        check_away(ROOT/RUNS, grant)
        proved = False
        for path in grant.get('hands_off', []):
            path = private_path(ROOT, Path(path))
            require(path.parent.parent == ROOT/RUNS and path.name == 'result.json',
                    'expected handset result')
            result = read(path)
            if (result.get('attendance') == 'attended'
                    and result['status'] == 'ANDROID_CLOSED_HEALTHY' and result['candidate'] == 'TRANSFERRED'
                    and result['target'] == task['target'] and result['scope'] == task['scope']):
                if result['ap_sha256'] == task['ap']['sha256']:
                    return mode
                proved = True
        # Another image needs the proved return and a stated reason why its
        # return path is the same. The contract lists what may never use this.
        reason = task.get('unattended')
        require(grant['attendance'] == 'mixed' and proved and isinstance(reason, str) and reason.strip(),
                'no demonstrated automatic return for this image')
    return mode


def _pin(item, label):
    return transport.pin_regular_file(Path(item['path']), label=label,
        expected_size=item['size'], expected_sha256=item['sha256'])


def _check_boot(ap, expected, *, original=False):
    # This Odin computes the trailer offset from the basename. The parser
    # below requires the 41-byte trailer ending in "  AP.tar\n".
    require(ap.path.name == 'AP.tar.md5', 'invalid AP name')
    payload = transport.read_boot_only_member(ap, label='BOOT', require_deterministic_metadata=not original)
    image = boot.decompress_lz4_stream_python(payload, expected_size=BOOT_SIZE, maximum=BOOT_SIZE)
    require(digest(image) == expected, 'BOOT digest mismatch')
    transport.revalidate_pinned_path(ap)
    return dict(name=transport.BOOT_MEMBER, size=len(payload), sha256=digest(payload))


def _battery(client, start, minimum):
    command = "cat /proc/sys/kernel/random/boot_id /sys/class/power_supply/battery/capacity"
    raw = client.command(['-s', client.target['serial'], 'shell', 'su -c "'+command+'"'],
                         'battery', timeout=10)
    boot_id, level = target.raw.decode_success_stdout(raw, maximum=128).splitlines()
    require(digest(boot_id.encode()) == start['boot_id_sha256'] and level.isascii() and level.isdigit()
            and minimum <= int(level) <= 100, 'battery recovery reserve not established')


def _sole_download():
    """Reject a second Samsung even if it arrived after Odin's census."""
    ports = [p.name for p in USB_ROOT.glob('*-*') if ':' not in p.name
             and target.sysfs_field(p, 'idVendor', optional=True) == '04e8'
             and target.sysfs_field(p, 'idProduct', optional=True) == '685d']
    from s20plus_g986n_connector_acm import Connector, port_digest
    peer = Connector.bind(port_digest('2-2'), USB_ROOT, Path('/sys/class/typec'))
    return ports == [LANE.removeprefix('usb:')] and peer.superspeed.vacant() and peer.usb2.vacant()


def _wait_download(deadline, guard, previous):
    # Wakeup only. The bound census and strictly newer birth are mandatory.
    node = USB_ROOT/LANE.removeprefix('usb:')
    old = previous['snapshot']
    while clock() < deadline:
        ready = False
        try:
            if target.sysfs_field(node, 'idProduct') == '685d' and target.sysfs_field(node, 'idVendor') == '04e8':
                # The previous Download may still be disconnecting. Do
                # not consume the wait on it, even after a lost result.
                bus, dev = (int(target.sysfs_field(node, k)) for k in ('busnum', 'devnum'))
                path = f'/dev/bus/usb/{bus:03d}/{dev:03d}'
                ready = path != old['path'] or os.stat(path, follow_symlinks=False).st_ino != old['st_ino']
        except FileNotFoundError:
            pass
        if ready:
            guard()
            return
        time.sleep(min(1, max(0, (deadline-clock())/NS)))
    raise TimeoutError('Download did not arrive on the bound port')


def _settled(folder, previous, guard, deadline):
    """Two equal reads of the new node. Udev changes its owner and mode just
    after arrival, which a single read reports as a changed endpoint. Only
    these reads are repeated, never a transfer."""
    limit = min(deadline, clock()+SETTLE)
    seen = None
    while True:
        guard()
        try:
            current = target.usb_snapshot(LANE, folder)
            node = current['snapshot']
            found = node, current['identity'], target.download_identity(node['path'])
            require(node['birth_time_ns'] > previous['snapshot']['birth_time_ns'], 'stale Download endpoint')
            if found == seen:
                return current, found[2]
            seen = found
        except (OSError, ValueError, target.usbfs.UsbfsIdentityError):
            seen = None
            if clock() >= limit:
                raise
        require(clock() < limit, 'Download endpoint did not settle')
        time.sleep(min(0.25, max(0, limit-clock())/NS))


def _android_present(device):
    # Android exposes its serial. Download does not.
    node = USB_ROOT/LANE.removeprefix('usb:')
    return target.sysfs_field(node, 'serial', optional=True) == device['serial']


def _still_home(device, previous, folder, guard):
    if not _android_present(device):
        return False
    # An accepted reboot can leave the old Android visible for a few
    # seconds. Give departure its normal window before choosing health.
    try:
        target.wait_departure(previous, folder, deadline_ns=clock()+30*NS, guard=guard)
    except TimeoutError:
        pass
    return _android_present(device)


def _flash(folder, odin, ap, deadline, previous, guard, intent, locks, *, original=False, legacy=False, writer=None):
    if not original:
        target.wait_departure(previous, folder.parent, deadline_ns=min(deadline, clock()+30*NS), guard=guard)
    _wait_download(deadline, guard, previous)
    if original:
        lean_boot.spend(folder.parent, 56)
    folder.mkdir(mode=0o700, exist_ok=writer is not None)
    current, identity = _settled(folder, previous, guard, deadline)
    node = current['snapshot']
    device = node['path']

    def check():
        guard()
        latest = target.usb_snapshot(LANE, folder)
        require(latest['identity'] == current['identity'] and latest['snapshot']['path'] == device
                and target.download_identity(device) == identity, 'Download changed at dispatch')
        transport.revalidate_pinned_path(ap)
        transport.revalidate_pinned_path(odin)
        require(not legacy or _sole_download(), 'ambiguous legacy restore')
        require(clock() < deadline, 'late dispatch')
        return latest

    with _exclusive(folder.parent) as fd:
        lean_boot.send(transport, folder, odin, ap, device, node['st_ino'], (fd, *locks),
                       check, publish, legacy=legacy, writer=writer, commit=intent)
    handle = target.raw.load_handle(folder/'odin.capture.json')
    target.transfer_completed(handle)
    prefix = lean_boot.MARKER+b'Reboot into normal mode\nCheck file : '+os.fsencode(ap.path)+b'\n'+os.fsencode(device)+b'\n'
    require(target.raw.read_stdout(handle, maximum=8 << 20).startswith(prefix), 'wrong AP or Download transcript')


def run(task_path, grant_path, *, present=False):
    """One call, no grant issuance, automatic retry or legacy task preparation."""
    _selected()
    grant_path = Path(grant_path)
    grant = _grant(grant_path)
    task = load_task(task_path)

    def authorized():
        _selected()
        current = _grant(grant_path)
        if 'storage' in grant:
            require(canonical(current) == canonical(grant),
                    'check=storage_consent value=changed limit=unchanged')
            remaining = min(end - clock(), (expiry - time.time()) * NS)
            require(remaining > 0, f'check=storage_remaining_ns value={remaining} limit=>0')
        else:
            require(current == grant and clock() < end and time.time() < expiry,
                    'expired or withdrawn session')

    with lean_boot.session(ROOT, RUNS) as locks:
        registry.require_no_f1_owner(ROOT)
        lean_boot.admit(ROOT, RUNS)
        attendance = _authorize(task, grant, present)
        expiry = grant.get('storage', grant)['end_unix']
        end = clock() + int((expiry - time.time()) * NS)
        profile = read(ROOT/tasks.PROFILE)
        rollback = profile['rollback']['ap'].copy()
        rollback['path'] = str(private_path(ROOT, ROOT/rollback['path']))
        private_path(ROOT, Path(task['ap']['path']))
        with _pin(rollback, 'original') as original, _pin(profile['transport']['odin'], 'Odin') as odin:
            health = profile['start_health']
            android = dict(ap=rollback,
                member=_check_boot(original, health['boot_sha256'], original=True),
                partition_sha256=dict(boot=health['boot_sha256'], **health['supporting_partition_sha256']))
            private_path(ROOT, Path(task['recovery_evidence']['path']))
            tasks.validate_recovery(task['recovery_evidence'], task['target'], android)
            with _pin(task['ap'], 'candidate') as candidate:
                _check_boot(candidate, task['boot_sha256'])
            adb = pin(ADB.resolve(strict=True), maximum=32 << 20)
            collect = load_acm().diagnostic
            authorized()
            folder = private_path(ROOT, ROOT/RUNS/uuid.uuid4().hex, exists=False)
            for directory in (folder.parent.parent, folder.parent, (ROOT/registry.F1_OWNER).parent, folder):
                directory.mkdir(mode=0o700, exist_ok=directory != folder)
                sync_dir(directory.parent)
            publish(folder/'task.json', task)
            station = None
            if 'station' in task:
                from s22plus_lean_station import Station
                station = Station(ROOT, task, folder)
            lane = target.lane.capture_binding(LANE)

            def safe():
                transport.revalidate_pinned_path(original)
                transport.revalidate_pinned_path(odin)
                target.lane.revalidate_binding(lane, source_topology=LANE)

            def admit():
                safe()
                if station:
                    station.check()
                authorized()

            client = target.Android(adb, task['target'], android, folder/'d0', guard=admit)
            client.target_inventory_only = True
            start = client.health()
            lean_boot.census(lean_boot.view(odin), folder/'d0', admit, (*locks, odin.descriptor))
            if station:
                station.preflight()
            props = client.session_properties()
            require(target.session_precondition(props) and props['battery_temp_decic'] < 450,
                    'unsafe battery temperature or debug mode')
            _battery(client, start, task['min_battery_pct'])
            reserve = ANDROID_RESERVE + (task['return_seconds'] + int(transport.ODIN_TIMEOUT_SECONDS))*NS

            def budget(seconds):
                admit()
                needed = reserve+seconds*NS
                if 'storage' in grant:
                    remaining = min(end - clock(), (expiry - time.time()) * NS)
                    require(remaining >= needed,
                            f'insufficient recovery time check=storage_reserve_ns value={remaining} limit=>={needed}')
                else:
                    require(clock()+needed <= end and time.time()+needed/NS <= expiry,
                            'insufficient recovery time')

            budget(105)
            try:
                lean_boot.storage(folder, ROOT/registry.F1_OWNER)
                with lean_boot.restore_streams(folder) as writer:
                    sync_dir(folder)
                    return _cycle(task, folder, lane, client, start, collect, odin, original, safe,
                                  budget, station, authorized, attendance, locks, writer)
            finally:
                if not (ROOT/registry.F1_OWNER).exists():
                    (folder/RESERVE).unlink(missing_ok=True)


def _cycle(task, folder, lane, client, start, collect, odin, original, safe, budget, station, authorized, attendance, locks, writer):
    previous = binding = launched = None
    stop = threading.Event()
    result = dict(target=task['target'], scope=task['scope'], ap_sha256=task['ap']['sha256'],
                  attendance=attendance, candidate='NOT_SENT', status='RECOVERY_FAILED')

    def departure():
        nonlocal previous, binding
        before = target.usb_snapshot(LANE, folder)
        binding = publish(folder/'download.json', dict(isolation=lean_boot.FORMAT,
            before=before, lane=lane, android=client.android,
            adb=client.tool, odin=odin.receipt(), target=client.target, start=start['boot_id_sha256'],
            candidate_ap=task['ap'], return_seconds=task['return_seconds'], attendance=attendance))['sha256']
        budget(105)
        # Atomic no-replace publication avoids a torn shared owner on ENOSPC.
        publish(ROOT/registry.F1_OWNER, registry._f1_owner_value(folder, binding))
        registry.require_f1_owner(ROOT, folder, binding)
        try:
            require(_android_present(client.target)
                    and target.usb_snapshot(LANE, folder)['identity'] == before['identity'],
                    'Android moved before Download')
            budget(105)
        except (Exception, KeyboardInterrupt):
            # Still inside before_spawn. No control was submitted.
            registry.retire_f1_owner(ROOT, folder, binding)
            raise
        previous = before

    def intent(generation):
        nonlocal previous, launched
        registry.require_f1_owner(ROOT, folder, binding)
        authorized()
        launched = clock()
        previous = generation
        result['candidate'] = 'UNCERTAIN'

    def owned():
        registry.require_f1_owner(ROOT, folder, binding)
        safe()

    try:
        with _exclusive(folder) as fd, _pin(client.tool, 'ADB') as tool:
            handle = target.raw.acquire_command(
                lean_boot.reboot(tool.descriptor, client.target['serial'], (fd, *locks)),
                client.directory, 'download', timeout=15, stdout_maximum=16384, stderr_maximum=16384,
                before_spawn=departure, pass_fds=(fd, *locks, tool.descriptor))
            target.raw.require_success(handle)
        with _pin(task['ap'], 'candidate') as ap:
            _flash(folder/'candidate', odin, ap, clock()+90*NS, previous, lambda: budget(0), intent, locks)
            result['candidate'] = 'TRANSFERRED'
    except (Exception, KeyboardInterrupt) as exc:
        if previous is None:
            raise
        result['experiment_error'] = type(exc).__name__
        if launched is not None and _local_rejection(folder/'candidate', task['ap']):
            previous = read(folder/'download.json')['before']
            result['candidate'] = 'NOT_SENT'

    # A failed observer cannot cancel the reserved return.
    deadline = clock() + task['return_seconds']*NS
    worker = None
    try:
        worker = threading.Thread(target=collect, daemon=True, args=(folder/'acm',
            target.lane.CANDIDATE_TOPOLOGY.removeprefix('usb:'), task['acm_serial'], deadline/NS, stop))
        worker.start()
    except (Exception, KeyboardInterrupt) as exc:
        result['observer_error'] = type(exc).__name__

    def station_guard():
        owned()
        try:
            authorized()
        except OSError as exc:
            # The observer retries socket errors. Lost authority must end observation.
            raise SessionError('station authorization unavailable') from exc

    restored_endpoint = None

    def restoring(current):
        nonlocal restored_endpoint
        restored_endpoint = current
        stop.set()

    if station and result['candidate'] == 'TRANSFERRED':
        try:
            result['station'] = station.collect(launched, deadline, station_guard)
        except (Exception, KeyboardInterrupt) as exc:
            result.update(station='NO_PROOF', station_error=type(exc).__name__)
    try:
        require(result.get('station') != 'THERMAL_STOP', 'make hardware safe before recovery')
        already_home = launched is None and _still_home(task['target'], previous, folder, owned)
        if not already_home:
            _flash(folder/'restore', odin, original, deadline, previous, owned, restoring, locks, original=True, writer=writer)
        (folder/RESERVE).unlink(missing_ok=True)
        _health(folder/'final', client.tool, task['target'], client.android,
                None if already_home else start['boot_id_sha256'], owned)
        result['status'] = 'ANDROID_CLOSED_HEALTHY'
    except (Exception, KeyboardInterrupt) as exc:
        result['recovery_error'] = type(exc).__name__
    finally:
        stop.set()
    six = getattr(station, 'server5', False)
    if six:
        result['degraded'] = station.degraded
        if result.get('station') == 'NO_PROOF':
            result['station'] = 'NO_PROOF_6H'
    # An armed finish alone is provisional. Never put its timing check
    # on the recovery path or treat a delayed second boot as a clean end.
    if result.get('station') == 'AWAITING_DOWNLOAD':
        result['station'] = 'NO_PROOF_6H' if six else 'NO_PROOF'
        if result['status'] == 'ANDROID_CLOSED_HEALTHY':
            try:
                result['armed_finish'] = station.confirm_download(restored_endpoint)
                if six:
                    result['station'] = 'DEGRADED_6H' if station.degraded else 'HEALTHY_6H'
                else:
                    result['station'] = 'HEALTHY_30M'
            except (Exception, KeyboardInterrupt) as exc:
                result['station_error'] = type(exc).__name__
    try:
        if worker is not None:
            worker.join(timeout=1)
        result['diagnostic'] = read(folder/'acm/result.json')['status']
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        result['diagnostic'] = 'UNKNOWN'
    publish(folder/'result.json', result)
    if result['status'] == 'ANDROID_CLOSED_HEALTHY':
        registry.retire_f1_owner(ROOT, folder, binding)
    return dict(status=result['status'], attendance=attendance, candidate=result['candidate'], diagnostic=result['diagnostic'],
                station=result.get('station'),
                evidence=str(folder.relative_to(ROOT)), **({'degraded': station.degraded} if six else {}))


def _health(folder, adb, device, android, start, guard):
    final = target.MainlineReturnAndroid(adb, device, android, folder, guard=guard)
    final.wait_ready(deadline_ns=clock()+180*NS)
    final.target_inventory_only = True
    before = target.usb_snapshot(LANE, folder)
    boot_id = final.health()['boot_id_sha256']
    require(start is None or boot_id != start, 'unchanged Android boot')
    guard()
    require(_android_present(device) and target.usb_snapshot(LANE, folder)['identity'] == before['identity'],
            'Android departed')


def recover(*, legacy=False):
    """Explicit continuation of the one pending lean owner. No grant, candidate or LAN dependency."""
    _selected()
    with lean_boot.session(ROOT, RUNS, legacy=legacy) as locks:
        owner = read(ROOT/registry.F1_OWNER)
        folder = private_path(ROOT, Path(owner['run_dir']))
        require(folder.parent == ROOT/RUNS, 'not a lean owner')
        saved = read(folder/'download.json')
        binding = digest(canonical(saved))
        registry.require_f1_owner(ROOT, folder, binding)
        require(legacy or saved.get('isolation') == lean_boot.FORMAT, 'old owner requires exclusive recovery')
        require(saved['target']['topology'] == LANE, 'wrong recovery lane')
        # The phone lease excludes other owners of this phone. Check orphaned
        # children from both the first call and interrupted recoveries.
        for base in (folder, *folder.glob('recover-*')):
            with _exclusive(base):
                pass
        lean_boot.spend(folder, 60)
        attempt = folder/('recover-'+uuid.uuid4().hex)
        attempt.mkdir(mode=0o700)
        sync_dir(folder)
        android = saved['android']
        with _pin(saved['odin'], 'Odin') as odin:
            def guard():
                registry.require_f1_owner(ROOT, folder, binding)
                target.lane.revalidate_binding(saved['lane'], source_topology=LANE)
                transport.revalidate_pinned_path(odin)

            guard()
            unused = _unused_restore(folder, android['ap'])
            intent = folder/'candidate/intent.json'
            home = unused and (_android_present(saved['target']) if intent.exists() else
                               _still_home(saved['target'], saved['before'], attempt, guard))
            restore = unused and not home
            if restore:
                previous = saved['before']
                if intent.exists() and not _local_rejection(folder/'candidate', saved['candidate_ap']):
                    previous = read(intent)
                with _pin(android['ap'], 'original') as original:
                    require(_check_boot(original, android['partition_sha256']['boot'], original=True)
                            == android['member'], 'changed original BOOT')
                    _flash(attempt/'restore', odin, original, clock()+max(120, saved['return_seconds'])*NS, previous,
                           guard, lambda _: None, locks, original=True, legacy=legacy)
            # A crash anywhere after restore intent leaves only a fresh read of Android health.
            never_left = unused and not restore and not intent.exists()
            _health(attempt/'final', saved['adb'], saved['target'], android,
                    None if never_left else saved['start'], guard)
            (folder/RESERVE).unlink(missing_ok=True)
            result = dict(status='ANDROID_CLOSED_HEALTHY', restored=restore,
                          attendance=saved.get('attendance', 'unknown'), evidence=str(attempt.relative_to(ROOT)))
            publish(attempt/'result.json', result)
            registry.retire_f1_owner(ROOT, folder, binding)
            return result
