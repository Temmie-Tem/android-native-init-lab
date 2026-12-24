"""Host-only build inputs. Import explicit files once, verify every consumer's plan.

LAB_INPUT_STORE points at a private lab-builds directory. Only import and replicate
create store entries. 'prepare' makes independent working copies for old fixed layouts.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import uuid

ROOT = Path(__file__).resolve().parents[5]
PRIVATE = ROOT / 'workspace/private'
VERSION = '20261224'
SUPPLEMENT = ('s22-s1', 's22-host', 's22-dt', 's22-headers', 's22-trixie')
COMMON = ('s22-ram', 's22-pack', 's22-armed', 's22-dt')
MODULES = ('s22-kbuild', 's22-net', 's22-debs', 's22-host')
PROFILES = {
    'server5': COMMON + MODULES + ('s22-server4', 's22-vm', 's22-extra'),
    'server5-73': COMMON + ('s22-server5', 's22-73', 's22-73-ap', 's22-73-source', 's22-watch', 's22-headers'),
    'server7-30': COMMON + MODULES + ('s22-heat', 's22-disk', 's22-harness', 's22-fixture',
                                      's22-s1', 's22-trixie', 's22-restore'),
    'server30': ('s20-base', 's20-overlay'),
    'o1b': ('s20-base', 's20-overlay'),
    'ct4': ('s20-base', 's20-ct3'),
}


# Minimum members consumed by each recipe, in addition to full manifest verification.
REQUIRED = {
    's20-base': 'manifest.json linux-7.2.11.tar.xz dtbo reference.dtb station.cpio lz4 magiskboot',
    's20-ct3': 'packaged/AP.tar.md5 packaged/pair.json openssl o1b-board.config o1b-model.config '
               'build-receipt.json obj-board/System.map obj-board/.config link.env',
    's20-overlay': 'init.cpio.zst',
    's22-ram': 'board/transport kernel-build/.config kernel-build/include/config/kernel.release',
    's22-armed': 'Image dtb rdx.dtb board-final/init vm-final/init.cpio.zst delivery.json vm-client',
    's22-pack': 'tools/lz4/root/usr/bin/lz4 tools/magisk-v30.7/magiskboot '
                'outputs/s22plus_magisk_root_boot_only/boot.img keys-server/s22 keys-server/s22.pub',
    's22-kbuild': 'src/Makefile kbuild/Module.symvers kbuild/.config',
    's22-net': 'net/netfilter/nft_limit.c net/bridge/Makefile',
    's22-debs': 'InRelease Release Packages.xz',
    's22-server4': 'delivery.json boot.img lan_identity',
    's22-server5': 'outputs/server5/AP.tar.md5 outputs/server5/boot.img outputs/server5/delivery.json '
                   'outputs/server5/lan_identity scratch/server5/kbuild/pc_service_power.c',
    's22-vm': 'board-final/package/etc/honeydispatch/honey.nft',
    's22-extra': 'journalctl ss top ip ps xterm xterm-256color linux vt100',
    's22-73': 'Image dtb kernel-build/vmlinux.symvers kernel-build/.config kbuild/pc_service_power.ko '
              'vm-modules/gunyah_wdt.ko vm-client',
    's22-73-ap': 'AP.tar.md5 boot.img',
    's22-73-source': 'linux-7.3.11.tar.xz trial/evidence/22-7.3.11.patch',
    's22-watch': 'Makefile g0q_wdt_lifecycle.c model_smc.h',
    's22-heat': 'Image dtb .config',
    's22-disk': 'diskroot/Image diskroot/board-final/init.cpio.gz diskroot4/post.json '
                'diskroot4/inventory diskroot5/pool.json outputs/diskroot-s3/delivery.json',
    's22-harness': 'l2ro/loader-tools/loader_entry_vm.py',
    's22-fixture': 'l2armed/keys/server.crt l2export/vm/plain/virtio_blk.ko packages/tree.deb',
    's22-restore': 'l2export/board/tar_worker.inc',
    's22-s1': 'diskroot/board-final/init diskroot/board-final/observe.inc',
    's22-host': 'meter/Makefile meter/pc_service_power.c meter/pc_power_overlay.h meter/telemetry_core.h',
    's22-headers': 'lib/libcrypto.so lib/libssl.so lib/libz.so lib/libelf.so',
    's22-dt': 'live.fdt',
    's22-trixie': 'InRelease Packages.xz',
}


def revision(name):
    if name == 's22-restore':
        return VERSION + '.2'
    return VERSION + '.1' if name in SUPPLEMENT else VERSION


def store():
    default = ROOT.parent / 'android-native-init-lab/workspace/private/inputs/lab-builds'
    return Path(os.environ.get('LAB_INPUT_STORE', default))


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def direct(path):
    check(path.is_absolute() and path.resolve(strict=False) == path, 'indirect build input')
    return path


def relative(name):
    p = Path(name)
    check(p.parts and not p.is_absolute() and '..' not in p.parts and str(p) == name, 'invalid member')
    return p


def fingerprint(path, *, sealed=False):
    before = direct(path).stat()
    check(stat.S_ISREG(before.st_mode), 'expected a regular input')
    if sealed:
        check(before.st_nlink == 1 and stat.S_IMODE(before.st_mode) in (0o400, 0o500),
              'expected a private, single-link, read-only input')
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        inside = os.fstat(stream.fileno())
    for current in (inside, path.stat()):
        check(os.path.samestat(before, current) and before.st_size == current.st_size
              and before.st_ctime_ns == current.st_ctime_ns, 'input changed during verification')
    return dict(size=before.st_size, executable=bool(before.st_mode & 0o100), sha256=digest)


def copy(source, dest, entry, *, writable=False):
    direct(dest)
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with direct(source).open('rb') as inp, dest.open('xb') as out:
        for chunk in iter(lambda: inp.read(1024 * 1024), b''):
            out.write(chunk)
        os.fchmod(out.fileno(), 0o400 | (0o100 if entry['executable'] else 0) | (0o200 if writable else 0))
        if not writable:
            os.fsync(out.fileno())
    check(fingerprint(dest, sealed=not writable) == entry, 'copy digest mismatch')


def encode(value):
    return (json.dumps(value, separators=(',', ':'), sort_keys=True) + '\n').encode()


def publish(path, value):
    with path.open('xb') as f:
        f.write(encode(value))
        os.fchmod(f.fileno(), 0o400)
        os.fsync(f.fileno())


def ingest(selection, directory, *, limit=7 * 10**9):
    """selection maps group -> relative member -> absolute, direct local source."""
    directory = direct(directory)
    check(directory.parts[-4:] == ('workspace', 'private', 'inputs', 'lab-builds'),
          'use a private inputs/lab-builds directory')
    check(selection and set(selection) <= {g for groups in PROFILES.values() for g in groups},
          'unknown input group')
    versions = {revision(k) for k in selection}
    check(len(versions) == 1, 'import one release at a time')
    version = versions.pop()
    check(not os.path.lexists(directory / version), 'version already present')
    total = 0
    catalog = {}
    temporary = directory / ('.incoming-' + uuid.uuid4().hex)
    temporary.mkdir(mode=0o700, parents=True)
    for name, files in sorted(selection.items()):
        check(files, 'empty input group')
        entries = {}
        for key, path in sorted(files.items()):
            relative(key)
            entry = fingerprint(Path(path))
            total += max(4096, entry['size'])
            check(total <= limit, 'input copy budget exceeded')
            entries[key] = entry
        manifest = dict(name=name, version=version, files=entries)
        identity = hashlib.sha256(encode(manifest)).hexdigest()
        group = temporary / name / identity
        for key, path in files.items():
            copy(Path(path), group / 'data' / key, entries[key])
        publish(group / 'manifest.json', manifest)
        catalog[name] = identity
    publish(temporary / 'catalog.json', catalog)
    for path, _, _ in os.walk(temporary, topdown=False):
        os.chmod(path, 0o500)
    temporary.rename(directory / version)
    return total


def resolve(name, *, directory=None):
    """Return only a complete verified revision. No sibling checkout fallback."""
    check(name in {k for groups in PROFILES.values() for k in groups}, 'unknown input group')
    base = direct(directory or store()) / revision(name)
    catalog = base / 'catalog.json'
    fingerprint(catalog, sealed=True)
    identity = json.loads(catalog.read_bytes())[name]
    check(re.fullmatch('[a-f0-9]{64}', identity), 'invalid bundle identity')
    group = base / name / identity
    path = group / 'manifest.json'
    check(fingerprint(path, sealed=True)['sha256'] == identity, 'manifest changed')
    manifest = json.loads(path.read_bytes())
    check(manifest['name'] == name and manifest['version'] == revision(name) and manifest['files'],
          'unexpected bundle')
    root = direct(group / 'data')
    expected = manifest['files']
    found = set()
    for item in root.rglob('*'):
        check(not item.is_symlink(), 'link in input bundle')
        if item.is_dir():
            continue
        key = str(item.relative_to(root))
        check(key in expected and fingerprint(item, sealed=True) == expected[key], 'file mismatch')
        found.add(key)
    check(found == expected.keys(), 'incomplete input bundle')
    return root


def plan(profile, *, directory=None):
    inputs = {name: resolve(name, directory=directory) for name in PROFILES[profile]}
    for name, root in inputs.items():
        for member in REQUIRED[name].split():
            check((root / member).is_file(), f'{name} missing {member}')
    return inputs


def materialize(source, dest):
    """Copy a verified group into private scratch. Refuse drift and never replace a file."""
    dest = direct(dest)
    direct(source)
    check(source.is_dir(), 'missing input directory')
    for file in source.rglob('*'):
        check(not file.is_symlink(), 'indirect working input')
        if file.is_dir():
            continue
        path = dest / file.relative_to(source)
        expected = fingerprint(file, sealed=True)
        if os.path.lexists(path):
            check(path.stat().st_nlink == 1 and fingerprint(path) == expected, 'working copy differs')
        else:
            copy(file, path, expected, writable=True)


def prepare(profile, *, directory=None, private=PRIVATE):
    paths = plan(profile, directory=directory)
    # Immutable donors can be read directly. Copy only fixed-layout or mutable dependencies.
    for name, dest in (('s22-pack', private), ('s22-ram', private / 'scratch/ram30'),
                       ('s22-vm', private / 'scratch/ram30'), ('s22-kbuild', private / 'l2ro'),
                       ('s22-disk', private), ('s22-s1', private)):
        if name in paths:
            materialize(paths[name], dest)
    for name, target in (('s22-armed', 'build-inputs/armed'), ('s22-debs', 'debs-20261224'),
                         ('s22-net', 'build-inputs/net'), ('s22-harness', 'build-inputs/l2'),
                         ('s22-dt', 'build-inputs/dt'), ('s22-restore', 'build-inputs/l2'),
                         ('s22-fixture', 'build-inputs/l2')):
        if name in paths:
            materialize(paths[name], private / target)
    if profile == 'ct4':
        materialize(paths['s20-base'], private / 'analysis/s20plus-y2q-ct4-20261224/input')
    if profile == 'server7-30':
        materialize(paths['s22-ram'] / 'support', private / 'diskroot/support')
        materialize(paths['s22-ram'] / 'qemu', private / 'tools/qemu-arm64-10.2.1/root/usr')
        (private / 'diskroot4/checks').mkdir(mode=0o700, exist_ok=True)
    return paths


def local_receipt(old, file):
    """Bind a fresh build template to copied bytes, leaving the donor untouched."""
    info = fingerprint(file)
    check(info['size'] == old['size'] and info['sha256'] == old['sha256'], 'donor identity mismatch')
    return dict(old, path=str(file))


def replicate(source, destination):
    """Install a verified staged store in a fresh private location. Never merge versions."""
    check(not os.path.lexists(destination), 'destination already exists')
    releases = {}
    for name in REQUIRED:
        root = resolve(name, directory=source)
        manifest = json.loads((root.parent / 'manifest.json').read_bytes())
        releases.setdefault(revision(name), {})[name] = {
            member: str(root / member) for member in manifest['files']}
    remaining = 7 * 10**9
    for version, selection in releases.items():
        remaining -= ingest(selection, destination, limit=remaining)
        index = version + '/catalog.json'
        check((source / index).read_bytes() == (destination / index).read_bytes(), 'catalog mismatch')


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cmd = cli.add_subparsers(dest='action', required=True)
    cmd.add_parser('import').add_argument('selection', type=Path)
    cmd.add_parser('replicate').add_argument('destination', type=Path)
    cmd.add_parser('resolve').add_argument('name')
    for action in ('prepare', 'plan'):
        cmd.add_parser(action).add_argument('profile', choices=PROFILES)
    args = cli.parse_args()
    if args.action == 'import':
        print('verified bytes reserved', ingest(json.loads(args.selection.read_bytes()), store()))
    elif args.action == 'replicate':
        replicate(store(), args.destination)
    elif args.action == 'resolve':
        print(resolve(args.name))
    else:
        paths = (plan if args.action == 'plan' else prepare)(args.profile)
        for name, path in paths.items():
            print(name, path.parent.name)


if __name__ == '__main__':
    main()
