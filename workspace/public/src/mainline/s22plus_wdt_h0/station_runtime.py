"""H0 station packaging for the RAM watchdog family. Never touches a device."""
import stat
import subprocess
from pathlib import Path

LOADER = 'ld-linux-aarch64.so.1'
LINK = 'lib/' + LOADER
TARGET = '/run/net/' + LINK
TOOLS = {'iw': '--version', 'wpa_cli': '-v', 'wpa_supplicant': '-v'}


def station_entries(donor):
    """Select only the station tree and the donor's single outer ELF interpreter link."""
    net = {n: item for n, item in donor.items() if n == 'network' or n.startswith('network/')}
    for name, (path, mode, _, uid, minor) in net.items():
        if (name != path or str(Path(name)) != name or '..' in Path(name).parts or uid or minor
                or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode))):
            raise ValueError('unexpected station archive member')
    for name in ('station', 'lease', 'check_lease', 'busybox', *TOOLS, LINK, 'modules/g0q_wlan_gate.ko'):
        item = net.get('network/' + name)
        if not item or not stat.S_ISREG(item[1]) or not item[2]:
            raise ValueError('incomplete station: ' + name)
        if not name.startswith('modules/') and not item[1] & stat.S_IXUSR:
            raise ValueError('station file not executable: ' + name)
    outer = []
    for name, kind, contents in (('lib', stat.S_ISDIR, b''), (LINK, stat.S_ISLNK, TARGET.encode())):
        item = donor.get(name)
        if not item or item[0] != name or not kind(item[1]) or item[2:] != (contents, 0, 0):
            raise ValueError('missing or incorrect outer loader: ' + name)
        outer.append(item)
    return [*net.values(), *outer]


def exercise(archive, scratch):
    """Use only packaged station tools and libraries in an isolated AArch64 root."""
    entries = station_entries(archive)
    tree = Path(scratch)
    tree.mkdir(mode=0o700)
    for name, mode, contents, _, _ in entries:
        if not stat.S_ISREG(mode) or not (name[8:] in TOOLS or name.startswith('network/lib/')):
            continue
        dest = tree / name[8:]
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(contents)
        dest.chmod(mode & 0o755)
    base = ['/usr/bin/bwrap', '--unshare-all', '--die-with-parent', '--clearenv',
            '--ro-bind', tree, '/run/net', '--ro-bind', '/usr/bin/qemu-aarch64', '/qemu',
            '--dev', '/dev', '--proc', '/proc', '--setenv', 'LD_LIBRARY_PATH', '/run/net/lib',
            '--setenv', 'QEMU_LD_PREFIX', '/']
    results = []
    for link in (False, True):
        cmd = base + (['--dir', '/lib', '--symlink', archive[LINK][2].decode(), '/' + LINK] if link else [])
        for tool, arg in TOOLS.items():
            run = subprocess.run(cmd + ['--', '/qemu', '/run/net/' + tool, arg],
                                 capture_output=True, timeout=5, text=True)
            if link:
                if run.returncode or tool not in run.stdout + run.stderr:
                    raise ValueError('packaged ' + tool + ' failed: ' + run.stderr[:200])
            elif not run.returncode or '/' + LINK not in run.stderr or 'No such file' not in run.stderr:
                raise ValueError('missing-link control differs: ' + tool + ' ' + run.stderr[:200])
            results.append(dict(loader_present=link, tool=tool, exit_status=run.returncode,
                                stdout=run.stdout, stderr=run.stderr))
    return results
