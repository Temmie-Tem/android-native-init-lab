"""Target-independent checks for the two lean BOOT owners. No device selection."""
from contextlib import contextmanager
import ctypes
import fcntl
import os
from pathlib import Path
import subprocess
import time

import device_action_raw_capture_v1 as capture
import s22plus_boot_verify as boot
from s22plus_native_records_v3 import digest, read, require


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
    """Only raised by the raw writer's callback before it can spawn a child."""


def _allocate_stream(fd, limit):
    # Linux FALLOC_FL_KEEP_SIZE reserves blocks without creating any bytes
    # that could be confused with child output after a crash before intent.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.fallocate(fd, 1, ctypes.c_longlong(0), ctypes.c_longlong(limit)):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def capture_transfer(argv, folder, *, timeout, maximum, env, fd, before_spawn):
    """Keep the transfer's lock and output alive independently of the parent."""
    writer = capture.RawCaptureWriter(folder, 'odin', stdout_maximum=maximum,
                                     stderr_maximum=maximum, argv0_name=Path(argv[0]).name)
    streams = writer.stream_fds()
    code = failure = None
    timed_out = exceeded = False
    try:
        for stream in streams:
            _allocate_stream(stream, maximum)
        before_spawn()
        # A pipe would lose its reader on owner death. A failed write in the
        # parent could also terminate the tool during a partition transfer.
        child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=streams[0], stderr=streams[1],
                                 env=env, pass_fds=(fd,), start_new_session=True)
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
    except BaseException as exc:
        failure = type(exc).__name__
        raise
    finally:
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
        if raw.timed_out or raw.output_exceeded or capture.read_stderr(raw, maximum=8 << 20):
            return False
        out = capture.read_stdout(raw, maximum=8 << 20)
        if raw.producer_error_type == DispatchRefused.__name__:
            return raw.returncode is None and not out
        return (raw.returncode == 1 and raw.producer_error_type is None
                and out == b'Reboot into normal mode\nFail parse '+os.fsencode(ap['path'])+b'\n')
    except (OSError, ValueError, capture.RawCaptureError):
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
