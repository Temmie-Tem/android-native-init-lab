"""Check that the V21 counters fit the portion of the sealed archive table visited."""
from collections import Counter
from hashlib import sha256
from heapq import nlargest
from pathlib import Path
import stat
import struct


REFERENCE = Path("workspace/private/outputs/s22plus-debian-apt-p463-h0-20261027-1/build-final-5/early/table.bin")
REFERENCE_SHA256 = "3ce8bf51912d024c7d9cbb5622bb4aac406d4b354123c4bb9f55bf79ec8db221"


def rows(root):
    data = (root / REFERENCE).read_bytes()
    if sha256(data).hexdigest() != REFERENCE_SHA256:
        raise ValueError("V21 comparison table differs")
    result = []
    offset = 12
    for _ in range(struct.unpack_from("<I", data, 8)[0]):
        mode, _, _, size, plen, llen = struct.unpack_from("<IIIQHH", data, offset)
        name = data[offset + 57:offset + 57 + plen]
        result.append((name, stat.S_IFMT(mode), size, bool(data[offset + 56])))
        offset += 57 + plen + llen
    return result


def feasible(table, counters):
    rc, inspected, _, missing, changed, critical_bad, unlisted, names, hashed, directories = counters
    prefix = table[:inspected]
    unfinished = table[inspected:inspected + 1]
    bad = missing + changed
    weights = {True: critical_bad, False: bad - critical_bad}
    legal_bytes = 0
    discardable = 0
    for critical, maximum in weights.items():
        group = [row for row in prefix if row[3] == critical]
        if maximum > len(group):
            return False
        sizes = [size for _, kind, size, _ in group if kind == stat.S_IFREG]
        legal_bytes += sum(sizes)
        discardable += sum(nlargest(maximum, sizes))
    # A short read can fail after consuming part of the next regular file.
    next_size = sum(size for _, kind, size, _ in unfinished if kind == stat.S_IFREG)
    if not legal_bytes - discardable <= hashed <= legal_bytes + next_size:
        return False

    inspected_dirs = {name for name, kind, _, _ in prefix if kind == stat.S_IFDIR}
    # Root is enumerated first. The one implicit archive parent is enumerated last.
    implicit = b"var/lib/lab"
    root_needed = bool(inspected or not rc)
    implicit_done = rc == 0
    possible = {b"", *inspected_dirs}
    if implicit_done:
        possible.add(implicit)
    if not max(0, len(inspected_dirs) - bad) + root_needed + implicit_done <= directories <= len(possible):
        return False
    parents = [name.rpartition(b"/")[0] for name, _, _, _ in prefix]
    fanout = Counter(parents)
    covered = sum(fanout[parent] for parent in possible)
    # Even when metadata on a directory differs, path lookup may still match its children.
    # Its entries need not have reached the directory counter in that case.
    omitted = len(possible) - directories
    omitted_children = sum(nlargest(omitted, (fanout[parent] for parent in possible)))
    known = names - unlisted
    if known < covered - omitted_children - missing:
        return False
    # A failed iterator may already have reported names from the directory in progress.
    if unfinished and unfinished[0][1] == stat.S_IFDIR:
        possible.add(unfinished[0][0])
    if inspected == len(table):
        possible.add(implicit)
    max_names = sum(name.rpartition(b"/")[0] in possible for name, _, _, _ in table)
    if known > max_names + (names == 20001):
        return False
    # The fixed implicit directory is itself unlisted when its parent has been walked.
    return not (implicit_done and omitted == 0 and unlisted == 0)
