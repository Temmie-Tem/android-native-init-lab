"""Inactive IYC2 BOOT trials. run(task_path, grant_path) or explicit recover().

Task paths are checkout-relative. Keep the sealed pair beside AP.tar.md5.
Only the operator supplies workspace/private/s20plus-lean-session.json.
An optional report_return() at healthy close supplies 'self', 'keys' or
'unknown' from the attendant. No arrival time alone establishes self-return.
"""
from dataclasses import asdict
import importlib.util
import json
import os
from pathlib import Path
import pwd
import re
import select
import shlex
import stat
import sys
import time
import tty
import uuid

import consumed_candidate_registry_v1 as registry
import device_action_raw_capture_v1 as raw
from lean_boot import (
    DispatchRefused, _allocate_stream, _exclusive, _local_rejection, _unused_restore,
    capture_transfer, check_away, check_boot, registry_table,
)
import s20plus_g986n_boot_only_f1_transport_v1 as transport
import s20plus_g986n_boot_recovery_canary_b0_f1 as b0
from s20plus_g986n_connector_acm import Connector
import s20plus_g986n_download_exit_d1 as download
import s20plus_g986n_p0_pid1_usb_observer as acm
import s20plus_g986n_route_incident_boot_staged_d0 as boot
from s20plus_g986n_twrp_observe_source_view_v1 import CAMPAIGN_GUARD
from s22plus_native_records_v3 import (
    canonical, clock, digest, host_boot, private_path, publish, read, read_bytes, require, sync_dir,
)
import s22plus_odin_usbfs_identity as usbfs

ROOT = b0.ROOT
CONTRACT = 'docs/operations/S20PLUS_LEAN_CONTRACT.md'
ROW = ('| Samsung Galaxy S20+ 5G (`SM-G986N` / `y2q` / `G986NKSS8IYC2`) '
       f'| [GOAL_S20PLUS.md](GOAL_S20PLUS.md) | [S20+ lean contract]({CONTRACT}) '
       '| [Lean runner](workspace/public/src/scripts/revalidation/s20plus_lean.py) |')
DEVICE = 'SM-G986N/y2q/G986NKSS8IYC2'
SESSION = 'workspace/private/s20plus-lean-session.json'
RUNS = 'workspace/private/runs/s20plus-lean'
OWNER = b0.SHARED_GUARD
LANE = 'usb:2-2'
PORT = LANE.removeprefix('usb:')
USB = acm.USB_ROOT
TYPEC = Path('/sys/class/typec')
TOPOLOGY = b0.EXPECTED_ANDROID_TOPOLOGY_SHA256
HEALTH = boot.health
BOOT_SIZE = 64 << 20
NS = 10**9
TRANSFER = 240
KEYS = 300
KEY_SETTLE = 10
RESERVE = 'restore.space'
READER = ROOT/'workspace/public/src/mainline/s20plus_y2q_h0/usb-route-receipt/reader.py'


def _selected():
    table = registry_table(read_bytes(ROOT/'AGENTS.md').decode())
    require([r for r in table.splitlines() if 'Galaxy S20+' in r or 'SM-G986N' in r] == [ROW]
            and read_bytes(ROOT/CONTRACT).startswith(b'# S20+ lean contract\n'),
            'lean contract is not selected')


def _grant(path):
    path = private_path(ROOT, ROOT/path)
    require(path == ROOT/SESSION and not path.stat().st_mode & 0o077,
            'expected private operator session')
    grant = read(path)
    require(set(grant)-{'hands_off', 'ap_sha256', 'checked_runs'} == {'device', 'target', 'scope', 'end_unix', 'attendance'},
            'unexpected session fields')
    return grant


def _returned(path, task):
    """An attended self-return. The operator lists a run only after confirming hands off."""
    prior = read(path)
    if not (prior['attendance'] == 'attended' and prior['candidate'] == prior['restore'] == 'TRANSFERRED'
            and prior.get('arrival') == 'before_cue' and prior['return_by'] in ('self', 'unknown')
            and prior['evidence'] == str(path.parent.relative_to(ROOT))
            and prior['target'] == task['target'] and prior['scope'] == task['scope']):
        return None
    # Only a health recheck of this same completed restore can supply the close.
    healthy = prior['status'] == 'ANDROID_CLOSED_HEALTHY'
    for p in path.parent.glob('recover-*/result.json'):
        close = read(p)
        if close.get('return_by') == 'keys':
            return None
        if (prior['status'] == 'RECOVERY_FAILED' and close.get('status') == 'ANDROID_CLOSED_HEALTHY'
                and close.get('restore') == 'PRIOR_INTENT' and close.get('return_by') == 'unknown'
                and close.get('evidence') == str(p.parent.relative_to(ROOT))
                and all(close.get(k) == prior[k] for k in ('target', 'scope', 'ap_sha256', 'attendance', 'candidate'))):
            healthy = True
    return prior if healthy else None


def _authorize(task, grant, present=False):
    """Return how this run counts. `present` repeats the operator's own word for this run."""
    require(grant['device'] == DEVICE and grant['target'] == task['target']
            and grant['scope'] == task['scope'] and grant['attendance'] in ('attended', 'unattended', 'mixed')
            and grant.get('ap_sha256', task['ap']['sha256']) == task['ap']['sha256'], 'session mismatch')
    require(type(grant['end_unix']) is int and time.time() < grant['end_unix'], 'expired session')
    mode = grant['attendance']
    if mode == 'mixed':
        mode = 'attended' if present is True else 'unattended'
    if mode == 'unattended':
        check_away(ROOT/RUNS, grant, before_cue=True)
        proved = False
        for entry in grant.get('hands_off', []):
            path = private_path(ROOT, ROOT/entry)
            require(path.parent.parent == ROOT/RUNS and path.name == 'result.json', 'expected original run')
            prior = _returned(path, task)
            if prior and (grant['attendance'] == 'mixed' or (
                    prior['return_by'] == 'self' and prior['status'] == 'ANDROID_CLOSED_HEALTHY')):
                if prior['ap_sha256'] == task['ap']['sha256']:
                    return mode
                proved = True
        # Another image needs the proved return and a stated reason why its
        # return path is the same. The contract lists what may never use this.
        reason = task.get('unattended')
        require(grant['attendance'] == 'mixed' and proved and isinstance(reason, str) and reason.strip(),
                'no attended self-return for this image')
    return mode


def _pinned_json(path, expected):
    data = read_bytes(path)
    require(digest(data) == expected, 'changed private input')
    return json.loads(data)


def _proved(ref, target):
    directory = private_path(ROOT, ROOT/ref['path'])

    def record(name):
        return _pinned_json(directory/(name+'.json'), ref['sha256'][name])

    start, final, end = record('preflight'), record('final-health'), record('terminal')
    arrival, result = record('physical-rollback-arrival'), record('rollback-result')
    endpoint = download.validate_endpoint(arrival['endpoint'])
    receipt, last = result['receipt'], final['health']
    require(all(v['binding_sha256'] == end['binding_sha256'] for v in (final, arrival, result))
            and end['rollback_attempts'] == 1 and end['rollback_replay_permitted'] is result['replay_permitted'] is False
            and arrival['branch'] == 'attended-entry' and result['classification'] == 'odin_transfer_completed'
            and result['kind'] == receipt['label'] == 'rollback' and receipt['returncode'] == 0
            and receipt['command_shape'] == ['odin4', '--reboot', '-a', 'AP.tar.md5', '-d', 'USBFS']
            and endpoint['device'].startswith('/dev/bus/usb/002/')
            and receipt['endpoint_path_sha256'] == endpoint['endpoint_sha256']
            and receipt['endpoint_pre_identity'][:3] == endpoint['endpoint_identity'][:3]
            and receipt['ap']['sha256'] == b0.ROLLBACK_AP_SHA256
            and end['rollback_transfer_completed'] is final['rollback_transfer_completed'] is final['rollback_outcome_proved'] is
            final['resident_boot_healthy'] is True and last['target'] == start['target'] == b0.TARGET
            and last['boot_id_sha256'] != start['boot_id_sha256']
            and last['serial_sha256'] == start['serial_sha256'] == target['serial_sha256']
            and last['topology_sha256'] == start['topology_sha256'] == endpoint['topology_sha256']
            == TOPOLOGY == digest(LANE.encode()),
            'unproved physical recovery')


def load_task(path):
    task = read(private_path(ROOT, ROOT/path))
    require(set(task)-{'unattended'} == {'scope', 'target', 'min_battery_pct', 'return_seconds', 'pair', 'recovery'}
            and isinstance(task['scope'], str) and task['scope'].strip()
            and set(task['target']) == {'serial_sha256', 'topology'} and task['target']['topology'] == LANE
            and type(task['min_battery_pct']) is int and 1 <= task['min_battery_pct'] <= 100
            and type(task['return_seconds']) is int and 0 < task['return_seconds'] <= 72*3600+3300,
            'unexpected task fields or bounds')
    _proved(task['recovery'], task['target'])
    path = private_path(ROOT, ROOT/task['pair']['path'])
    pair = _pinned_json(path, task['pair']['sha256'])
    require(pair['target'] == DEVICE and re.fullmatch('[0-9a-f]{32}', pair['nonce'])
            and pair['offline_reader_sha256'] == digest(read_bytes(READER))
            and set(pair['archives']) == {'candidate', 'rollback'}, 'wrong image or recorder')

    def inspect(role, filename):
        part = pair['archives'][role]
        # The sealed pair names the packaging checkout. Resolve only our local copies.
        item = dict(part['ap'], path=str(private_path(ROOT, filename)))
        original = role == 'rollback'
        expected = part['decoded_boot']['sha256']
        require(part['decoded_boot']['size'] == BOOT_SIZE and 0 < item['size'] <= 2*BOOT_SIZE
                and (not original or (item['sha256'] == b0.ROLLBACK_AP_SHA256
                                      and expected == b0.ROLLBACK_BOOT_SHA256)), 'wrong BOOT')
        with _pin(item, role) as ap:
            require(check_boot(transport, ap, expected, BOOT_SIZE, original=original) == part['only_member'],
                    'BOOT member mismatch')
        require(original or expected != b0.ROLLBACK_BOOT_SHA256, 'candidate duplicates original BOOT')
        return item

    inspect('rollback', b0.ROLLBACK_AP)
    return dict(task, ap=inspect('candidate', path.with_name('AP.tar.md5')), nonce=pair['nonce'],
                boot_sha256=pair['archives']['candidate']['decoded_boot']['sha256'])


def _pin(item, label):
    return transport.pin_regular_file(Path(item['path']), label=label,
        expected_size=item['size'], expected_sha256=item['sha256'])


def _tool(name):
    return _pin(dict(path=str(getattr(b0, name)), size=getattr(b0, name+'_SIZE'),
                     sha256=getattr(b0, name+'_SHA256')), name)


def _original():
    return _pin(dict(path=str(b0.ROLLBACK_AP), size=b0.ROLLBACK_AP_SIZE,
                     sha256=b0.ROLLBACK_AP_SHA256), 'original')


def _reader():
    spec = importlib.util.spec_from_file_location('y2q_route', READER)
    module = importlib.util.module_from_spec(spec)
    paths = sys.path[:]
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = paths
    return module


def _connector():
    return Connector.bind(TOPOLOGY, USB, TYPEC)


def _lane():
    mapping = asdict(_connector())

    def fingerprint():
        return digest(json.dumps(mapping, sort_keys=True, default=str).encode())

    generation = fingerprint()
    # sysfs inodes are meaningful only within one host boot. Retain both
    # reciprocal hub paths, versions and the physical Type-C path across boots.
    for item in (mapping, mapping['superspeed'], mapping['usb2']):
        del item['inode']
    return dict(host=host_boot(), generation=generation, physical=fingerprint())


def _serial():
    value = download.read_small(USB/PORT/'serial')
    return digest(value.encode()) if value else None


def _ports():
    return {p.name for p in USB.iterdir() if acm.USB_NODE_RE.fullmatch(p.name)
            and download.read_small(p/'idVendor') == '04e8' and download.read_small(p/'idProduct') == '685d'}


def _node_path():
    node = USB/PORT
    bus, dev = (int((node/name).read_text().strip()) for name in ('busnum', 'devnum'))
    require(bus == 2, 'wrong bus')
    return f'/dev/bus/usb/{bus:03d}/{dev:03d}'


def _snapshot(folder):
    path = _node_path()
    value = usbfs.snapshot_node(path, birth_reader=lambda p: usbfs.read_birth_time_ns(p, folder))
    require(_node_path() == path, 'USB coordinates changed')
    return dict(path=path, inode=value.st_ino, birth=value.birth_time_ns, identity=usbfs.immutable_identity(value))


def _adb_env():
    return dict(b0.ODIN_FIXED_ENV, ADB_SERVER_SOCKET='tcp:5037', HOME=pwd.getpwuid(os.geteuid()).pw_dir)


def _read(tool, args, folder, label, guard, timeout=10, maximum=32768):
    def check():
        transport.revalidate_pinned_path(tool)
        guard()

    handle = raw.acquire_command([str(tool.path), *args], folder, label, timeout=timeout,
        stdout_maximum=maximum, stderr_maximum=4096, before_spawn=check,
        env=_adb_env() if tool.path == b0.ADB else b0.ODIN_FIXED_ENV,
        executable=f'/proc/self/fd/{tool.descriptor}', pass_fds=(tool.descriptor,))
    raw.require_success(handle)
    return raw.read_stdout(handle, maximum=maximum)


def _empty(odin, folder, guard):
    def empty():
        guard()
        require(not _ports(), 'unexpected Download endpoint')
    empty()
    listing = _read(odin, ['-l'], folder, 'empty', empty)
    require(not b0.parse_download_listing(listing.decode()) and not _ports(), 'unexpected Download endpoint')


def _boot_script(boot_id):
    """The retained BOOT check with this boot's block number.

    The kernel hands out 259:N in probe order, so N is not an identity. The
    by-name link, sda23, partition 23, its size and PARTNAME=boot still are.
    """
    text = boot.template().replace(boot.io.ZERO_BOOT, boot_id)
    old = 'sys=/sys/dev/block/259:7\n'
    require(text.count(old) == 1 and text.count('259:7') == text.count('103:7') == 4, 'BOOT check changed')
    text = text.replace(old, 'minor=$(/system/bin/cat /sys/class/block/sda23/dev)\nminor=${minor#259:}\n'
                             'case "$minor" in ""|*[!0-9]*) exit 1;; esac\n'
                             'low=$(printf %x "$minor")\nsys=/sys/dev/block/259:$minor\n')
    return text.replace('259:7', '259:$minor').replace('103:7', '103:$low')


def _android(folder, adb, target, guard, *, first=None, minimum=None, continuous=True):
    serial_hash = target['serial_sha256']
    deadline = clock()+180*NS
    index = 0

    def selected():
        guard()
        require(_serial() == serial_hash, 'Android moved')

    def command(args, name, timeout=10, maximum=8192):
        return _read(adb, ['-s', serial, *args], folder, name, selected, timeout, maximum)

    def snapshot(name):
        data = command(['exec-out', 'sh', '-c', HEALTH.PUBLIC_SHELL_ARGUMENT], name, 20)
        return HEALTH.parse_public_snapshot((0, data, b''))

    def ready():
        nonlocal serial
        listing = _read(adb, ['devices', '-l'], folder, f'inventory-{index}', guard)
        rows = HEALTH.parse_inventory(listing.decode())
        if not any(r['state'] == 'device' and digest(r['serial'].encode()) == serial_hash for r in rows):
            return
        row = HEALTH.select_exact_target(rows)
        serial = row['serial']
        require(digest(serial.encode()) == serial_hash, 'different handset')
        HEALTH._validate_devpath_binding(row, LANE)
        require(command(['get-devpath'], f'port-{index}') == (LANE+'\n').encode(), 'wrong port')
        if first is not None and continuous and not (first/'first-id.stdout.bin').exists():
            # Never replace a lost capture or start this observation after a gap.
            _read(adb, ['-s', serial, 'shell', 'cat /proc/sys/kernel/random/boot_id'],
                  first, 'first-id', selected, 10, 64)
        try:
            pre = snapshot(f'public-{index}')
        except HEALTH.RootHealthD0Error:
            if first is None:
                raise
            return
        HEALTH._validate_snapshot_binding(pre, row)
        generation = _snapshot(folder)
        script = _boot_script(pre['boot_id'])
        suffix = f'-{index}' if index else ''
        out = command(['shell', 'su', '-c', shlex.quote(script)], 'root-boot'+suffix, 30, 256)
        require(boot.decode('completed', 0, out, b'')['current_boot_match'] is True, 'wrong resident BOOT')
        return pre, generation

    serial = None
    while clock() < deadline:
        guard()
        if _serial() == serial_hash:
            try:
                health = ready()
                if health:
                    pre, generation = health
                    break
            except raw.RawCaptureError:
                # ADB and Magisk su can come up after boot_completed. Retry
                # only reads, with new capture names and the full identity check.
                if first is None:
                    raise
        require(first is not None, 'rooted Android not ready')
        time.sleep(2)
        index += 1
    else:
        raise TimeoutError('rooted Android not ready')
    if minimum is not None:
        props = ('cat /proc/sys/kernel/random/boot_id /sys/class/power_supply/battery/capacity '
                 '/sys/class/power_supply/battery/temp')
        current, level, temp = command(['shell', 'su', '-c', shlex.quote(props)], 'battery').splitlines()
        require(current.decode() == pre['boot_id'] and level.isdigit() and minimum <= int(level) <= 100
                and temp.isdigit() and int(temp) < 450, 'unsafe battery')
    require(snapshot('after') == pre, 'Android changed during health')
    return serial, digest(pre['boot_id'].encode()), generation


def _observe(folder, nonce):
    """One optional read on the same connector's USB2 peer. Never send a request."""
    lane = _connector()
    node = lane.usb2.node
    serial = 'y2q-'+nonce

    def lookup(port, expected, usb, tty_root):
        fields = [download.read_small(node/k) for k in ('idVendor', 'idProduct', 'product', 'serial')]
        if fields != ['1d6b', '0104', 'S20+ y2q mainline witness', expected]:
            return None
        if not (folder/'descriptor.json').exists():
            publish(folder/'descriptor.json', fields)
        matches = acm.ttys_for_usb(node.name, node.resolve(strict=True), tty_root)
        if len(matches) != 1:
            return None
        device, = matches
        codes = ('bInterfaceClass', 'bInterfaceSubClass', 'bInterfaceProtocol')
        if [download.read_small(device.interface_path/k) for k in codes] != ['02', '02', '00']:
            return None
        return device, [device.identity_sha256, acm.read_attr(node/'devnum', 'USB generation')]

    def current():
        return lane.lookup(TOPOLOGY, serial, usb=USB, typec=TYPEC, tty=acm.TTY_ROOT, lookup_acm=lookup)

    found = current()
    if not found:
        return
    device, stamp = found
    path = acm.DEV_ROOT/device.tty_name
    info = path.lstat()
    require(stat.S_ISCHR(info.st_mode) and info.st_rdev == os.makedev(device.major, device.minor), 'tty moved')
    fd = os.open(path, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        acm.verify_descriptor(device, fd)
        require(current() == found, 'ACM changed')
        tty.setraw(fd, tty.TCSANOW)
        data = b''
        until = clock()+NS
        while len(data) < 512 and clock() < until and select.select([fd], [], [], 1)[0]:
            chunk = os.read(fd, 512-len(data))
            if not chunk:
                break
            data += chunk
            if b'\n' in data.lstrip(b'\r\n'):
                break
        if data:
            publish(folder/'acm.json', dict(raw=data.hex(), generation=stamp))
            require(current() == found, 'ACM generation changed')
            prefix = b'S20PLUS_Y2Q_MAINLINE_V1 id='+nonce.encode()+b' pid=1 '
            return 'LINE' if any(s.startswith(prefix) for s in data.split(b'\n')[:-1]) else 'UNMATCHED'
    finally:
        os.close(fd)


def _lingering(previous):
    if previous is None:
        return False
    path = _node_path()
    return path == previous['path'] and download.endpoint_stat(path)[1] == previous['inode']


def _wait(folder, previous, deadline, guard, observe=None, *, home=None):
    while clock() < deadline:
        guard()
        if home and home():
            return None
        ports = _ports()
        if not home:
            require(not ports - {PORT}, 'another Samsung in Download')
        if ports == {PORT}:
            try:
                # Never mistake an old node or a ctime change for a new arrival.
                if not _lingering(previous):
                    if home:
                        (folder/RESERVE).unlink(missing_ok=True)
                    current = _snapshot(folder)
                    if previous is None or current['birth'] > previous['birth']:
                        if home:
                            # Allow key release and a possible second reset. A
                            # replacement generation gets its own full interval.
                            time.sleep(KEY_SETTLE)
                            guard()
                            if _ports() != {PORT} or _snapshot(folder) != current:
                                continue
                        return current
            except (FileNotFoundError, usbfs.UsbfsIdentityError):
                # A disappearing node or udev metadata change is not a ticket.
                pass
        if observe:
            observe()
        time.sleep(min(1, max(0, (deadline-clock())/NS)))
    raise TimeoutError('no fresh Download on the bound connector')


def _completed(folder, ap):
    handle = raw.load_handle(folder/'odin.capture.json')
    out = raw.read_stdout(handle, maximum=b0.MAX_RAW_BYTES)
    err = raw.read_stderr(handle, maximum=b0.MAX_RAW_BYTES)
    if err or b0.classify_odin_capture(handle, out, err) != 'odin_transfer_completed':
        return False
    # B0 checks substrings. Also bind the direct tool's transcript to the
    # actual AP and USBFS selector, including the order of the final progress.
    prefix = (b'Reboot into normal mode\nCheck file : '+os.fsencode(ap['path'])+b'\n'
              +os.fsencode(read(folder/'intent.json')['path'])+b'\nSetup Connection\n'
              b'initializeConnection\nReceive PIT Info\nsuccess getpit\nUpload Binaries\nboot.img.lz4\n')
    return out.startswith(prefix) and re.fullmatch(
        rb'(?:\([0-9]{1,2}%\)\r)*\(100%\)\rClose Connection\n', out[len(prefix):]) is not None


def _flash(folder, tool, ap, current, guard, fd, deadline, *, arrival=None):
    raw.prepare_capture_dir(folder.parent, folder.name)

    def identify(label):
        def census(argv, timeout, maximum):
            def sole():
                guard()
                require(_ports() == {PORT} and _node_path() == current['path'], 'Download moved')
            require(_ports() == {PORT} and argv == [str(tool.path), '-l'], 'ambiguous Download')
            return 0, _read(tool, ['-l'], folder, label, sole, timeout, maximum), b''
        endpoint = download.identify_download(census, sys_root=USB)
        require(endpoint['topology_sha256'] == TOPOLOGY and endpoint['device'] == current['path']
                and _snapshot(folder) == current, 'wrong Download generation')
        return endpoint

    ticket = identify('arrival')
    command = transport.build_odin_boot_only_command(tool.path, ap.path, ticket['device'])

    def launch():
        require(b0.same_download_session(ticket, identify('recheck')), 'different Download')
        guard()
        publish(folder/'intent.json', dict(current, arrival=arrival) if arrival else current)
        try:
            # No more capture writes or subprocesses between intent and send.
            transport.revalidate_pinned_path(tool)
            transport.revalidate_pinned_path(ap)
            require(_ports() == {PORT}
                    and all(download.read_small(USB/PORT/k) == v for k, v in b0.DOWNLOAD_USB.items())
                    and not download.read_small(USB/PORT/'serial') and _node_path() == current['path']
                    and list(download.endpoint_stat(current['path'])[:3]) == ticket['endpoint_identity'][:3],
                    'Download changed at dispatch')
            guard()
            require(clock() < deadline, 'late dispatch')
        except Exception as exc:
            raise DispatchRefused('stopped before transfer') from exc

    capture_transfer(command, folder, timeout=TRANSFER, env=b0.ODIN_FIXED_ENV,
                     maximum=b0.MAX_RAW_BYTES, fd=fd, before_spawn=launch)
    require(_completed(folder, dict(path=str(ap.path))), 'uncertain BOOT transfer')


def _state(folder, ap):
    if not (folder/'intent.json').exists() or _local_rejection(folder, ap):
        return 'NOT_SENT'
    try:
        if _completed(folder, ap):
            return 'TRANSFERRED'
    except (OSError, ValueError, raw.RawCaptureError):
        pass
    return 'UNCERTAIN'


def _owned(folder, saved):
    return dict(version='s20plus-lean', run_dir=str(folder), binding_sha256=digest(canonical(saved)))


def _record(folder, adb, serial, boot_id, nonce, guard):
    first = raw.load_handle(folder/'first-id.capture.json')
    require(digest(raw.decode_success_stdout(first, maximum=64).encode()) == boot_id,
            'not the first observed return')
    reader = _reader()
    if (folder/'recorder.stdout.bin').exists():
        prior = raw.require_success(raw.load_handle(folder/'recorder.capture.json'))
        out = raw.read_stdout(prior, maximum=256)
    else:
        script = reader.shell(nonce, boot_id)
        out = _read(adb, ['-s', serial, 'shell', '-T', 'su', '-c', shlex.quote(script)],
                    folder, 'recorder', guard, 120, 256)
    return reader.parse(0, out, b'')


def _finish(folder, saved, adb, odin, fd, report_return, *, resumed=False, error=None):
    task = saved['task']
    target = task['target']
    if resumed:
        (folder/RESERVE).unlink(missing_ok=True)
    attempt = raw.prepare_capture_dir(folder, 'recover-'+uuid.uuid4().hex) if resumed else folder
    state = _state(folder/'candidate', task['ap'])
    result = dict(status='RECOVERY_FAILED', candidate=state, restore='NOT_SENT', attendance=saved['attendance'],
                  scope=task['scope'], target=target, ap_sha256=task['ap']['sha256'], return_by='unknown',
                  diagnostic='UNKNOWN', recorder={'state': 'unknown'}, evidence=str(attempt.relative_to(ROOT)))
    if error:
        result['experiment_error'] = error

    def guard():
        require(read(OWNER) == _owned(folder, saved) and _lane() == lane, 'recovery owner or lane changed')

    def home():
        return _serial() == target['serial_sha256']

    def observe():
        if result['diagnostic'] == 'UNKNOWN':
            try:
                result['diagnostic'] = _observe(folder, task['nonce']) or 'UNKNOWN'
            except (Exception, KeyboardInterrupt):
                result['diagnostic'] = 'FAILED'

    try:
        lane = _lane()
        restarted = lane['host'] != saved['lane']['host']
        require(lane == saved['lane'] or (resumed and restarted
                and lane['physical'] == saved['lane']['physical']), 'different recovery connector')
        guard()
        unused = _unused_restore(folder, dict(path=str(b0.ROLLBACK_AP)))
        if unused and state == 'NOT_SENT':
            # Allow an accepted reboot to depart before choosing read-only close.
            until = clock()+90*NS
            while clock() < until and home():
                time.sleep(1)
        if unused and not home():
            previous = saved['before'] if state == 'NOT_SENT' else read(folder/'candidate/intent.json')
            if restarted:
                # The previous host's usbfs coordinates and timestamps cannot
                # identify a device on this boot. Rebind only for original BOOT.
                previous = None
            deadline = clock()+task['return_seconds']*NS
            arrival = 'in_recovery' if resumed else 'before_cue'
            try:
                current = _wait(attempt, previous, deadline, guard,
                                observe if state == 'TRANSFERRED' and not resumed else None,
                                home=home)
            except TimeoutError:
                guard()
                ports = _ports()
                if not home() and (not ports or (ports == {PORT} and _lingering(previous))):
                    try:
                        print('S20+ only. Use the physical Download keys and release all keys as soon as '
                              f'Download appears. Waiting {KEYS} seconds.', flush=True)
                        arrival = 'after_cue'
                    except OSError:
                        arrival = 'cue_unknown'
                current = _wait(attempt, previous, clock()+KEYS*NS, guard, home=home)
            if current is not None:
                if state == 'NOT_SENT':
                    arrival = 'initial_download'
                with _original() as original:
                    if resumed:
                        check_boot(transport, original, b0.ROLLBACK_BOOT_SHA256, BOOT_SIZE, original=True)
                    _flash(attempt/'restore', odin, original, current, guard, fd, clock()+45*NS, arrival=arrival)
                    result['restore'] = 'TRANSFERRED'
        elif not unused:
            result['restore'] = 'PRIOR_INTENT'
        (folder/RESERVE).unlink(missing_ok=True)
        changed = state != 'NOT_SENT' or result['restore'] != 'NOT_SENT'
        serial, boot_id, generation = _android(attempt, adb, target, guard, first=folder,
                                               continuous=not resumed or result['restore'] == 'TRANSFERRED')
        require(not changed or boot_id != saved['start'], 'unchanged Android boot')
        if state != 'NOT_SENT':
            try:
                def same():
                    guard()
                    require(home(), 'lost Android')
                result['recorder'] = _record(folder, adb, serial, boot_id, task['nonce'], same)
            except (Exception, KeyboardInterrupt) as exc:
                result['recorder_error'] = type(exc).__name__
        guard()
        require(home() and PORT not in _ports() and _snapshot(attempt) == generation, 'Android departed')
        result.update(status='ANDROID_CLOSED_HEALTHY', boot_id_sha256=boot_id)
    except (Exception, KeyboardInterrupt) as exc:
        result['recovery_error'] = type(exc).__name__
        if (attempt/'restore/intent.json').exists():
            result['restore'] = _state(attempt/'restore', dict(path=str(b0.ROLLBACK_AP)))
    if (attempt/'restore/intent.json').exists():
        result['arrival'] = read(attempt/'restore/intent.json')['arrival']
    if (folder/'descriptor.json').exists() and result['diagnostic'] == 'UNKNOWN':
        result['diagnostic'] = 'DESCRIPTOR'
    if result['status'] == 'ANDROID_CLOSED_HEALTHY' and report_return:
        try:
            reported = report_return()
            if reported == 'keys' or (reported == 'self' and result['attendance'] == 'attended'
                    and not resumed and state == result['restore'] == 'TRANSFERRED'):
                result['return_by'] = reported
        except (Exception, KeyboardInterrupt):
            pass
    publish(attempt/'result.json', result)
    if result['status'] == 'ANDROID_CLOSED_HEALTHY':
        guard()
        OWNER.unlink()
        sync_dir(OWNER.parent)
    return {k: v for k, v in result.items() if k not in ('target', 'scope', 'boot_id_sha256')}


def run(task_path, grant_path, *, report_return=None, present=False):
    _selected()
    path = Path(grant_path)
    grant = _grant(path)
    task = load_task(task_path)
    with registry.target_session_lease(ROOT), _tool('ADB') as adb, _tool('ODIN') as odin, _original() as original:
        registry.require_no_f1_owner(ROOT)
        require(not os.path.lexists(OWNER) and not os.path.lexists(CAMPAIGN_GUARD), 'pending S20+ owner')
        attendance = _authorize(task, grant, present)
        end = clock()+int((grant['end_unix']-time.time())*NS)
        folder = private_path(ROOT, ROOT/RUNS/uuid.uuid4().hex, exists=False)
        for directory in (folder.parent.parent, OWNER.parent, folder.parent, folder):
            directory.mkdir(mode=0o700, exist_ok=directory != folder)
            sync_dir(directory.parent)
        lane = _lane()
        d0 = raw.prepare_capture_dir(folder, 'd0')

        def budget(extra=0):
            _selected()
            for tool in (adb, odin, original):
                transport.revalidate_pinned_path(tool)
            require(_lane() == lane and _grant(path) == grant, 'lane changed or session withdrawn')
            # Two transfers, guest, keys, endpoint checks, Android and recorder.
            need = extra+2*TRANSFER+task['return_seconds']+KEYS+KEY_SETTLE+540
            require(clock()+need*NS <= end and time.time()+need <= grant['end_unix'], 'insufficient return time')

        budget(105)
        require(_serial() == task['target']['serial_sha256'], 'unexpected Android handset')
        serial, start, before = _android(d0, adb, task['target'], budget, minimum=task['min_battery_pct'])
        _empty(odin, d0, budget)
        saved = dict(task=task, start=start, before=before, lane=lane, attendance=attendance)
        publish(folder/'download.json', saved)
        owner = _owned(folder, saved)

        def departure():
            budget(105)
            publish(OWNER, owner)
            try:
                require(read(OWNER) == owner and _serial() == task['target']['serial_sha256']
                        and _snapshot(d0) == saved['before'] and not _ports(), 'Android moved before reboot')
                budget(105)
            except (Exception, KeyboardInterrupt):
                if read(OWNER) == owner:
                    OWNER.unlink()
                    sync_dir(OWNER.parent)
                raise

        def candidate():
            require(read(OWNER) == owner, 'lost owner')
            budget()

        with _exclusive(folder) as fd:
            problem = None
            try:
                with (folder/RESERVE).open('xb') as space:
                    _allocate_stream(space.fileno(), 64 << 20)
                    os.fsync(space.fileno())
                sync_dir(folder)
                handle = raw.acquire_command([str(adb.path), '-s', serial, 'reboot', 'download'],
                    d0, 'download', timeout=15, stdout_maximum=16384, stderr_maximum=16384,
                    before_spawn=departure, pass_fds=(adb.descriptor, fd), env=_adb_env(),
                    executable=f'/proc/self/fd/{adb.descriptor}')
                raw.require_success(handle)
                deadline = clock()+90*NS
                current = _wait(folder, saved['before'], deadline, candidate)
                with _pin(task['ap'], 'candidate') as ap:
                    _flash(folder/'candidate', odin, ap, current, candidate, fd, deadline)
            except (Exception, KeyboardInterrupt) as exc:
                if not OWNER.exists() or read(OWNER) != owner:
                    raise
                problem = type(exc).__name__
            finally:
                if not OWNER.exists():
                    (folder/RESERVE).unlink(missing_ok=True)
        # A child can survive an interrupted wait. As on explicit recovery,
        # use a new open file description so its inherited lock excludes us.
        with _exclusive(folder) as fd:
            return _finish(folder, saved, adb, odin, fd, report_return, error=problem)


def recover(*, report_return=None):
    """Continue only the pending S20+ return, without grant, task file or candidate dependencies."""
    _selected()
    with registry.target_session_lease(ROOT):
        owner = read(OWNER)
        folder = private_path(ROOT, Path(owner['run_dir']))
        require(folder.parent == ROOT/RUNS, 'not a lean owner')
        saved = read(folder/'download.json')
        require(owner == _owned(folder, saved) and saved['task']['target']['topology'] == LANE,
                'wrong owner binding')
        with _exclusive(folder) as fd, _tool('ADB') as adb, _tool('ODIN') as odin:
            return _finish(folder, saved, adb, odin, fd, report_return, resumed=True)
