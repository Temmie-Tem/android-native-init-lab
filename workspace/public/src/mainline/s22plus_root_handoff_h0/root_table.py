"""Generate the exact installed-root admission table. All emitted paths remain private."""
import ast
from collections import Counter
from dataclasses import dataclass, replace
import hashlib
import json
from pathlib import Path
import re
import stat
import struct

from exec_seal import root_census_bounds


@dataclass(frozen=True)
class Entry:
    mode: int
    uid: int
    gid: int
    minimum: int
    maximum: int
    digest: str = ''
    link: str = ''
    links: int = 0
    accounting: bool = False
    boot_count: bool = False


def build(root, *, vm_marker=None):
    outputs = root / 'workspace/private/outputs'
    p463 = outputs / 's22plus-debian-apt-p463-h0-20261027-1'
    pins = {
        'retained-p462-package-files.json': '5f5bdf173871481c55813d90c722af1b5d03cd2ba1c5e729ca8f3e0155ad36c3',
        'build-final-5/installed/s22plus_debian_handoff_seal_v1.h': '67c9e0be0e43bc4e82ef53246900a44fa85252b5da22f820d246e82ca7301e04',
        'build-final-5/early/s22plus_native_root_inspect_seal_v1.h': '2f7da5c269e0afb4db2e5545984050d97b07fc88eb06f9cdf9ad8eec6ace06c1',
        'build-final-5/early/s22plus_debian_reboot_seal_v1.h': 'e970b630258f64022fceda5b2bdeb613df448c6a034be1f981c6196f6bc3115f',
        'offline-prepared-1/task/operation-0001/operation.json': 'eed03b57cdb280ed38969483bd2a488f7b28801216f47af0db54fdf7d6c789c7',
    }
    inputs = {name: (p463 / name).read_bytes() for name in pins}
    if any(hashlib.sha256(value).hexdigest() != pins[name] for name, value in inputs.items()):
        raise ValueError('retained installation input changed')
    blob = (root / root_census_bounds.REFERENCE).read_bytes()
    if hashlib.sha256(blob).hexdigest() != root_census_bounds.REFERENCE_SHA256:
        raise ValueError('original installation table differs')
    entries = {}
    position = 12
    for _ in range(struct.unpack_from('<I', blob, 8)[0]):
        mode, uid, gid, size, plen, llen = struct.unpack_from('<IIIQHH', blob, position)
        sha = blob[position+24:position+56].hex()
        start = position + 57
        name = blob[start:start+plen].decode()
        link = blob[start+plen:start+plen+llen].decode()
        entries[name] = Entry(mode, uid, gid, size, size, sha if stat.S_ISREG(mode) else '', link)
        position = start + plen + llen
    if position != len(blob) or len(entries) != 9007:
        raise ValueError('installation archive row count differs')

    package = json.loads(inputs['retained-p462-package-files.json'])
    for row in package['rows']:
        name = row['path']
        if (name in entries) != row['existing']:
            raise ValueError('package override differs from archive')
        if row['kind'] == 'f':
            entries[name] = Entry(stat.S_IFREG | row['mode'], 0, 0, row['size'], row['size'], row['sha256'], links=1)
        elif row['kind'] == 'd':
            entries[name] = Entry(stat.S_IFDIR | row['mode'], 0, 0, 0, 0)
        else:
            raise ValueError('unselected package member type')

    header = inputs['build-final-5/installed/s22plus_debian_handoff_seal_v1.h'].decode()
    mutable = re.findall(r'\{"([^"]+)",(\d+)U,(\d+)U,(\d+)ULL,(\d+)ULL,([01])U,([01])U\}', header)
    if len(mutable) != 14:
        raise ValueError('mutable file declaration differs')
    for name, mode, gid, low, high, archive, count in mutable:
        mode = int(mode)
        entries[name] = Entry(mode, 0, int(gid), int(low), int(high), links=2 if stat.S_ISDIR(mode) else 1,
                              accounting=bool(int(archive)), boot_count=bool(int(count)))

    def fixed(name, mode, size, digest):
        if name in entries or not re.fullmatch(r'[0-9a-f]{64}', digest):
            raise ValueError('invalid extra fixed file')
        entries[name] = Entry(stat.S_IFREG | mode, 0, 0, size, size, digest, links=1)

    history = re.search(r'ab_history_paths\[\]=\{([^}]+)\}', header).group(1)
    for name in json.loads('[' + history + ']'):
        row = entries[name]
        if not stat.S_ISREG(row.mode) or not row.digest:
            raise ValueError('invalid archived history entry')
        entries[name] = replace(row, links=1)
    marker_literal = re.search(r'ri_install_identity\[\]=(".*");',
                               inputs['build-final-5/early/s22plus_native_root_inspect_seal_v1.h'].decode()).group(1)
    marker = ast.literal_eval(marker_literal).encode()
    for name in ('.s22-debian-start-v1', '.s22-debian-complete-v1'):
        fixed(name, 0o400, len(marker), hashlib.sha256(marker).hexdigest())
    tag = b'S22PLUS_NATIVE_EXT4_V1\n'
    pattern = tag + bytes((i*17+31) & 255 for i in range(4096-len(tag)))
    fixed('.s22-native-ext4-witness-v1', 0o400, 4096, hashlib.sha256(pattern).hexdigest())
    entries['lost+found'] = Entry(stat.S_IFDIR | 0o700, 0, 0, 0, 0)
    shutdown = re.search(r'rb_shutdown_sha256\[\]\s*=\s*\{([^}]+)\}',
                         inputs['build-final-5/early/s22plus_debian_reboot_seal_v1.h'].decode()).group(1)
    fixed('var/lib/lab/shutdown-start', 0o644, 37, bytes(int(x.strip(),0) for x in shutdown.split(',')).hex())
    # ML069 wrote a random nonce, so H0 uses an explicitly separate synthetic marker.
    digest = 'e03aaa7d8d6bf20f8675c33ac594dda5a56c9dc4378100aa8f65b81e533f7c3e'
    fixed('var/lib/g0q-mainline-4d', 0o644, 64, vm_marker if vm_marker is not None else digest)
    run = json.loads(inputs['offline-prepared-1/task/operation-0001/operation.json'])['N']['run_id_hex']
    if not re.fullmatch(r'[0-9a-f]{32}', run):
        raise ValueError('P463 identity differs')
    for prefix, maximum in [('early', 16384), ('evidence', 256 + 128*120)]:
        name = f'var/lib/lab/s22-{prefix}-{run}-b1'
        if name in entries:
            raise ValueError('duplicate evidence file')
        entries[name] = Entry(stat.S_IFREG | 0o600, 0, 0, 256, maximum, links=1)
    if len(entries) != 9080:
        raise ValueError(f'unexpected admitted tree size {len(entries)}')
    return entries


def render(entries):
    children = Counter(str(Path(name).parent) for name in entries)
    if any(parent != '.' and (parent not in entries or not stat.S_ISDIR(entries[parent].mode)) for parent in children):
        raise ValueError('unbound directory ancestor')
    lines = [f'static const unsigned root_children = {children["."]};', 'static const struct expected tree[] = {']
    for name, e in sorted(entries.items()):
        lines.append(f'    {{{json.dumps(name)}, {json.dumps(e.link)}, {json.dumps(e.digest)}, '
                     f'0{e.mode:o}, {e.uid}, {e.gid}, {e.minimum}, {e.maximum}, {children[name]}, {e.links}, {int(e.accounting)}, {int(e.boot_count)}}},')
    return '\n'.join([*lines, '};', ''])
