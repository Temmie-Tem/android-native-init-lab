"""Receive only the FYG8 printk interface. No protocol decoder or control path."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import select
import stat
import termios
import time
import tty

PRIVATE = Path(__file__).resolve().parents[5]/"private"
LIMIT = 64 << 20
GONE = {errno.ENOENT, errno.ENODEV, errno.ENXIO, errno.EIO}
UDEV_GRACE = 5.0


def identify(node, port, serial):
    interface = (node/"device").resolve(strict=True)
    device = interface.parent
    if interface.name != port + ":1.2" or device.name != port:
        return None
    expected = {device/"idVendor": "1d6b", device/"idProduct": "0104",
                device/"serial": serial, device/"product": "G0Q RAM Canary",
                interface/"bInterfaceNumber": "02", interface/"bInterfaceClass": "02",
                interface/"bInterfaceSubClass": "02"}
    if any(path.read_text().strip() != value for path, value in expected.items()):
        return None
    if (interface/"driver").resolve(strict=True).name != "cdc_acm":
        return None
    major, minor = (node/"dev").read_text().split(":")
    return node.name, os.makedev(int(major), int(minor)), device.stat().st_ino


def discover(port, serial, root=Path("/sys/class/tty")):
    found = []
    for node in root.glob("ttyACM[0-9]*"):
        try:
            match = identify(node, port, serial)
        except OSError as exc:
            if exc.errno not in GONE:
                raise
            continue
        if match:
            found.append(match)
    if len(found) > 1:
        raise ValueError("ambiguous ACM console")
    return found[0] if found else None


def connect(port, serial, *, cancelled=lambda: False, grace=None):
    match = discover(port, serial)
    if not match or cancelled():
        return None
    # The tty can precede udev's permissions. Never retry a cached tty name
    # after a disconnect or carry the old generation's timer into a new one.
    if grace is None:
        grace = {}
    while True:
        try:
            fd = os.open("/dev/" + match[0], os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK | os.O_NOFOLLOW)
            break
        except PermissionError:
            until = grace.setdefault(match, boottime() + UDEV_GRACE)
            left = until - boottime()
            if left <= 0 or cancelled():
                raise
            time.sleep(min(0.05, left))
            if discover(port, serial) != match:
                return None
            if cancelled() or boottime() >= until:
                raise
    try:
        info = os.fstat(fd)
        if (not stat.S_ISCHR(info.st_mode) or info.st_rdev != match[1] or
                discover(port, serial) != match):
            raise OSError(errno.ENODEV, "ACM changed during open")
        if cancelled():
            raise OSError(errno.ENODEV, "ACM observation ended")
        tty.setraw(fd, termios.TCSANOW)  # Never flush the first burst.
        return fd
    except BaseException:
        os.close(fd)
        raise


@contextmanager
def capture(folder):
    if folder.resolve() != folder or not folder.is_relative_to(PRIVATE):
        raise ValueError("private output only")
    folder.mkdir(mode=0o700, exist_ok=True)
    name = datetime.now(timezone.utc).strftime("printk-%Y%m%dT%H%M%S.%fZ.log")
    with (folder/name).open("xb") as log:
        os.fchmod(log.fileno(), 0o400)
        directory = os.open(folder, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(directory)
            yield log
        finally:
            os.close(directory)
            log.flush()
            os.fsync(log.fileno())


def record(log, chunk):
    if log.tell() + len(chunk) > LIMIT:
        raise ValueError("console byte limit")
    log.write(chunk)
    log.flush()
    os.fsync(log.fileno())


def follow(opener, log, deadline, *, clock=time.monotonic, stopped=lambda: False, disconnected=lambda: None):
    fd = None
    try:
        while not stopped() and (left := deadline - clock()) > 0:
            try:
                if fd is None:
                    fd = opener()
                    left = deadline - clock()
                    if stopped() or left <= 0:
                        break
                if fd is not None:
                    if not select.select([fd], [], [], min(left, 0.25))[0]:
                        continue
                    if stopped() or clock() >= deadline:
                        break
                    data = os.read(fd, 16384)
                    if not data:
                        raise OSError(errno.ENODEV, "EOF")
                else:
                    time.sleep(min(left, 0.1))
                    continue
            except BlockingIOError:
                continue
            except (OSError, termios.error) as exc:
                if exc.args[0] not in GONE:
                    raise
                if fd is not None:
                    os.close(fd)
                    fd = None
                    disconnected()
                time.sleep(min(left, 0.1))
                continue
            record(log, data)
    finally:
        if fd is not None:
            os.close(fd)
    return log.tell()


def boottime():
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def diagnostic(folder, port, serial, deadline, stop):
    """One optional stream. The result never enters the authenticated decoder."""
    if not re.fullmatch(r"\d+-\d+(?:\.\d+)*", port) or not serial:
        raise ValueError("unbound ACM identity")
    if not 0 < deadline - boottime() <= 72*3600+3300:
        raise ValueError("invalid ACM window")
    if stop.is_set():
        return
    log = None
    grace = {}
    result = {"diagnostic_only": True, "status": "ERROR", "bytes": 0,
              "start_boottime": boottime(), "deadline_boottime": deadline,
              "opens": 0, "disconnects": 0}

    def opener():
        fd = connect(port, serial, grace=grace, cancelled=lambda: stop.is_set() or boottime() >= deadline)
        if fd is not None:
            result["opens"] += 1
        return fd

    def lost():
        result["disconnects"] += 1

    try:
        with capture(folder) as log:
            result["log"] = Path(log.name).name
            count = follow(opener, log, deadline, clock=boottime,
                           stopped=stop.is_set, disconnected=lost)
        result["status"] = "DATA" if count else ("SILENT" if result["opens"] else "ABSENT")
    except Exception as exc:
        result["error"] = type(exc).__name__
    result["end_boottime"] = boottime()
    if log is not None:
        path = Path(log.name)
        result["bytes"] = path.stat().st_size
        with path.open("rb") as stream:
            result["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    if folder.resolve() == folder and folder.is_relative_to(PRIVATE):
        with (folder/"result.json").open("x") as out:
            os.fchmod(out.fileno(), 0o400)
            json.dump(result, out, sort_keys=True)
            out.flush()
            os.fsync(out.fileno())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", help="exact Linux USB topology, e.g. 1-2.3")
    parser.add_argument("serial_file", type=Path, help="private expected gadget serial")
    parser.add_argument("seconds", type=int)
    args = parser.parse_args()
    serial = args.serial_file.read_text().strip()
    if (not re.fullmatch(r"\d+-\d+(?:\.\d+)*", args.port) or not serial or
            not 1 <= args.seconds <= 46500):
        parser.error("invalid port, serial or duration")
    os.umask(0o077)
    with capture(PRIVATE/"raw-logs/acm") as stream:
        print(stream.name, flush=True)
        deadline = boottime()+args.seconds
        grace = {}
        count = follow(lambda: connect(args.port, serial, grace=grace, cancelled=lambda: boottime() >= deadline),
                       stream, deadline, clock=boottime)
    print("console bytes", count)
