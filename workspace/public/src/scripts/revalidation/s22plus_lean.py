"""Inactive FYG8 RAM boot trial. Independent ACM, optional BV21 station.

run(task_path, grant_path) reads private JSON. The task supplies target (V3
serial/topology), scope, ap (path/size/sha256), boot_sha256, acm_serial,
return_seconds, min_battery_pct and retained V3 recovery_evidence. Optional
station is a path/size/sha256 reference to the BV21 delivery. The operator alone supplies
workspace/private/s22plus-lean-session.json with device (target.TARGET),
target, scope, end_unix (seconds), attendance and, if unattended, hands_off
(paths of physical results the operator confirms needed no intervention).
"""
from pathlib import Path
import threading
import time
import uuid

import consumed_candidate_registry_v1 as registry
import s22plus_boot_only_f1_transport as transport
import s22plus_boot_verify as boot
import s22plus_mainline_auto_recovery_v1 as recovery
import s22plus_native_target_io_v3 as target
import s22plus_native_task_v3 as tasks
import s22plus_odin_transition_core as transition
from s22plus_early_station_v1 import load_acm
from mainline.s22plus_root_handoff_h0.m4_collect import ANDROID_RESERVE
from s22plus_native_records_v3 import (
    canonical, clock, digest, pin, private_path, publish, read, read_bytes, require, sync_dir,
)

ROOT = Path(__file__).resolve().parents[5]
CONTRACT = 'docs/operations/S22PLUS_LEAN_CONTRACT.md'
SESSION = 'workspace/private/s22plus-lean-session.json'
RUNS = 'workspace/private/runs/s22plus-lean'
BOOT_SIZE = 96 << 20
ADB = Path('/usr/bin/adb')
NS = 10**9
LANE = target.lane.SOURCE_TOPOLOGY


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
    return read(path)


def _authorize(task, grant):
    mode = grant['attendance']
    require(set(task)-{'station'} == {'min_battery_pct', 'target', 'scope', 'ap', 'boot_sha256', 'acm_serial', 'return_seconds',
                          'recovery_evidence'}, 'unexpected task fields')
    require(grant['device'] == target.TARGET and grant['target'] == task['target']
            and set(task['target']) == {'serial', 'topology'} and task['target']['topology'] == LANE
            and mode in ('attended', 'unattended')
            and isinstance(task['scope'], str) and task['scope'].strip()
            and grant['scope'] == task['scope'], 'device, scope or attendance mismatch')
    require(type(grant['end_unix']) is int and time.time() < grant['end_unix'], 'expired session')
    require(type(task['return_seconds']) is int and 0 < task['return_seconds'] <= 72*3600+3300
            and type(task['min_battery_pct']) is int and 1 <= task['min_battery_pct'] <= 100
            and isinstance(task['acm_serial'], str) and task['acm_serial'].strip(),
            'missing independent diagnostic or invalid return window')
    if mode == 'unattended':
        for path in grant.get('hands_off', []):
            path = private_path(ROOT, Path(path))
            require(path.parent.parent == ROOT/RUNS and path.name == 'result.json',
                    'expected handset result')
            result = read(path)
            if (result['status'] == 'ANDROID_CLOSED_HEALTHY' and result['candidate'] == 'TRANSFERRED'
                    and result['target'] == task['target'] and result['scope'] == task['scope']
                    and result['ap_sha256'] == task['ap']['sha256']):
                return
        raise ValueError('no demonstrated automatic return for this image')


def _pin(item, label):
    return transport.pin_regular_file(Path(item['path']), label=label,
        expected_size=item['size'], expected_sha256=item['sha256'])


def _check_boot(ap, expected, *, original=False):
    require(ap.path.name.endswith('.tar.md5'), 'invalid AP name')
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
        require(not target.raw.read_stdout(handle, maximum=8192), 'unexpected Download device')


def _battery(client, start, minimum):
    command = "cat /proc/sys/kernel/random/boot_id /sys/class/power_supply/battery/capacity"
    raw = client.command(['-s', client.target['serial'], 'shell', 'su -c "'+command+'"'],
                         'battery', timeout=10)
    boot_id, level = target.raw.decode_success_stdout(raw, maximum=128).splitlines()
    require(digest(boot_id.encode()) == start['boot_id_sha256'] and level.isascii() and level.isdigit()
            and minimum <= int(level) <= 100, 'battery recovery reserve not established')


def _flash(folder, odin, ap, deadline, previous, guard, intent, *, original=False):
    target.wait_departure(previous, folder.parent, deadline_ns=min(deadline, clock()+30*NS), guard=guard)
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
            guard()
            require(clock() < deadline, 'late dispatch')
            intent(current)

        _, handle = transport.execute_odin_boot_only(odin.path, ap.path, ticket.device,
            odin_size=odin.size, odin_sha256=odin.sha256, ap_size=ap.size, ap_sha256=ap.sha256,
            label='original' if original else 'candidate', require_deterministic_metadata=not original,
            capture_dir=folder, capture_name='odin', stdout_name='stdout.bin', stderr_name='stderr.bin',
            before_launch=launch)
        target.transfer_completed(handle)


def run(task_path, grant_path):
    """One call, no grant issuance, automatic retry or legacy task preparation."""
    _selected()
    grant_path = Path(grant_path)
    grant = _grant(grant_path)
    task = read(private_path(ROOT, Path(task_path)))
    _authorize(task, grant)
    end = clock() + int((grant['end_unix'] - time.time()) * NS)

    def authorized():
        _selected()
        require(_grant(grant_path) == grant and clock() < end and time.time() < grant['end_unix'],
                'expired or withdrawn session')

    with registry.target_session_lease(ROOT):
        registry.require_no_f1_owner(ROOT)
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
            folder.mkdir(mode=0o700, parents=True)
            sync_dir(folder.parent)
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
                authorized()
                if station:
                    station.check()

            client = target.Android(adb, task['target'], android, folder/'d0', guard=admit)
            start = client.health()
            props = client.session_properties()
            require(target.session_precondition(props) and props['battery_temp_decic'] < 450,
                    'unsafe battery temperature or debug mode')
            _battery(client, start, task['min_battery_pct'])
            check_empty_download(odin.receipt(), folder/'d0')
            if station:
                station.preflight()
            reserve = ANDROID_RESERVE + (task['return_seconds'] + int(transport.ODIN_TIMEOUT_SECONDS))*NS

            def budget(seconds):
                admit()
                require(clock()+reserve+seconds*NS <= end, 'insufficient recovery time')

            budget(105)
            return _cycle(task, folder, lane, client, start, collect, odin, original, safe, budget, station, authorized)


def _cycle(task, folder, lane, client, start, collect, odin, original, safe, budget, station, authorized):
    previous = binding = launched = None
    stop = threading.Event()
    result = dict(target=task['target'], scope=task['scope'], ap_sha256=task['ap']['sha256'],
                  candidate='NOT_SENT', status='RECOVERY_FAILED')

    def departure():
        nonlocal previous, binding
        before = target.usb_snapshot(LANE, folder)
        binding = publish(folder/'download.json', dict(before=before, lane=lane, android=client.android,
            adb=client.tool, odin=odin.receipt(), target=client.target, start=start['boot_id_sha256']))['sha256']
        budget(105)
        registry.begin_f1_owner(ROOT, folder, binding)
        previous = before

    def intent(generation):
        nonlocal previous, launched
        launched = clock()
        registry.require_f1_owner(ROOT, folder, binding)
        previous = generation
        result['candidate'] = 'UNCERTAIN'

    def owned():
        registry.require_f1_owner(ROOT, folder, binding)
        safe()

    try:
        client.download(before_dispatch=departure)
        with _pin(task['ap'], 'candidate') as ap:
            _flash(folder/'candidate', odin, ap, clock()+90*NS, previous, lambda: budget(0), intent)
            result['candidate'] = 'TRANSFERRED'
    except (Exception, KeyboardInterrupt) as exc:
        if previous is None:
            raise
        result['experiment_error'] = type(exc).__name__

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

    if station and result['candidate'] == 'TRANSFERRED':
        try:
            result['station'] = station.collect(launched, deadline, station_guard)
        except (Exception, KeyboardInterrupt) as exc:
            result.update(station='NO_PROOF', station_error=type(exc).__name__)
    try:
        _flash(folder/'restore', odin, original, deadline, previous, owned,
               lambda _: stop.set(), original=True)
        _health(folder/'final', client.tool, task['target'], client.android, start['boot_id_sha256'], odin, owned)
        result['status'] = 'ANDROID_CLOSED_HEALTHY'
    except (Exception, KeyboardInterrupt) as exc:
        result['recovery_error'] = type(exc).__name__
    finally:
        stop.set()
    try:
        if worker is not None:
            worker.join(timeout=1)
        result['diagnostic'] = read(folder/'acm/result.json')['status']
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        result['diagnostic'] = 'UNKNOWN'
    publish(folder/'result.json', result)
    if result['status'] == 'ANDROID_CLOSED_HEALTHY':
        registry.retire_f1_owner(ROOT, folder, binding)
    return dict(status=result['status'], candidate=result['candidate'], diagnostic=result['diagnostic'],
                station=result.get('station'),
                evidence=str(folder.relative_to(ROOT)))


def _health(folder, adb, device, android, start, odin, guard):
    final = target.MainlineReturnAndroid(adb, device, android, folder, guard=guard)
    final.wait_ready(deadline_ns=clock()+180*NS)
    require(final.health()['boot_id_sha256'] != start, 'unchanged Android boot')
    check_empty_download(odin.receipt(), folder)


def _unused_restore(folder):
    """Only a complete local parse rejection proves a launched tool never started a session."""
    for base in (folder, *(p for p in folder.iterdir() if p.name.startswith('recover-'))):
        attempt = base/'restore'
        try:
            names = {p.name for p in attempt.iterdir()}
        except FileNotFoundError:
            continue
        if not names.intersection({'intent.json', 'odin.capture.json', 'stdout.bin', 'stderr.bin'}):
            continue
        if not {'intent.json', 'odin.capture.json'} <= names:
            return False
        try:
            raw = target.raw.load_handle(attempt/'odin.capture.json')
        except (OSError, target.raw.RawCaptureError):
            return False
        if (raw.returncode != 1 or raw.timed_out or raw.output_exceeded or raw.producer_error_type
                or target.raw.read_stderr(raw, maximum=8 << 20)
                or target.raw.read_stdout(raw, maximum=8 << 20).strip() not in
                (b'Fail parse', b'Fail parse AP.tar.md5')):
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
            restore = _unused_restore(folder)
            if restore:
                intent = folder/'candidate/intent.json'
                previous = read(intent) if intent.exists() else saved['before']
                with _pin(android['ap'], 'original') as original:
                    require(_check_boot(original, android['partition_sha256']['boot'], original=True)
                            == android['member'], 'changed original BOOT')
                    _flash(attempt/'restore', odin, original, clock()+120*NS, previous,
                           guard, lambda _: None, original=True)
            # A crash anywhere after restore intent leaves only a fresh read of Android health.
            _health(attempt/'final', saved['adb'], saved['target'], android, saved['start'], odin, guard)
            result = dict(status='ANDROID_CLOSED_HEALTHY', restored=restore, evidence=str(attempt.relative_to(ROOT)))
            publish(attempt/'result.json', result)
            registry.retire_f1_owner(ROOT, folder, binding)
            return result
