"""Generate the five canonical executable-file seals for the protected root VM pilot."""
import hashlib
import json
from pathlib import Path
import stat
import struct
import sys

MAINLINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MAINLINE / 's22plus_canary_h0'))
import debian_ram
sys.path.insert(0, str(MAINLINE / 's22plus_ufs_link_h0'))
import root_census_bounds


def render(root, *, ssh=False):
    accepted = debian_ram.MEMBERS
    if ssh:
        import ssh_ram
        accepted = ssh_ram.MEMBERS
    table = (root / root_census_bounds.REFERENCE).read_bytes()
    if hashlib.sha256(table).hexdigest() != root_census_bounds.REFERENCE_SHA256:
        raise ValueError('comparison table digest differs')
    members = {}
    offset = 12
    while offset < len(table):
        mode, uid, gid, size, plen, llen = struct.unpack_from('<IIIQHH', table, offset)
        name = table[offset+57:offset+57+plen].decode()
        digest = table[offset+24:offset+56].hex()
        offset += 57 + plen + llen
        if name not in accepted:
            continue
        if uid or gid or not stat.S_ISREG(mode) or mode & 0o6022 or size > (8 << 20):
            raise ValueError('unexpected executable member metadata')
        if name in members or digest != accepted[name][1]:
            raise ValueError('archive row and signed Debian member differ')
        members[name] = f'    {{{json.dumps(name)}, 0{mode:o}, {size}, "{digest}"}},'
    if members.keys() != accepted.keys():
        raise ValueError('incomplete installed executable set')
    return 'static const struct member members[] = {\n' + '\n'.join(members.values()) + '\n};\n'


if __name__ == '__main__':
    print(render(MAINLINE.parents[3]), end='')
