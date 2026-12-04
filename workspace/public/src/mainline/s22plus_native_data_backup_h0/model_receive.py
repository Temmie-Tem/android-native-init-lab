"""Receive the two fixed passes on the private QEMU socket. No live device transport."""
import hashlib
import os
from pathlib import Path
import struct

BLOCKS = 50_189_568
BLOCK_BYTES = 4096
PASS_LIMIT = 8 << 30
MAX_RUNS = 65536

def exact(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise ValueError("short backup stream")
    return data

def ranges(stream, expected_pass):
    if exact(stream, 8) != b'S22BKH01':
        raise ValueError("unknown header")
    number, count = struct.unpack('<II', exact(stream, 8))
    if number != expected_pass or not 0 < count <= MAX_RUNS:
        raise ValueError("wrong pass or range count")
    rows = list(struct.iter_unpack('<II', exact(stream, count * 8)))
    allocated = 0
    previous_end = -1
    for start, length in rows:
        if (start < previous_end or (start == previous_end and start % 32768 != 0)
                or length == 0 or start + length > BLOCKS
                or start // 32768 != (start + length - 1) // 32768):
            raise ValueError("unordered, redundant or out-of-range extent")
        previous_end = start + length
        allocated += length
    if allocated * BLOCK_BYTES > PASS_LIMIT:
        raise ValueError("allocated data exceeds budget")
    return rows

def receive(stream, output, expected_digest):
    """Output is an exclusive, private staging file in a newly created run directory."""
    fd = os.open(Path(output), os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w+b', buffering=0) as target:
        target.truncate(BLOCKS * BLOCK_BYTES)
        first = ranges(stream, 1)
        for number in (1, 2):
            if number == 2 and ranges(stream, 2) != first:
                raise ValueError("allocation map changed")
            digest = hashlib.sha256()
            for start, blocks in first:
                digest.update(struct.pack('<QQ', start, blocks))
                target.seek(start * BLOCK_BYTES)
                left = blocks * BLOCK_BYTES
                while left:
                    data = exact(stream, min(left, 65536))
                    if number == 2:
                        if target.read(len(data)) != data:
                            raise ValueError("source data differs on second pass")
                    elif data.count(0) == len(data):
                        target.seek(len(data), os.SEEK_CUR)
                    elif target.write(data) != len(data):
                        raise OSError("short staging write")
                    digest.update(data)
                    left -= len(data)
            if digest.hexdigest() != expected_digest:
                raise ValueError("independent model digest differs")
            if number == 1:
                os.fsync(target.fileno())
        if exact(stream, 8) != b'S22BKEND' or stream.read(1):
            raise ValueError("incomplete or trailing terminal frame")
    return dict(ranges=len(first), blocks=sum(count for _, count in first), digest=expected_digest)
