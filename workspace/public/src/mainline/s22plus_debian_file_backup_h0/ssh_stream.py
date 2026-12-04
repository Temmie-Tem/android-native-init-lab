"""Receive a single archive from a route-bound SSH process. No device discovery."""
import hashlib
import os
from pathlib import Path
import selectors
import signal
import subprocess
import time

MAX_BYTES = 8 << 30


def remaining(deadline):
    left = deadline - time.clock_gettime(time.CLOCK_BOOTTIME)
    if left <= 0:
        raise TimeoutError('archive deadline')
    return left


def receive(argv, folder, deadline, *, maximum=MAX_BYTES):
    """Caller binds the connected peer and SSH keys. Keep any partial privately."""
    if not 0 < maximum <= MAX_BYTES:
        raise ValueError('archive limit')
    remaining(deadline)
    folder = Path(folder)
    digest = hashlib.sha256()
    total = 0
    with open_private(folder/'ssh.stderr') as log, open_private(folder/'archive.partial') as dst:
        with subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=log, close_fds=True, start_new_session=True) as child:
            try:
                with selectors.DefaultSelector() as poll:
                    poll.register(child.stdout, selectors.EVENT_READ)
                    while True:
                        if not poll.select(remaining(deadline)):
                            raise TimeoutError('archive stream stalled')
                        data = os.read(child.stdout.fileno(), min(1 << 20, maximum-total+1))
                        if not data:
                            break
                        if total + len(data) > maximum:
                            raise ValueError('archive exceeds limit')
                        dst.write(data)
                        digest.update(data)
                        total += len(data)
                if child.wait(timeout=remaining(deadline)) or not total:
                    raise ValueError('SSH exit or empty archive')
                dst.flush()
                os.fsync(dst.fileno())
                remaining(deadline)
            finally:
                if child.poll() is None:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    child.wait()
    return total, digest.hexdigest()


def open_private(path):
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC
    return os.fdopen(os.open(path, flags, 0o600), 'wb')
