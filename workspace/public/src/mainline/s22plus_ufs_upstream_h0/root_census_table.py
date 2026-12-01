"""Render the immutable installed-root reference table into the census module."""
import hashlib
import json
from pathlib import PurePosixPath
import struct


TABLE_SHA256 = "3ce8bf51912d024c7d9cbb5622bb4aac406d4b354123c4bb9f55bf79ec8db221"


def render(table):
    if hashlib.sha256(table).hexdigest() != TABLE_SHA256:
        raise ValueError("installed-root reference table digest differs")
    offset = 12
    rows = []
    names = set()
    for _ in range(struct.unpack_from("<I", table, 8)[0]):
        mode, uid, gid, size, plen, llen = struct.unpack_from("<IIIQHH", table, offset)
        digest = table[offset + 24:offset + 56]
        critical = table[offset + 56]
        offset += 57
        path = table[offset:offset + plen].decode()
        link = table[offset + plen:offset + plen + llen].decode()
        offset += plen + llen
        names.add(path)
        octets = ", ".join(map(str, digest))
        rows.append(f"{{{json.dumps(path)}, {json.dumps(link)}, {mode}, {uid}, {gid}, "
                    f"{size}, {{{octets}}}, {critical}}},")
    ancestors = {str(parent) for name in names for parent in PurePosixPath(name).parents}
    implicit_dirs = sorted(ancestors - names - {"."})
    return ("static const struct census_row census_rows[] = {\n" + "\n".join(rows) +
            "\n};\nstatic const char *const census_implicit_dirs[] = {" +
            ", ".join(map(json.dumps, implicit_dirs)) + "};\n")
