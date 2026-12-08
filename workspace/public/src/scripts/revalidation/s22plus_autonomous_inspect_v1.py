#!/usr/bin/env python3
"""H0 inspection of the BOOT payload a session candidate actually flashes.

`cycle denycheck` and `cycle review` read the candidate's AP.tar.md5 itself, not the
manifest's sidecar files: the single boot.img.lz4 member is decoded, the boot v4 kernel
member is split into the uniLoader prefix/tail and its embedded Image, DTB and initramfs,
and every concatenated initramfs segment is parsed to EOF the way init/initramfs.c does.
Payloads that cannot be inspected (unknown compression, trailing garbage) are findings.
Nothing here touches a device.
"""
from __future__ import annotations

import bz2
import gzip
import hashlib
import lzma
import re
import stat
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import s22plus_boot_verify as bv  # noqa: E402

CPIO_MAGICS = (b'070701', b'070702')
# Compression the kernel's initramfs unpacker recognizes; each is decoded here or refused.
COMPRESSION = ((b'\x1f\x8b', 'gzip'), (b'\xfd7zXZ\x00', 'xz'), (b'\x28\xb5\x2f\xfd', 'zstd'),
               (b'\x02\x21\x4c\x18', 'lz4'), (b'\x04\x22\x4d\x18', 'lz4'), (b'BZh', 'bzip2'),
               (b'\x5d\x00\x00', 'lzma'), (b'\x89LZO', 'lzo'))
MAX_OUTPUT = 512 << 20
SEANDROID = b'SEANDROIDENFORCE'
MAX_DEPTH = 2
# Storage, partition and fuse related kernel configuration (reported for the storage review).
STORAGE_CONFIG = re.compile(
    r'^CONFIG_(SCSI_UFS[A-Z0-9_]*|UFS[A-Z0-9_]*|PHY_QCOM_QMP_UFS|NVMEM_QCOM[A-Z0-9_]*|QCOM_QFPROM[A-Z0-9_]*|'
    r'MMC[A-Z0-9_]*|MTD[A-Z0-9_]*|BLK_DEV_SD|CHR_DEV_SG|BLK_DEV_BSG[A-Z0-9_]*|RPMB[A-Z0-9_]*|SCSI_SCAN_ASYNC|'
    r'QCOM_SCM[A-Z0-9_]*|NVMEM)=(y|m|.+)$')
# The SM8450 UFS host controller register block (base of ufshc@1d84000). Text forms and the 64-bit
# little-endian constant; the bare 4-byte form matches at random in large binaries and is not listed.
UFS_MMIO = (b'1d84000', struct.pack('<Q', 0x1d84000))
DT_STORAGE = re.compile(rb'(ufshc@[0-9a-f]+|qfprom@[0-9a-f]+|sdhci@[0-9a-f]+|ufsphy@[0-9a-f]+)')


class InspectError(ValueError):
    """The payload cannot be inspected; treat as a mechanical failure."""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def compression_of(data):
    for magic, kind in COMPRESSION:
        if data.startswith(magic):
            return kind
    return None


def decode_stream(kind, data):
    """Decode one compressed stream at the start of data; returns (output, consumed)."""
    if kind == 'gzip':
        engine = zlib.decompressobj(31)
        out = engine.decompress(data, MAX_OUTPUT)
        if not engine.eof or engine.unconsumed_tail:
            raise InspectError('gzip stream is truncated or exceeds the output bound')
        return out, len(data) - len(engine.unused_data)
    if kind in ('xz', 'lzma'):
        engine = lzma.LZMADecompressor(format=lzma.FORMAT_XZ if kind == 'xz' else lzma.FORMAT_ALONE)
        out = engine.decompress(data, MAX_OUTPUT)
        if not engine.eof:
            raise InspectError('%s stream is truncated or exceeds the output bound' % kind)
        return out, len(data) - len(engine.unused_data)
    if kind == 'bzip2':
        engine = bz2.BZ2Decompressor()
        out = engine.decompress(data, MAX_OUTPUT)
        if not engine.eof:
            raise InspectError('bzip2 stream is truncated or exceeds the output bound')
        return out, len(data) - len(engine.unused_data)
    if kind == 'zstd':
        try:
            from compression import zstd
        except ImportError as error:
            raise InspectError('zstd payload cannot be inspected on this host') from error
        engine = zstd.ZstdDecompressor()
        out = engine.decompress(data, MAX_OUTPUT)
        if not engine.eof:
            raise InspectError('zstd stream is truncated or exceeds the output bound')
        return out, len(data) - len(engine.unused_data)
    if kind == 'lz4':
        # The whole remainder must be one LZ4 stream (no concatenation is accepted).
        try:
            return bv.decompress_lz4_stream_python(data, maximum=MAX_OUTPUT), len(data)
        except bv.BootVerifyError as error:
            raise InspectError('lz4 payload: %s' % error) from error
    raise InspectError('%s payload cannot be inspected' % kind)


def cpio_archive(raw, origin):
    """One newc archive at origin up to and including its TRAILER!!!; returns (entries, end).

    newc padding is relative to the archive start (the kernel restarts its header count per segment).
    """
    entries, rel = [], 0

    def align(value):
        return (value + 3) & ~3
    while True:
        pos = origin + rel
        if raw[pos:pos + 6] not in CPIO_MAGICS or pos + 110 > len(raw):
            raise InspectError('newc archive is not terminated at offset %d' % pos)
        try:
            fields = [int(raw[pos + 6 + i * 8:pos + 14 + i * 8], 16) for i in range(13)]
        except ValueError as error:
            raise InspectError('invalid newc header at offset %d' % pos) from error
        mode, size, namesize = fields[1], fields[6], fields[11]
        if namesize < 1 or pos + 110 + namesize > len(raw):
            raise InspectError('invalid newc name at offset %d' % pos)
        name = raw[pos + 110:pos + 110 + namesize - 1].decode('utf-8', 'replace')
        start = origin + align(rel + 110 + namesize)
        if start + size > len(raw):
            raise InspectError('truncated newc member %s' % name)
        data = raw[start:start + size]
        rel = align(start - origin + size)
        if name == 'TRAILER!!!':
            return entries, min(origin + rel, len(raw))
        entries.append(dict(name=name, mode=mode, rdev=(fields[9], fields[10]), data=data))


def initramfs_entries(raw, *, depth=0):
    """Every member of every concatenated segment, to EOF, as init/initramfs.c unpacks them.

    A segment is a newc archive, zero padding, or one compressed stream that decodes to
    newc archives and zero padding. Anything else is trailing garbage.
    """
    entries, segments, pos = [], [], 0
    while pos < len(raw):
        if raw[pos:pos + 6] in CPIO_MAGICS:
            part, end = cpio_archive(raw, pos)
            entries.extend(part)
            segments.append(dict(kind='newc', offset=pos, members=len(part)))
            pos = end
        elif raw[pos] == 0:
            nonzero = next((i for i in range(pos, len(raw)) if raw[i]), len(raw))
            pos = nonzero
        else:
            kind = compression_of(raw[pos:pos + 8])
            if kind is None:
                raise InspectError('non-zero trailing data at offset %d' % pos)
            if depth >= 1:
                raise InspectError('compressed segment inside a decompressed initramfs segment at %d' % pos)
            out, used = decode_stream(kind, raw[pos:])
            inner, inner_segments = initramfs_entries(out, depth=depth + 1)
            entries.extend(inner)
            segments.append(dict(kind=kind, offset=pos, consumed=used, segments=inner_segments))
            pos += used
    return entries, segments


def expand(name, data, *, depth=0):
    """A member and anything nested in it that a loader could unpack; refuses what cannot be read."""
    rows = [(name, data)]
    kind = compression_of(data[:8])
    if kind is not None:
        if depth >= MAX_DEPTH:
            raise InspectError('%s nests compressed payloads too deep' % name)
        out, used = decode_stream(kind, data)
        if any(data[used:]):
            raise InspectError('%s has data after its %s stream' % (name, kind))
        rows.extend(expand(name + '#' + kind, out, depth=depth + 1))
    elif data[:6] in CPIO_MAGICS:
        if depth >= MAX_DEPTH:
            raise InspectError('%s nests archives too deep' % name)
        inner, _ = initramfs_entries(data, depth=1)
        for entry in inner:
            rows.extend(expand(name + '#' + entry['name'], entry['data'], depth=depth + 1))
    return rows


def elf_modules(data):
    """Relocatable AArch64 ELF objects (kernel modules), embedded ones included: (offset, bytes)."""
    found = []
    for match in re.finditer(rb'\x7fELF\x02\x01', data):
        start = match.start()
        if start + 64 > len(data):
            continue
        e_type, e_machine = struct.unpack_from('<HH', data, start + 16)
        if e_type != 1 or e_machine != 183:
            continue
        e_shoff, = struct.unpack_from('<Q', data, start + 40)
        e_shentsize, e_shnum = struct.unpack_from('<HH', data, start + 58)
        end = start + e_shoff + e_shentsize * e_shnum
        if e_shentsize != 64 or not e_shnum or end > len(data):
            continue
        found.append((start, data[start:end]))
    return found


def unpack_boot(ap_bytes):
    """AP.tar.md5 -> its single boot.img.lz4 -> boot v4 sections. Raises InspectError."""
    try:
        meta, frame = bv.parse_ap_tar_md5(ap_bytes, require_deterministic_metadata=False)
        image = bv.decompress_lz4_stream_python(frame, maximum=MAX_OUTPUT)
        boot = bv.parse_boot_v4(image)
    except bv.BootVerifyError as error:
        raise InspectError('BOOT payload: %s' % error) from error
    tail = boot.opaque_tail
    footer = None
    if any(tail):
        try:
            footer = bv.parse_avb_footer(image)
        except bv.BootVerifyError as error:
            raise InspectError('data after the boot signature is not an AVB footer: %s' % error) from error
        start = boot.header['signature_end']
        if image[start:start + len(SEANDROID)] == SEANDROID:
            # Samsung's marker after the boot signature, inside AVB original_image_size.
            if footer['original_image_size'] != start + len(SEANDROID):
                raise InspectError('AVB original size does not end at the SEANDROIDENFORCE marker')
            start += len(SEANDROID)
        allowed = (footer['vbmeta_offset'], footer['vbmeta_offset'] + footer['vbmeta_size'])
        for offset in range(start, len(image) - 64, 1 << 16):
            chunk = image[offset:min(offset + (1 << 16), len(image) - 64)]
            if not any(chunk):
                continue
            for i, byte in enumerate(chunk):
                if byte and not allowed[0] <= offset + i < allowed[1]:
                    raise InspectError('non-zero data after the boot signature outside AVB vbmeta at %d'
                                       % (offset + i))
    return dict(member=meta['member'], tar_md5=meta['tar_md5'], header=boot.header, kernel=boot.kernel,
                ramdisk=boot.ramdisk, signature_sha256=sha256(boot.signature), avb=footer,
                image_sha256=sha256(image))


def locate(kernel, blobs):
    """Each named blob exactly once in the boot kernel member, non-overlapping, zero gaps between."""
    findings, places = [], {}
    for name, blob in blobs.items():
        if not blob:
            findings.append('%s is empty' % name)
            continue
        at = kernel.find(blob)
        if at < 0:
            findings.append('%s is not embedded in the flashed kernel member' % name)
            continue
        if kernel.find(blob, at + 1) >= 0:
            findings.append('%s is embedded more than once' % name)
        places[name] = (at, at + len(blob))
    ordered = sorted(places.items(), key=lambda item: item[1])
    for (left, (_, end)), (right, (start, _)) in zip(ordered, ordered[1:]):
        if start < end:
            findings.append('%s overlaps %s' % (left, right))
        elif any(kernel[end:start]):
            findings.append('non-zero bytes between %s and %s' % (left, right))
    loader = b''
    if ordered and not findings:
        loader = kernel[:ordered[0][1][0]] + kernel[ordered[-1][1][1]:]
    return dict(offsets={k: list(v) for k, v in places.items()}, loader_bytes=len(loader),
                loader_sha256=sha256(loader) if loader else None), findings


def ikconfig(image):
    """The kernel's own embedded .config (CONFIG_IKCONFIG), or None."""
    at = image.find(b'IKCFG_ST')
    if at < 0:
        return None
    engine = zlib.decompressobj(31)
    try:
        text = engine.decompress(image[at + 8:at + 8 + (4 << 20)])
    except zlib.error:
        return None
    if not engine.eof or engine.unused_data[:8] != b'IKCFG_ED':
        return None
    return text.decode('utf-8', 'replace')


def config_values(text):
    values = {}
    for line in (text or '').splitlines():
        if line.startswith('CONFIG_') and '=' in line:
            key, value = line.split('=', 1)
            values[key] = value
        elif line.startswith('# CONFIG_') and line.endswith(' is not set'):
            values[line[2:-len(' is not set')]] = 'n'
    return values


def config_diff(base, candidate):
    left, right = config_values(base), config_values(candidate)
    lines = []
    for key in sorted(set(left) | set(right)):
        a, b = left.get(key, 'n'), right.get(key, 'n')
        if a != b:
            lines.append('%s: %s -> %s' % (key, a, b))
    return lines


def storage_config(text):
    rows = []
    for line in (text or '').splitlines():
        match = STORAGE_CONFIG.match(line)
        if match and match.group(2) in ('y', 'm'):
            rows.append(line)
    return rows


def block_nodes(entries):
    return [dict(name=e['name'], major=e['rdev'][0], minor=e['rdev'][1]) for e in entries if stat.S_ISBLK(e['mode'])]


def ufs_mmio(name, data):
    return [dict(file=name, pattern=p.hex() if not p.isascii() or not p.isalnum() else p.decode(), count=data.count(p))
            for p in UFS_MMIO if p in data]


def dt_storage_nodes(dtb):
    return sorted({m.decode() for m in DT_STORAGE.findall(dtb or b'')})
