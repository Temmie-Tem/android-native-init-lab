"""Image C: image B plus the 44 MiB split of the mixed node and a long page hold.

Offline build only, with the packager of the A/B pair. The device tree change is
80c00000/04600000 -> 80c00000/00600000 + 83e00000/01400000, both parts no-map.
"""
import os
import struct
import subprocess

import pair
from rdx import HOLE, audit_candidate, delete_rdx, memreserve, nodes, require, LIVE

LOW = "/reserved-memory/memory@80c00000"
HIGH = "/reserved-memory/memory@83e00000"


def cells(start, end):
    return struct.pack(">QQ", start, end - start)


def split(dest):
    delete_rdx(dest)
    expected, reserve = nodes(dest), memreserve(dest)
    require(expected[LOW]["reg"] == cells(0x80c00000, 0x85200000) and expected[LOW]["no-map"] == b""
            and HIGH not in expected, "unexpected mixed node")
    # Nothing refers to the node, so no consumer can lose its upper part.
    handle = expected[LOW]["phandle"]
    require(not any(handle == v[i:i+4] for row in expected.values() for k, v in row.items()
                    if "memory" in k for i in range(0, len(v), 4)), "mixed node has a consumer")
    expected[LOW] = dict(expected[LOW], reg=cells(0x80c00000, HOLE[0]))
    expected[HIGH] = {"reg": cells(HOLE[1], 0x85200000), "no-map": b""}

    def put(*args):
        subprocess.run(["fdtput", "-p", "-t", "x", dest, *args], check=True)
    put(LOW, "reg", "0", "80c00000", "0", "600000")
    put(HIGH, "reg", "0", "83e00000", "0", "1400000")
    put(HIGH, "no-map")
    require(nodes(dest) == expected and memreserve(dest) == reserve, "other DT change")
    audit_candidate(LIVE, dest, rdx_h0=True)


if __name__ == "__main__":
    os.umask(0o077)
    pair.MODULE, pair.LATE, pair.delete_rdx = "hold_pages", ("hold.inc", "hold_tick"), split
    pair.build("C", release=True)
