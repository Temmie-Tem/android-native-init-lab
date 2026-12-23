"""Read-only model of a one-generation file map. No mapper or device access."""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import struct

BLOCK = 4096
MIB = 1 << 20
GIB = 1 << 30
# The two digests are from a cold synthetic VM fixture. Never provision from an
# unverified input at boot. A new Android boot usually changes the second digest.
MAP_SHA = "c801d68a7f558f282694e47c0c0f245f8dcd14e57ff92905dcb3fa4f26c05c11"
OUTSIDE_SHA = "3ffd83b61b0f52bf69125bddb754f8bc5c28d648b7cea68ccb4e2fcbd72a2b8a"
LAST, MERGED = 1, 0x1000


class Refusal(Exception):
    pass


def check(name, value, limit, ok=None):
    if not (value == limit if ok is None else ok):
        raise Refusal(f"REFUSE check={name} measured={value} limit={limit}")


def regular(path, size):
    # Refuse non-regular files before opening, then recheck the held descriptor.
    origin = path.lstat()
    check("regular_input", stat.S_ISREG(origin.st_mode), True)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        held = os.fstat(fd)
        check("same_input", os.path.samestat(held, origin), True)
        check("fixture_bytes", held.st_size, size)
        return os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise


def spans(rows, size, capacity, lower=0):
    """Input FIEMAP in logical file order and bytes. Return physical intervals."""
    end = 0
    ranges = []
    for i, (logical, physical, length, flags) in enumerate(rows):
        check("file_cursor", logical, end)
        check("nonempty_extent", length, ">0", length > 0)
        check("alignment_remainder", (physical | length) % BLOCK, 0)
        check("unsupported_flag_mask", flags & ~(LAST | MERGED), 0)
        check("last_extent", bool(flags & LAST), i == len(rows) - 1)
        check("before_partition_bytes", max(0, lower - physical), 0)
        check("past_partition_bytes", max(0, physical + length - capacity), 0)
        end += length
        ranges.append((physical, physical + length))
    check("coverage_bytes", end, size)
    ranges.sort()
    for (_, stop), (start, _) in zip(ranges, ranges[1:]):
        check("overlap_bytes", max(0, stop - start), 0)
    return ranges


def inside(ranges, offset, length):
    # One nonempty 4 KiB-aligned data request per interval. Splitting precedes
    # admission. Flush is a separate operation and has no range.
    return (length > 0 and not (offset | length) % BLOCK and
            any(a <= offset and length <= b - offset for a, b in ranges))


def verify(record, disk):
    with regular(record, MIB) as f:
        raw = f.read()
    check("sealed_map_sha256", hashlib.sha256(raw).hexdigest(), MAP_SHA)
    # Private VM record: 16-byte header, then Linux struct fiemap_extent[].
    count, = struct.unpack_from("<I", raw, 12)
    rows = [struct.unpack_from("<QQQ16xI", raw, 16 + i * 56) for i in range(count)]
    ranges = spans(rows, 320 * MIB, GIB)
    h = hashlib.sha256()
    with regular(disk, GIB) as f:
        start = 0
        for lo, hi in ranges + [(GIB, GIB)]:
            f.seek(start)
            while start < lo:
                length = min(lo - start, MIB)
                data = f.read(length)
                check("read_bytes", len(data), length)
                h.update(data)
                start += length
            start = hi
    check("outside_sha256", h.hexdigest(), OUTSIDE_SHA)
    print(f"VM_MATCH extents={count} covered_mib=320 outside_mib=704")


def replay():
    # Published measurements, not a live device binding. No admission depends
    # on SOC, HPB, descriptor length, sense text or number of transfers.
    first, blocks, lu_blocks = 3_015_168, 59_443_679, 62_458_880
    avail = 231_018_442_752
    check("userdata_bytes", blocks * BLOCK, 243_481_309_184)
    check("tail_blocks", lu_blocks - first - blocks, 33)
    check("available_bytes", avail, f">={36*GIB}", avail >= 36 * GIB)
    # Synthetic maps at the measured partition geometry, never actual extents.
    base = first * BLOCK
    rows = [(0, base + 32*MIB, 8*MIB, MERGED), (8*MIB, base + 64*MIB, 4*MIB, LAST)]
    ranges = spans(rows, 12*MIB, base + blocks*BLOCK, base)
    for a, b in ranges:
        check("first", inside(ranges, a, BLOCK), True)
        check("last", inside(ranges, b-BLOCK, BLOCK), True)
        check("before", inside(ranges, a-BLOCK, BLOCK), False)
        check("straddle", inside(ranges, b-BLOCK, 2*BLOCK), False)
        check("zero", inside(ranges, a, 0), False)
        check("short", inside(ranges, a, 512), False)
    for name, row in [
        ("file_cursor", (9*MIB, base, 4*MIB, LAST)),
        ("overlap_bytes", (8*MIB, base+32*MIB, 4*MIB, LAST)),
        ("unsupported_flag_mask", (8*MIB, base, 4*MIB, LAST | 0x800)),
        ("alignment_remainder", (8*MIB, base+512, 4*MIB, LAST)),
        ("past_partition_bytes", (8*MIB, base+blocks*BLOCK, 4*MIB, LAST)),
        ("before_partition_bytes", (8*MIB, base-BLOCK, 4*MIB, LAST)),
        ("coverage_bytes", (8*MIB, base, 3*MIB, LAST)),
    ]:
        try:
            spans([rows[0], row], 12*MIB, base + blocks*BLOCK, base)
        except Refusal as exc:
            check("negative_reason", f"check={name} " in str(exc), True)
            print("EXPECTED", exc)
        else:
            check("negative_refused", False, True)
    print("H0 replay OK. No device admission.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", nargs=2, type=Path, metavar=("RECORD", "VM_DISK"))
    args = parser.parse_args()
    try:
        if args.fixture:
            verify(*args.fixture)
        else:
            replay()
    except Refusal as exc:
        raise SystemExit(str(exc)) from None
    except OSError as exc:
        raise SystemExit(f"REFUSE check=host_io_errno measured={exc.errno} limit=0") from None
