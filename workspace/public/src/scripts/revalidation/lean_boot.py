"""Host exclusion and common checks for the two lean BOOT owners."""
from contextlib import contextmanager
import ctypes
import fcntl
import os
from pathlib import Path
import select
import stat
import subprocess
import time

import consumed_candidate_registry_v1 as registry
import device_action_raw_capture_v1 as capture
import s22plus_boot_verify as boot
from s22plus_native_records_v3 import canonical, digest, private_path, read, require

S22 = 'workspace/private/runs/s22plus-lean'
S20 = 'workspace/private/runs/s20plus-lean'
S20_OWNER = 'workspace/private/runs/s20plus-g986n-routine-actions/active-action.json'
S20_CAMPAIGN = 'workspace/private/runs/s20plus-g986n-autonomous-research/active-campaign.json'


@contextmanager
def session(root, runs, *, legacy=False):
    """Same validated registry inode as legacy EX owners. Only lean takes SH."""
    require(type(legacy) is bool and runs in (S22, S20), 'unknown lean target')
    registry._validate_layout(root)
    path = registry.registry_root(root)/registry.SESSION_LOCK_NAME
    fd = os.open(path, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        registry._validate_layout(root)
        try:
            fcntl.flock(fd, (fcntl.LOCK_EX if legacy else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise registry.RegistryUnavailable('legacy target session busy') from exc
        registry._assert_lock_identity(path, fd, opened, registry.SESSION_LOCK_PAYLOAD)
        if os.path.lexists(root/registry.RESEARCH_PENDING):
            raise registry.RegistryError('unresolved goal-research D1 intent')
        directory = private_path(root, root/runs, exists=False)
        directory.parent.mkdir(mode=0o700, exist_ok=True)
        directory.mkdir(mode=0o700, exist_ok=True)
        with _exclusive(directory) as target:
            try:
                yield fd, target
            finally:
                registry._assert_lock_identity(path, fd, opened, registry.SESSION_LOCK_PAYLOAD)
    finally:
        # LOCK_UN would also unlock the description inherited by an orphan.
        os.close(fd)


FORMAT = 'lean-port-v3'
MARKER = b'LEAN_ODIN_EXEC_V1\n'
EXEC = f'test -x "$1" || exit 125; printf "{MARKER.decode().strip()}\\n" || exit 125; exec "$@"'


def admit(root, runs):
    """Only the new, individually bound owners can coexist."""
    if runs == S22:
        require(not os.path.lexists(root/S20_CAMPAIGN), 'pending S20+ campaign')
        path, peer = root/S20_OWNER, S20
    else:
        path, peer = root/registry.F1_OWNER, S22
    try:
        path.lstat()
    except FileNotFoundError:
        return
    owner = read(path)
    folder = private_path(root, Path(owner['run_dir']))
    require(folder.parent == root/peer, 'legacy peer owner')
    saved = read(folder/'download.json')
    binding = digest(canonical(saved))
    expected = (registry._f1_owner_value(folder, binding) if peer == S22 else
                dict(version='s20plus-lean', run_dir=str(folder), binding_sha256=binding))
    require(saved.get('isolation') == FORMAT and owner == expected, 'legacy or unbound peer owner')


ENV = dict(LANG='C', LC_ALL='C', PATH='/usr/bin:/bin')


def bounded(argv, seconds):
    # The supervisor holds pass_fds and owns the timer even after Python dies.
    return ['/usr/bin/timeout', '-k', '2', str(seconds), *argv]


def reboot(descriptor, serial, locks):
    # timeout retains the leases. Close them before even a daemonizing client.
    close = f'import os,sys; [os.close(fd) for fd in {locks!r}]; os.execv(sys.argv[1],sys.argv[1:])'
    return bounded(['/usr/bin/python3', '-ISB', '-c', close, f'/proc/self/fd/{descriptor}',
                    '-s', serial, 'reboot', 'download'], 15)


def view(tool, device=None, node=None, ap=None, *, transfer=False):
    """Private root. Check the mounted inode BEFORE exec, even if bwrap
    resolved the fd symlink back to a pathname during setup."""
    args = ['/usr/bin/bwrap', '--unshare-all', '--unshare-user', '--disable-userns',
            '--cap-drop', 'ALL', '--chdir', '/',
            '--ro-bind', '/usr/lib', '/usr/lib', '--ro-bind', '/usr/lib64', '/usr/lib64',
            '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
            '--ro-bind-fd', str(tool.descriptor), '/odin4', '--tmpfs', '/dev',
            '--dir', '/dev/bus/usb', '--dir', '/sys']
    if not transfer:
        args += ['--die-with-parent']
    if ap:
        args += ['--ro-bind-fd', str(ap.descriptor), str(ap.path)]
    if node is None:
        return [*args, '--', '/odin4']
    st = os.fstat(node)
    return [*args, '--dev-bind', f'/proc/self/fd/{node}', device,
            '--ro-bind', '/usr/bin/sh', '/sh', '--ro-bind', '/usr/bin/stat', '/stat',
            '--', '/sh', '-ec', 'test "$(/stat -c %d:%i:%r "$1")" = "$2" || exit 125; shift 2; '
            + (EXEC if transfer else 'exec "$@"'),
            'verify', device, f'{st.st_dev}:{st.st_ino}:{st.st_rdev}', '/odin4']


def census(prefix, folder, guard, fds, device=None):
    handle = capture.acquire_command(bounded([*prefix, '-l'], 5), folder, 'census',
        timeout=5, stdout_maximum=8192, stderr_maximum=4096, env=ENV, pass_fds=fds, before_spawn=guard)
    capture.require_success(handle)
    require(capture.read_stdout(handle, maximum=8192) == (os.fsencode(device)+b'\n' if device else b'')
            and not capture.read_stderr(handle, maximum=4096), 'unexpected Download census')


@contextmanager
def bound_node(path, inode):
    fd = os.open(path, os.O_PATH | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        require(stat.S_ISCHR(st.st_mode) and st.st_ino == inode and st.st_nlink == 1
                and os.major(st.st_rdev) == 189, 'wrong usbfs inode')
        yield fd
    finally:
        os.close(fd)


def send(transport, folder, tool, ap, device, inode, locks, check, publish, *, legacy, writer, commit=None):
    command = transport.build_odin_boot_only_command(tool.path, ap.path, device)
    require(not legacy or folder.name == 'restore', 'legacy is recovery only')
    with bound_node(device, inode) as node:
        fds = (*locks, tool.descriptor, node, ap.descriptor)
        prefix = command[:1] if legacy else view(tool, device, node, ap)
        census(prefix, folder, check, fds, device)
        if folder.name == 'restore' and writer is None:
            spend(folder.parent, 24)  # a fresh recover attempt needs new streams
        argv = (['/bin/sh', '-ec', EXEC, 'verify', *command] if legacy else
                [*view(tool, device, node, ap, transfer=True), *command[1:]])

        def launch():
            current = dict(check(), launch=FORMAT)
            publish(folder/'intent.json', current)
            try:
                check()
                if commit:
                    commit(current)
            except (Exception, KeyboardInterrupt) as exc:
                raise DispatchRefused('stopped before transfer') from exc

        capture_transfer(bounded(argv, 240), folder, timeout=240, maximum=8 << 20, env=ENV,
                         fd=fds[0], locks=fds[1:], before_spawn=launch, writer=writer)


def spend(folder, keep):
    """Release only the next restore stage, always from this run's allocation."""
    run = folder.parent if folder.name.startswith('recover-') else folder
    try:
        with os.fdopen(os.open(run/'restore.space', os.O_RDWR | os.O_NOFOLLOW), 'r+b') as space:
            require(os.fstat(space.fileno()).st_nlink == 1, 'indirect reserve')
            if os.fstat(space.fileno()).st_size > keep << 20:
                space.truncate(keep << 20)
    except FileNotFoundError:
        pass  # prior recovery or old owner


@contextmanager
def restore_streams(folder):
    # Reserve the actual output inodes, with zero logical length until use.
    destination = capture.prepare_capture_dir(folder, 'restore')
    writer = capture.RawCaptureWriter(destination, 'odin', stdout_maximum=8 << 20, stderr_maximum=8 << 20)
    try:
        for fd in writer.stream_fds():
            _allocate_stream(fd, 8 << 20)
        yield writer
    finally:
        if not writer.finished:
            for fd in writer.stream_fds():
                try:
                    if os.fstat(fd).st_size == 0:
                        os.ftruncate(fd, 0)  # release unused KEEP_SIZE extents
                finally:
                    os.close(fd)


def storage(folder, owner):
    # Only the same phone's next admission, after no pending owner, can
    # reclaim an abandoned pre-departure allocation.
    require(not os.path.lexists(owner), 'pending owner during reservation')
    for stale in folder.parent.glob('*/restore.space'):
        if stale.parent == folder or stale.resolve() != stale or len(stale.parent.name) != 32:
            continue
        # download.json precedes owner publication. A closed or attempted
        # departure has its own evidence; never touch that history.
        if any((stale.parent/name).exists() for name in ('d0/download.capture.json', 'result.json',
                'candidate/intent.json', 'restore/intent.json')) or any(stale.parent.glob('recover-*')):
            continue
        for name in ('odin.stdout.bin', 'odin.stderr.bin'):
            stream = stale.parent/'restore'/name
            if stream.is_file() and stream.resolve() == stream and stream.stat().st_size == 0:
                stream.unlink()
        stale.unlink()
    space = os.statvfs(folder)
    require(space.f_bavail * space.f_frsize >= 4 << 30 and space.f_favail >= 4096,
            'insufficient free blocks or inodes')
    with (folder/'restore.space').open('xb') as space:
        os.posix_fallocate(space.fileno(), 0, 64 << 20)
        os.fsync(space.fileno())


def check_away(runs, grant, *, before_cue=False):
    """Under the target lease, only explicit operator checks clear earlier stops."""
    checked = grant.get('checked_runs', [])
    require(isinstance(checked, list) and isinstance(grant.get('hands_off', []), list),
            'expected operator lists')
    if not runs.exists():
        return
    for folder in runs.iterdir():
        if folder.name in checked:
            continue
        names = {p.name for p in folder.iterdir()}
        recovered = any(name.startswith('recover-') for name in names)
        if 'result.json' in names:
            result = read(folder/'result.json')
        elif 'download.json' in names:
            # A crash can leave just the bound departure and a later recover().
            result = read(folder/'download.json')
        elif not recovered:
            continue  # preflight only
        else:
            result = {}
        if result.get('attendance') == 'attended':
            continue
        require(not recovered and result.get('status') == 'ANDROID_CLOSED_HEALTHY'
                and (not before_cue or (result.get('arrival') == 'before_cue'
                                        and result.get('return_by') != 'keys')),
                f'operator check required for run {folder.name}')


def registry_table(text):
    table = text.split('\n## Binding Target Registry\n')
    require(len(table) == 2, 'missing or ambiguous registry')
    section = table[1].split('\n## ', 1)[0].strip().split('\n\n', 1)[0]
    header = '| Target | Current state | Binding target contract | Live process |\n| --- | --- | --- | --- |'
    require(section.startswith(header+'\n') and all(r.startswith('| ') for r in section.splitlines()),
            'expected active target table')
    return section


def check_boot(transport, ap, expected, size, *, original=False):
    # This Odin computes the trailer offset from the basename. The parser
    # below requires the 41-byte trailer ending in "  AP.tar\n".
    require(ap.path.name == 'AP.tar.md5', 'invalid AP name')
    payload = transport.read_boot_only_member(ap, label='BOOT', require_deterministic_metadata=not original)
    image = boot.decompress_lz4_stream_python(payload, expected_size=size, maximum=size)
    require(digest(image) == expected, 'BOOT digest mismatch')
    transport.revalidate_pinned_path(ap)
    return dict(name=transport.BOOT_MEMBER, size=len(payload), sha256=digest(payload))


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
    """Refusal in the final callback or failure to create the supervisor."""


def _allocate_stream(fd, limit):
    # Linux FALLOC_FL_KEEP_SIZE reserves blocks without creating any bytes
    # that could be confused with child output after a crash before intent.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.fallocate(fd, 1, ctypes.c_longlong(0), ctypes.c_longlong(limit)):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def capture_transfer(argv, folder, *, timeout, maximum, env, fd, before_spawn, locks=(), writer=None):
    """Keep the transfer's lock and output alive independently of the parent."""
    prepared = writer is not None
    if prepared:
        require(writer.capture_dir == folder, 'foreign restore streams')
        writer.started = time.monotonic()
        writer.argv0_name = 'odin4'
    else:
        writer = capture.RawCaptureWriter(folder, 'odin', stdout_maximum=maximum,
                                         stderr_maximum=maximum, argv0_name=Path(argv[0]).name)
    streams = writer.stream_fds()
    code = failure = None
    timed_out = exceeded = False
    done, live = os.pipe()
    try:
        if not prepared:
            for stream in streams:
                _allocate_stream(stream, maximum)
        before_spawn()
        # Output stays on disk. Only the sandbox lifetime uses a pipe:
        # a killed timeout is not proof that its sandbox has exited.
        if '/usr/bin/bwrap' in argv:
            i = argv.index('/usr/bin/bwrap') + 1
            argv = [*argv[:i], '--sync-fd', str(live), *argv[i:]]
        try:
            child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=streams[0], stderr=streams[1],
                                     env=env, pass_fds=(fd, *locks, live), start_new_session=True)
        except OSError as exc:
            raise DispatchRefused('could not start transfer supervisor') from exc
        os.close(live)
        live = None
        deadline = time.monotonic()+timeout
        while child.poll() is None:
            remaining = deadline-time.monotonic()
            timed_out = remaining <= 0
            exceeded = max(writer.current_sizes()) > maximum
            if timed_out or exceeded:
                capture._terminate(child)
                break
            try:
                child.wait(timeout=min(remaining, 0.25))
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                continue
        code = child.returncode
        if not select.select([done], [], [], max(0, deadline-time.monotonic()))[0] or os.read(done, 1):
            raise TimeoutError('transfer still live after supervisor exit')
    except BaseException as exc:
        failure = type(exc).__name__
        raise
    finally:
        if live is not None:
            os.close(live)
        os.close(done)
        sizes = writer.current_sizes()
        exceeded |= max(sizes) > maximum
        writer.stdout_size, writer.stderr_size = (min(n, maximum) for n in sizes)
        for stream, size in zip(streams, sizes):
            os.ftruncate(stream, min(size, maximum))
        writer.finalize(returncode=code, timed_out=timed_out, output_exceeded=exceeded,
                        producer_error_type=failure)


def _local_rejection(attempt, ap):
    try:
        raw = capture.load_handle(attempt/'odin.capture.json')
        if raw.timed_out or raw.output_exceeded:
            return False
        out = capture.read_stdout(raw, maximum=8 << 20)
        err = capture.read_stderr(raw, maximum=8 << 20)
        if raw.producer_error_type == DispatchRefused.__name__:
            return raw.returncode is None and not out and not err
        intent = read(attempt/'intent.json')
        if 'launch' in intent:
            # Only the marked producer guarantees that exec requires stdout.
            # Keep setup diagnostics separate from an Odin transcript.
            setup = (raw.returncode in (1, 126, 127) and len(err.splitlines()) == 1
                     and err.startswith((b'bwrap: ', b'timeout: failed to execute process: ')))
            return (intent['launch'] == FORMAT and raw.producer_error_type is None
                    and raw.returncode is not None and not out and (not err or setup))
        return (not err and raw.returncode == 1 and raw.producer_error_type is None
                and out == b'Reboot into normal mode\nFail parse '+os.fsencode(ap['path'])+b'\n')
    except (OSError, ValueError, capture.RawCaptureError):
        return False


def _unused_restore(folder, ap):
    """Only a proved local rejection leaves a published restore intent unused."""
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
