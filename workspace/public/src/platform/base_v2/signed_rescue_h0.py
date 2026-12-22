"""FYG8 file-only release and repair model. No installer or device interface."""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


TARGET = "SM-S906N/g0q/S906NKSS7FYG8"
SLOTS = {"a": "b", "b": "a"}  # Logical native_data roots only.
LIMIT = {"BOOT": 96 << 20, "RECOVERY": 100 << 20}
COMPONENTS = ("image", "kernel", "dtb", "modules", "initramfs")


def _read(path: Path, limit: int) -> bytes:
    # Linux O_PATH pins the inode without opening a device or waiting on a FIFO.
    fd = os.open(path, os.O_PATH | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
            raise ValueError("expected bounded regular file")
        with open(f"/proc/self/fd/{fd}", "rb") as stream:
            data = stream.read(info.st_size + 1)
        if len(data) != info.st_size:
            raise ValueError("file length changed")
        return data
    finally:
        os.close(fd)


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


def verify(folder: Path, key: Ed25519PublicKey, role: str, slot: str) -> tuple[Release, bytes]:
    """Check a complete fixture against an independently supplied key and destination."""
    if not ((role == "BOOT" and slot in SLOTS) or (role == "RECOVERY" and slot == "ram")):
        raise ValueError("invalid destination")
    names = COMPONENTS + (("root",) if role == "BOOT" else ("abl_dtb", "recovery_dtbo"))
    if set(os.listdir(folder)) != {*names, "manifest", "signature"}:
        raise ValueError("unexpected or missing file")
    raw = _read(folder / "manifest", 4096)
    try:
        key.verify(_read(folder / "signature", 64), raw)
    except InvalidSignature as exc:
        raise ValueError("bad signature") from exc

    doc = json.loads(raw)
    if not isinstance(doc, dict):
        raise ValueError("expected manifest")
    generation = _generation(doc.get("generation"))
    rollback = doc.get("rollback")
    if rollback is not None and (role != "BOOT" or not isinstance(rollback, str)
                                 or not re.fullmatch("[0-9a-f]{64}", rollback)):
        raise ValueError("invalid rollback identity")

    # Reconstruct from fixed names and actual bytes. Exact encoding also rejects
    # duplicate fields, extra keys, alternate types and noncanonical JSON.
    expected = dict(format="FYG8-rescue-h0-v1", state_schema=1, target=TARGET,
                    role=role, slot=slot, generation=generation, rollback=rollback, files={})
    image = _read(folder / "image", LIMIT[role])
    for name in names:
        data = image if name == "image" else _read(folder / name, LIMIT[role])
        expected["files"][name] = [len(data), sha256(data).hexdigest()]
    if raw != json.dumps(expected, sort_keys=True, separators=(",", ":")).encode("ascii"):
        raise ValueError("manifest or content mismatch")
    return Release(sha256(raw).hexdigest(), slot, generation, rollback), image


def _check_readback(source, readback, key, release, image):
    for name in ("image", "root"):
        if (source / name).samefile(readback / name):
            raise ValueError("aliased readback")
    installed, observed = verify(readback, key, "BOOT", release.slot)
    if installed != release or observed != image:
        raise ValueError("pair readback mismatch")


def stage_root(folder: Path, readback: Path, key: Ed25519PublicKey,
               good: Release, floor: int) -> Release:
    """Return the proposed pending identity only. No BOOT install or promotion."""
    if good.slot not in SLOTS or _generation(good.generation) > _generation(floor):
        raise ValueError("inconsistent active pair")
    candidate, image = verify(folder, key, "BOOT", SLOTS[good.slot])
    if candidate.generation <= floor or candidate.rollback != good.identity:
        raise ValueError("stale update or wrong rollback pair")
    _check_readback(folder, readback, key, candidate, image)
    return candidate


@dataclass
class Rescue:
    """Trusted snapshot at first rescue entry. No persistent state in this model."""
    pending: Release
    good: Release
    floor: int
    attempts: int
    phase: str

    def check_repair(self, source: Path, readback: Path | None, key: Ed25519PublicKey) -> None:
        """Model a single repair and selection check using separately supplied files."""
        if (self.phase != "rescue-pending" or type(self.attempts) is not int or self.attempts != 2
                or self.pending.slot not in SLOTS or self.good.slot != SLOTS[self.pending.slot]
                or self.pending.rollback != self.good.identity
                or _generation(self.pending.generation) != _generation(self.floor)
                or _generation(self.good.generation) >= self.pending.generation):
            raise ValueError("no matched pending rollback")
        release, image = verify(source, key, "BOOT", self.good.slot)
        if release != self.good:
            raise ValueError("not the recorded known-good pair")

        # Intent precedes the simulated cut. Never infer unused intent from bytes.
        self.phase = "repair-spent"
        if readback is None:
            raise ValueError("interrupted repair")
        _check_readback(source, readback, key, release, image)
        self.phase = "pair-verified"
