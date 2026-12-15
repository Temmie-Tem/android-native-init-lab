"""Private, append-only JSON records. Local trusted Linux filesystem."""
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
SCOPE = dict(scope="H0_ARM64_VIRT", device_actions=0, device_authority=False)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def fingerprint(value):
    return sha(encode(value))


def direct(path):
    require(path.is_absolute() and path.resolve() == path, "indirect path")
    return path


def load(path, limit=2 << 20):
    require(direct(path).is_file() and 0 < path.stat().st_size <= limit, "missing or unbounded file")
    data = path.read_bytes()
    require(len(data) <= limit, "oversized input")
    return data


def read(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(pairs) == len(result), "duplicate key")
        return result
    def invalid(_):
        raise ValueError("nonfinite value")
    return json.loads(load(path), object_pairs_hook=unique, parse_constant=invalid)


def label(name):
    require(type(name) is str and re.fullmatch("[a-z][a-z0-9-]{0,39}", name), "expected a simple label")
    return name


def sync(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mkdir(path):
    direct(path).mkdir(mode=0o700)
    sync(path.parent)


def put(path, data, mode=0o400):
    """Publish fully written bytes exactly once, including during a race."""
    direct(path)
    fd, tmp = tempfile.mkstemp(prefix=".part-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), mode)
            os.fsync(f.fileno())
        os.link(tmp, path)
        sync(path.parent)
    finally:
        os.unlink(tmp)


def publish(path, value):
    put(path, encode(value))


@contextmanager
def lock(path, *, wait=False):
    fd = os.open(direct(path), os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY | os.O_CLOEXEC)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield
    finally:
        os.close(fd)
