"""FYG8 file-only release and repair model. No installer or device interface."""
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import struct

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


TARGET = "SM-S906N/g0q/S906NKSS7FYG8"
SLOTS = {"a": "b", "b": "a"}  # Logical native_data roots only.
LIMIT = {"BOOT": 96 << 20, "RECOVERY": 100 << 20}
COMPONENTS = ("image", "kernel", "dtb", "modules", "initramfs")


@contextmanager
def _directory(folder):
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        yield fd
    finally:
        os.close(fd)


@contextmanager
def _pin(directory, name):
    # O_PATH never opens a device for data or waits on a FIFO.
    fd = os.open(name, os.O_PATH | os.O_NOFOLLOW, dir_fd=directory)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("expected private regular file")
        yield fd
    finally:
        os.close(fd)


def _read(fd, limit):
    size = os.fstat(fd).st_size
    if not 0 < size <= limit:
        raise ValueError("invalid file length")
    with open(f"/proc/self/fd/{fd}", "rb") as stream:
        data = stream.read(size + 1)
    if len(data) != size:
        raise ValueError("file length changed")
    return data


def _publish_once(directory, name, data):
    # The operation directory is pre-existing, trusted and stable across restarts.
    try:
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=directory)
    except FileExistsError as exc:
        raise ValueError(f"{name} already exists") from exc
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(fd)
    os.fsync(directory)


@dataclass(frozen=True)
class Release:
    identity: str  # Digest of the entire signed manifest, including the root.
    slot: str
    generation: int
    rollback: str | None


def _generation(value):
    if type(value) is not int or not 0 < value < 2**64:
        raise ValueError("invalid generation")
    return value


def _signed_release(raw, signature, key):
    try:
        key.verify(signature, raw)
    except InvalidSignature as exc:
        raise ValueError("bad signature") from exc
    doc = json.loads(raw)
    if not isinstance(doc, dict) or doc.get("target") != TARGET:
        raise ValueError("expected FYG8 manifest")
    generation = _generation(doc.get("generation"))
    rollback = doc.get("rollback")
    if rollback is not None and (doc.get("role") != "BOOT" or not isinstance(rollback, str)
                                 or not re.fullmatch("[0-9a-f]{64}", rollback)):
        raise ValueError("invalid rollback identity")
    return Release(sha256(raw).hexdigest(), doc.get("slot"), generation, rollback)


def _sections(image, role):
    """Return the uniLoader extent and the two ABL-facing v2 sections."""
    page = 4096
    def aligned(size):
        return (size + page - 1) // page * page

    if len(image) < page or image[:8] != b"ANDROID!":
        raise ValueError("carrier header")
    size = struct.unpack_from("<I", image, 8)[0]
    version = struct.unpack_from("<I", image, 40)[0]
    end = page + size
    if not size or end > len(image):
        raise ValueError("loader extent")
    after = page + aligned(size)
    sections = {}
    if role == "BOOT":
        ramdisk, _, header = struct.unpack_from("<III", image, 12)
        signature = struct.unpack_from("<I", image, 1580)[0]
        if version != 4 or header != 1584 or after + aligned(ramdisk) + signature > len(image):
            raise ValueError("BOOT v4 layout")
    else:
        ramdisk, _, second = struct.unpack_from("<III", image, 16)
        overlay, offset, header, dtb = struct.unpack_from("<IQII", image, 1632)
        if (version != 2 or header != 1660 or struct.unpack_from("<I", image, 36)[0] != page
                or second or not overlay or not dtb or offset != after + aligned(ramdisk)
                or offset + aligned(overlay) + dtb > len(image)):
            raise ValueError("RECOVERY v2 layout")
        sections = {"recovery_dtbo": (offset, overlay), "abl_dtb": (offset + aligned(overlay), dtb)}
    return page, end, sections


@contextmanager
def _verified(directory, key, role, slot, minimum_recovery=None):
    if not ((role == "BOOT" and slot in SLOTS) or (role == "RECOVERY" and slot == "ram")):
        raise ValueError("invalid destination")
    names = COMPONENTS + (("root",) if role == "BOOT" else ("abl_dtb", "recovery_dtbo"))
    members = (*names, "manifest", "signature")
    if set(os.listdir(directory)) != set(members):
        raise ValueError("unexpected or missing file")
    with ExitStack() as stack:
        fds = {n: stack.enter_context(_pin(directory, n)) for n in members}
        stamps = {n: os.fstat(fd).st_ctime_ns for n, fd in fds.items()}
        raw = _read(fds["manifest"], 4096)
        signature = _read(fds["signature"], 64)
        release = _signed_release(raw, signature, key)
        if role == "RECOVERY" and release.generation < _generation(minimum_recovery):
            raise ValueError("stale recovery")
        image = _read(fds["image"], LIMIT[role])
        start, end, sections = _sections(image, role)
        spans = []
        files = {}
        for name in names:
            data = image if name == "image" else _read(fds[name], LIMIT[role])
            files[name] = [len(data), sha256(data).hexdigest()]
            if name in ("kernel", "dtb", "initramfs"):
                at = image.find(data, start, end)
                if (at < 0 or image.find(data, at + 1, end) >= 0
                        or any(at < b and a < at + len(data) for a, b in spans)):
                    raise ValueError("missing or ambiguous embedded " + name)
                spans.append((at, at + len(data)))
            if name in sections:
                at, size = sections[name]
                if image[at:at + size] != data:
                    raise ValueError("embedded " + name + " mismatch")
        expected = dict(format="FYG8-rescue-h0-v1", state_schema=1, target=TARGET,
                        role=role, slot=slot, generation=release.generation,
                        rollback=release.rollback, files=files)
        if raw != json.dumps(expected, sort_keys=True, separators=(",", ":")).encode("ascii"):
            raise ValueError("manifest or content mismatch")

        # Hold all pins across the second bundle. Check before publishing success.
        yield release, image, signature + raw
        if set(os.listdir(directory)) != set(members):
            raise ValueError("bundle changed")
        for name, fd in fds.items():
            current = os.stat(name, dir_fd=directory, follow_symlinks=False)
            if current.st_ctime_ns != stamps[name] or not os.path.samestat(os.fstat(fd), current):
                raise ValueError("bundle changed")


def verify(folder: Path, key: Ed25519PublicKey, role: str, slot: str, *, minimum_recovery=None):
    """Check a complete fixture against an independently supplied key and destination."""
    with _directory(folder) as directory:
        with _verified(directory, key, role, slot, minimum_recovery) as verified:
            return verified[:2]


def _check_readback(operation, source, readback, key, release, image):
    with _directory(readback) as dest:
        target = os.stat("slot-" + release.slot, dir_fd=operation, follow_symlinks=False)
        if not os.path.samestat(os.fstat(dest), target) or os.path.samestat(os.fstat(source), target):
            raise ValueError("wrong or aliased destination")
        with _verified(dest, key, "BOOT", release.slot) as (installed, observed, _):
            if installed != release or observed != image:
                raise ValueError("pair readback mismatch")
        if not os.path.samestat(target, os.stat("slot-" + release.slot, dir_fd=operation, follow_symlinks=False)):
            raise ValueError("destination changed")


def stage_root(folder: Path, readback: Path, key: Ed25519PublicKey,
               good: Release, floor: int, *, operation: Path) -> Release:
    """Record the verified pending manifest only. No BOOT install or promotion."""
    if good.slot not in SLOTS or _generation(good.generation) > _generation(floor):
        raise ValueError("inconsistent active pair")
    with _directory(operation) as owner, _directory(folder) as source:
        with _verified(source, key, "BOOT", SLOTS[good.slot]) as (candidate, image, signed):
            if candidate.generation <= floor or candidate.rollback != good.identity:
                raise ValueError("stale update or wrong rollback pair")
            _check_readback(owner, source, readback, key, candidate, image)
        _publish_once(owner, "pending", signed)
        return candidate


@dataclass
class Rescue:
    """One pre-existing private directory per operation, shared across callers."""
    pending: Release
    good: Release
    floor: int
    attempts: int
    phase: str
    operation: Path

    def check_repair(self, source: Path, readback: Path | None, key: Ed25519PublicKey) -> None:
        """Model a single repair and selection check using separately supplied files."""
        if (self.phase != "rescue-pending" or type(self.attempts) is not int or self.attempts != 2
                or self.pending.slot not in SLOTS or self.good.slot != SLOTS[self.pending.slot]
                or self.pending.rollback != self.good.identity
                or _generation(self.pending.generation) != _generation(self.floor)
                or _generation(self.good.generation) >= self.pending.generation):
            raise ValueError("no matched pending rollback")
        with _directory(self.operation) as owner, _directory(source) as bundle:
            with _pin(owner, "pending") as fd:
                signed = _read(fd, 4160)
            if _signed_release(signed[64:], signed[:64], key) != self.pending:
                raise ValueError("pending release mismatch")
            with _verified(bundle, key, "BOOT", self.good.slot) as (release, image, _):
                if release != self.good:
                    raise ValueError("not the recorded known-good pair")

                # Even an empty or torn intent excludes every other caller.
                self.phase = "repair-spent"
                _publish_once(owner, "repair-spent", self.pending.identity.encode("ascii"))
                if readback is None:
                    raise ValueError("interrupted repair")
                _check_readback(owner, bundle, readback, key, release, image)
            self.phase = "pair-verified"
