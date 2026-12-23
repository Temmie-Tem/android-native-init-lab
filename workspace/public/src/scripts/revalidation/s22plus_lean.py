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
"""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import threading
import time
import uuid

import consumed_candidate_registry_v1 as registry
from lean_boot import check_away
import s22plus_boot_only_f1_transport as transport
import s22plus_boot_verify as boot
import s22plus_mainline_auto_recovery_v1 as recovery
import s22plus_native_target_io_v3 as target
import s22plus_native_task_v3 as tasks
import s22plus_odin_transition_core as transition
from s22plus_early_station_v1 import load_acm
from mainline.s22plus_root_handoff_h0.m4_collect import ANDROID_RESERVE
from s22plus_native_records_v3 import (
    canonical, clock, digest, pin, private_path, publish, read, read_bytes, require, sync_dir, verify,
)

ROOT = Path(__file__).resolve().parents[5]
CONTRACT = 'docs/operations/S22PLUS_LEAN_CONTRACT.md'
SESSION = 'workspace/private/s22plus-lean-session.json'
RUNS = 'workspace/private/runs/s22plus-lean'
BOOT_SIZE = 96 << 20
ADB = Path('/usr/bin/adb')
NS = 10**9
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
    require(set(value) - {'hands_off', 'ap_sha256', 'checked_runs'} == {'device', 'target', 'scope', 'end_unix', 'attendance'},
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


def _authorize(task, grant, present=False):
    """Return how this run counts. `present` repeats the operator's own word for this run."""
    mode = grant['attendance']
    if mode == 'mixed':
        mode = 'attended' if present is True else 'unattended'
    require(set(task)-{'station', 'unattended'} == {'min_battery_pct', 'target', 'scope', 'ap', 'boot_sha256', 'acm_serial', 'return_seconds',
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


def check_empty_download(odin, folder):
    # Fixed read, without importing M2's historical task and registration chain.
    with _pin(odin, 'Download census') as exe:
        handle = target.raw.acquire_command([str(exe.path), '-l'], folder, 'predeparture-odin',
            timeout=5, stdout_maximum=8192, stderr_maximum=4096,
            executable='/proc/self/fd/'+str(exe.descriptor), pass_fds=(exe.descriptor,),
            before_spawn=lambda: transport.revalidate_pinned_path(exe))
        target.raw.require_success(handle)
        require(not target.raw.read_stdout(handle, maximum=8192)
                and not target.raw.read_stderr(handle, maximum=4096), 'unexpected Download device or diagnostic')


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
    return ports == [LANE.removeprefix('usb:')]


def _wait_download(deadline, guard, previous):
    # Avoid accumulating thousands of full-bus captures during a long
    # guest boot. This is only a wakeup hint. The measured census, lane
    # identity and strictly newer node birth remain mandatory.
    node = USB_ROOT/LANE.removeprefix('usb:')
    old = previous['snapshot']
    while clock() < deadline:
        ready = False
        try:
            if target.sysfs_field(node, 'idProduct') == '685d' and _sole_download():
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


@contextmanager
def _exclusive(folder):
    # Inherited by the transfer process. A killed Python owner must not
    # release the lane to recover() while its child is still running.
    fd = os.open(folder, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


class DispatchRefused(ValueError):
    """Only raised by the raw writer's callback before it can spawn a child."""


def _flash(folder, odin, ap, deadline, previous, guard, intent, *, original=False):
    if not original:
        target.wait_departure(previous, folder.parent, deadline_ns=min(deadline, clock()+30*NS), guard=guard)
    _wait_download(deadline, guard, previous)
    if original:
        # Keep the reserve out of reach of ACM while the handset is absent.
        (folder.parent/RESERVE).unlink(missing_ok=True)
    endpoints = folder/'endpoints'
    with transition.transaction_session(endpoints) as lease:
        def observer():
            guard()
            return transition.measured_usbfs_observer(endpoints)

        options = dict(lease=lease, endpoint_observer_factory=observer, monotonic=lambda: clock()/NS)
        found = transition.wait_for_single_live_endpoint(odin.path, endpoints,
            timeout_sec=(deadline-clock())/NS, poll_sec=max(1, (deadline-clock())/(3000*NS)),
            allow_empty_census_departure=True, **options)
        ticket = found.ticket
        require(ticket and not found.timed_out, 'Download timeout')
        identity = target.download_identity(ticket.device)
        require(recovery.after_original_generation(previous['snapshot'], ticket), 'stale Download endpoint')

        def launch():
            transition.revalidate_endpoint_ticket(odin.path, endpoints, ticket,
                sequence=found.next_sequence, timeout_sec=10, **options)
            require(target.download_identity(ticket.device) == identity, 'Download identity changed')
            guard()
            require(clock() < deadline, 'late Download')
            current = target.usb_snapshot(LANE, folder)
            require(current['snapshot']['path'] == ticket.device and current['identity'] == ticket.device_identity,
                    'different Download generation')
            publish(folder/'intent.json', current)
            try:
                transport.revalidate_pinned_path(ap)
                transport.revalidate_pinned_path(odin)
                require(_sole_download() and target.download_identity(ticket.device) == identity,
                        'Download changed at dispatch')
                latest = target.usb_snapshot(LANE, folder)
                require(latest['identity'] == current['identity'] and latest['snapshot']['path'] == ticket.device,
                        'Download generation changed at dispatch')
                guard()
                require(clock() < deadline, 'late dispatch')
                intent(current)
            except Exception as exc:
                raise DispatchRefused('stopped before transfer') from exc

        # Both pinned APs were decoded before departure. Use the fixed BOOT
        # command with the raw producer's *last* hook, after opening streams.
        command = transport.build_odin_boot_only_command(odin.path, ap.path, ticket.device)
        with _exclusive(folder.parent) as fd:
            handle = target.raw.acquire_command(command, folder, 'odin', timeout=transport.ODIN_TIMEOUT_SECONDS,
                stdout_maximum=8 << 20, stderr_maximum=8 << 20, pass_fds=(fd,), before_spawn=launch)
        target.transfer_completed(handle)


def run(task_path, grant_path, *, present=False):
    """One call, no grant issuance, automatic retry or legacy task preparation."""
    _selected()
    grant_path = Path(grant_path)
    grant = _grant(grant_path)
    task = load_task(task_path)

    def authorized():
        _selected()
        require(_grant(grant_path) == grant and clock() < end and time.time() < grant['end_unix'],
                'expired or withdrawn session')

    with registry.target_session_lease(ROOT):
        registry.require_no_f1_owner(ROOT)
        attendance = _authorize(task, grant, present)
        end = clock() + int((grant['end_unix'] - time.time()) * NS)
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
            start = client.health()
            check_empty_download(odin.receipt(), folder/'d0')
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
                require(clock()+needed <= end and time.time()+needed/NS <= grant['end_unix'],
                        'insufficient recovery time')

            budget(105)
            # Keep actual blocks on the journal filesystem for restoration,
            # even if observations or an unrelated writer consume free space.
            try:
                with (folder/RESERVE).open('xb') as space:
                    os.posix_fallocate(space.fileno(), 0, 64 << 20)
                    os.fsync(space.fileno())
                sync_dir(folder)
                return _cycle(task, folder, lane, client, start, collect, odin, original, safe,
                              budget, station, authorized, attendance)
            finally:
                if not (ROOT/registry.F1_OWNER).exists():
                    (folder/RESERVE).unlink(missing_ok=True)


def _cycle(task, folder, lane, client, start, collect, odin, original, safe, budget, station, authorized, attendance):
    previous = binding = launched = None
    stop = threading.Event()
    result = dict(target=task['target'], scope=task['scope'], ap_sha256=task['ap']['sha256'],
                  attendance=attendance, candidate='NOT_SENT', status='RECOVERY_FAILED')

    def departure():
        nonlocal previous, binding
        before = target.usb_snapshot(LANE, folder)
        binding = publish(folder/'download.json', dict(before=before, lane=lane, android=client.android,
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
            handle = target.raw.acquire_command([str(tool.path), '-s', client.target['serial'], 'reboot', 'download'],
                client.directory, 'download', timeout=15, stdout_maximum=16384, stderr_maximum=16384,
                before_spawn=departure, pass_fds=(fd,))
            target.raw.require_success(handle)
        with _pin(task['ap'], 'candidate') as ap:
            _flash(folder/'candidate', odin, ap, clock()+90*NS, previous, lambda: budget(0), intent)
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
        authorized()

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
        if already_home:
            (folder/RESERVE).unlink(missing_ok=True)
        else:
            _flash(folder/'restore', odin, original, deadline, previous, owned, restoring, original=True)
        _health(folder/'final', client.tool, task['target'], client.android,
                None if already_home else start['boot_id_sha256'], odin, owned)
        result['status'] = 'ANDROID_CLOSED_HEALTHY'
    except (Exception, KeyboardInterrupt) as exc:
        result['recovery_error'] = type(exc).__name__
    finally:
        stop.set()
    # An armed finish alone is provisional. Never put its timing check
    # on the recovery path or treat a delayed second boot as a clean end.
    if result.get('station') == 'AWAITING_DOWNLOAD':
        result['station'] = 'NO_PROOF'
        if result['status'] == 'ANDROID_CLOSED_HEALTHY':
            try:
                result['armed_finish'] = station.confirm_download(restored_endpoint)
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
                evidence=str(folder.relative_to(ROOT)))


def _health(folder, adb, device, android, start, odin, guard):
    final = target.MainlineReturnAndroid(adb, device, android, folder, guard=guard)
    final.wait_ready(deadline_ns=clock()+180*NS)
    boot_id = final.health()['boot_id_sha256']
    require(start is None or boot_id != start, 'unchanged Android boot')
    check_empty_download(odin.receipt(), folder)


def _local_rejection(attempt, ap):
    try:
        raw = target.raw.load_handle(attempt/'odin.capture.json')
        if raw.timed_out or raw.output_exceeded or target.raw.read_stderr(raw, maximum=8 << 20):
            return False
        out = target.raw.read_stdout(raw, maximum=8 << 20)
        if raw.producer_error_type == DispatchRefused.__name__:
            return raw.returncode is None and not out
        return (raw.returncode == 1 and raw.producer_error_type is None
                and out == b'Reboot into normal mode\nFail parse '+os.fsencode(ap['path'])+b'\n')
    except (OSError, ValueError, target.raw.RawCaptureError):
        return False


def _unused_restore(folder, ap):
    """Only a complete local parse rejection proves a launched tool never started a session."""
    for base in (folder, *(p for p in folder.iterdir() if p.name.startswith('recover-'))):
        attempt = base/'restore'
        try:
            names = {p.name for p in attempt.iterdir()}
        except FileNotFoundError:
            continue
        # The raw writer opens streams before the no-replace intent. No
        # subprocess can have started if publication never happened.
        if 'intent.json' not in names:
            if any((attempt/n).stat().st_size for n in names & {'odin.stdout.bin', 'odin.stderr.bin',
                                                                   'stdout.bin', 'stderr.bin'}):
                return False
            continue
        if not _local_rejection(attempt, ap):
            return False
    return True


def recover():
    """Explicit continuation of the one pending lean owner. No grant, candidate or LAN dependency."""
    _selected()
    with registry.target_session_lease(ROOT):
        owner = read(ROOT/registry.F1_OWNER)
        folder = private_path(ROOT, Path(owner['run_dir']))
        require(folder.parent == ROOT/RUNS, 'not a lean owner')
        saved = read(folder/'download.json')
        binding = digest(canonical(saved))
        registry.require_f1_owner(ROOT, folder, binding)
        require(saved['target']['topology'] == LANE, 'wrong recovery lane')
        # The shared lease excludes other Python owners. Check orphaned
        # children from both the first call and interrupted recoveries.
        for base in (folder, *folder.glob('recover-*')):
            with _exclusive(base):
                pass
        (folder/RESERVE).unlink(missing_ok=True)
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
                           guard, lambda _: None, original=True)
            # A crash anywhere after restore intent leaves only a fresh read of Android health.
            never_left = unused and not restore and not intent.exists()
            _health(attempt/'final', saved['adb'], saved['target'], android,
                    None if never_left else saved['start'], odin, guard)
            result = dict(status='ANDROID_CLOSED_HEALTHY', restored=restore,
                          attendance=saved.get('attendance', 'unknown'), evidence=str(attempt.relative_to(ROOT)))
            publish(attempt/'result.json', result)
            registry.retire_f1_owner(ROOT, folder, binding)
            return result
