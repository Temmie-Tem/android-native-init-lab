"""Canonical single-BOOT container checks, shared parser semantics frozen for H0."""
from typing import Any
from pathlib import Path
import hashlib
import re
import struct

PAGE = 4096
AP_TRAILER_RE = re.compile(rb"([0-9a-f]{32})  AP\.tar\n")


class BootVerifyError(ValueError):
    pass


def align(value: int, boundary: int) -> int:
    if boundary <= 0 or boundary & (boundary - 1):
        raise BootVerifyError(f"invalid alignment: {boundary}")
    return (value + boundary - 1) // boundary * boundary


def parse_tar_octal(field: bytes, label: str) -> int:
    if field and field[0] & 0x80:
        raise BootVerifyError(f"GNU base-256 tar number forbidden: {label}")
    encoded = field.rstrip(b"\0 ").lstrip(b" ")
    if not encoded:
        return 0
    if any(byte not in b"01234567" for byte in encoded):
        raise BootVerifyError(f"invalid tar octal field: {label}")
    return int(encoded, 8)


def _tar_text(field: bytes, label: str) -> str:
    try:
        return field.split(b"\0", 1)[0].decode("ascii")
    except UnicodeDecodeError as exc:
        raise BootVerifyError(f"non-ASCII tar field: {label}") from exc


def parse_single_boot_tar(
    prefix: bytes, *, require_deterministic_metadata: bool = True
) -> tuple[dict[str, Any], bytes]:
    if len(prefix) % 512:
        raise BootVerifyError("AP tar prefix is not block aligned")
    members: list[dict[str, Any]] = []
    payloads: list[bytes] = []
    offset = 0
    while offset + 512 <= len(prefix):
        header = prefix[offset : offset + 512]
        if header == bytes(512):
            if offset + 1024 > len(prefix) or prefix[offset + 512 : offset + 1024] != bytes(512):
                raise BootVerifyError("AP tar lacks two terminal zero blocks")
            if any(prefix[offset:]):
                raise BootVerifyError("AP tar has data after terminal blocks")
            break
        checksum = parse_tar_octal(header[148:156], "checksum")
        calculated = sum(header[:148]) + 8 * ord(" ") + sum(header[156:])
        if checksum != calculated:
            raise BootVerifyError("tar header checksum mismatch")
        if header[257:263] != b"ustar\0" or header[263:265] != b"00":
            raise BootVerifyError("AP tar is not canonical USTAR")
        name = _tar_text(header[:100], "name")
        path_prefix = _tar_text(header[345:500], "prefix")
        if path_prefix:
            raise BootVerifyError("AP member USTAR prefix must be empty")
        if name != "boot.img.lz4" or name.startswith("/") or ".." in Path(name).parts:
            raise BootVerifyError(f"forbidden AP member: {name!r}")
        if header[156:157] not in (b"0", b"\0") or _tar_text(header[157:257], "linkname"):
            raise BootVerifyError("AP member must be a direct regular file")
        size = parse_tar_octal(header[124:136], "size")
        member = {
            "name": name,
            "size": size,
            "mode": parse_tar_octal(header[100:108], "mode"),
            "uid": parse_tar_octal(header[108:116], "uid"),
            "gid": parse_tar_octal(header[116:124], "gid"),
            "mtime": parse_tar_octal(header[136:148], "mtime"),
            "uname": _tar_text(header[265:297], "uname"),
            "gname": _tar_text(header[297:329], "gname"),
        }
        if require_deterministic_metadata:
            expected_metadata = {
                "mode": 0o644,
                "uid": 0,
                "gid": 0,
                "mtime": 0,
                "uname": "",
                "gname": "",
            }
            for key, expected in expected_metadata.items():
                if member[key] != expected:
                    raise BootVerifyError(
                        f"AP deterministic metadata mismatch: {key}"
                    )
        data_start = offset + 512
        data_end = data_start + size
        padded_end = align(data_end, 512)
        if padded_end > len(prefix) or any(prefix[data_end:padded_end]):
            raise BootVerifyError("AP member is truncated or has nonzero padding")
        members.append(member)
        payloads.append(prefix[data_start:data_end])
        offset = padded_end
    else:
        raise BootVerifyError("AP tar terminal blocks missing")
    if len(members) != 1:
        raise BootVerifyError(f"AP tar requires one member, got {len(members)}")
    return members[0], payloads[0]


def parse_ap_tar_md5(
    data: bytes, *, require_deterministic_metadata: bool = True
) -> tuple[dict[str, Any], bytes]:
    if len(data) < 41:
        raise BootVerifyError("AP is too short for MD5 trailer")
    prefix, trailer = data[:-41], data[-41:]
    match = AP_TRAILER_RE.fullmatch(trailer)
    if match is None:
        raise BootVerifyError("AP MD5 trailer is malformed")
    actual_md5 = hashlib.md5(prefix).hexdigest()
    if match.group(1).decode("ascii") != actual_md5:
        raise BootVerifyError("AP tar MD5 mismatch")
    member, frame = parse_single_boot_tar(
        prefix,
        require_deterministic_metadata=require_deterministic_metadata,
    )
    return {"tar_md5": actual_md5, "member": member}, frame


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def split_boot(boot):
    header = boot[:PAGE]

    def field(offset):
        return struct.unpack_from("<I", header, offset)[0]

    require(header[:8] == b"ANDROID!" and field(36) == PAGE and field(40) == 2
            and field(1644) == 1660 and boot[-64:-60] == b"AVBf",
            "unexpected Android v2 header or footer")
    require(field(24) == 0 and field(1632) == 0, "unexpected second or recovery DTBO")
    offset, parts = PAGE, []
    for size in (field(8), field(16), field(1648)):
        require(size > 0 and offset + size < len(boot) - 64, "invalid member extent")
        parts.append(boot[offset:offset + size])
        offset += (size + PAGE - 1) & -PAGE
    return header, *parts
