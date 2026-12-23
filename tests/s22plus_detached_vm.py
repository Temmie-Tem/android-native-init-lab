"""H0 only. Two synthetic radios in one diskless guest. No host NIC, USB or forwarding."""
from hashlib import file_digest
import argparse
import ipaddress
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess as sp
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/'workspace/public/src/platform/base_v2/detached_h0'
SCRATCH = ROOT/'workspace/private/scratch'
ACM = ROOT.parent/'android-native-init-lab-acm/workspace/private/outputs/acm'
KERNEL = ACM/'kernel/arch/arm64/boot/Image'
DONOR = SCRATCH/'ram30/board-final/init.cpio.gz'
QEMU = SCRATCH/'ram30/qemu/bin/qemu-system-aarch64'
LOCK = Path('/tmp/claude-1000/s/771088834033/scratchpad/vm.lock')
OUTPUTS = ROOT.parent/'android-native-init-lab/workspace/private/outputs'


def check(name, value, limit):
    if value != limit:
        raise ValueError(f'check={name} value={value} limit={limit}')


def pinned(path, sha):
    with path.open('rb') as f:
        check(path.name, file_digest(f, 'sha256').hexdigest(), sha)


def install(root, name, data, mode=0o600):
    p = root/name
    p.write_text(data)
    p.chmod(mode)


def observations(paths):
    # Historical BV21 tails, with overlap. Never look for a live run.
    batches = [OUTPUTS/name/'task-1/operation-0001/io-mainline-evidence/station' for name in (
        's22plus-bv2-12h-attended-h0-20261219-2', 's22plus-bv2-acm-12h-attended-h0-20261219-1')]
    for path in paths:
        close = json.loads((path/'result.json').read_bytes())
        check('closed', close['status'], 'ANDROID_CLOSED_HEALTHY')
        check('historical_service', close['station'], 'HEALTHY_30M')
        batches.append(path/'station')
    for batch in batches:
        rows = {}
        for f in sorted(batch.glob('usb-tail-*.json')):
            for row in json.loads(f.read_bytes())['rows']:
                seq = row['seq']
                check('same_overlap_row', int(rows.setdefault(seq, row) == row), 1)
        check('nonempty', int(bool(rows)), 1)
        for expected, i in enumerate(sorted(rows), 1):
            check('seq', i, expected)
            r = rows[i]
            yield (r['soc'], r['boot']-r['gauge_ms'], r['battery'], r['cpu'],
                   r['voltage_uv'], r['charger_detail'], r['current'])


def exercise(root, paths):
    rows = list(observations(paths))
    install(root, 'rows', ''.join(' '.join(map(str, row))+'\n' for row in rows))
    print('BV21 ranges', [(min(col), max(col)) for col in zip(*rows)], flush=True)
    args = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-O2', '-I', SRC, SRC/'model.c',
            ROOT/'tests/s22plus_detached_model.c', '-o']
    native = root.parent/'host'
    sp.run(['gcc', *args, native], check=True)
    output = sp.check_output([native, root/'rows'], timeout=30)
    (root.parent.parent/'native.log').write_bytes(output)
    sp.run(['aarch64-linux-gnu-gcc', '-static', '-s', *args, root/'model'], check=True)
    sp.run(['file', root/'model'], check=True)
    return output.decode().splitlines()


def fixture(root, modules):
    for name in ['dev', 'proc', 'sys', 'run', 'tmp', 'root', 'var', 'home/lab', 'etc/ssh', 'etc/ssl', 'mods']:
        (root/name).mkdir(parents=True, exist_ok=True)
    # Materialize only public tool payloads, never the donor's init or credentials.
    keep = ['network/lib/*', 'network/busybox', 'network/iw', 'network/wpa_supplicant', 'network/wpa_cli',
            'debian/usr/lib/aarch64-linux-gnu/*', 'debian/usr/lib/openssh/sshd-*',
            'debian/usr/bin/ssh', 'debian/usr/sbin/sshd', 'debian/etc/ssl/openssl.cnf']
    with sp.Popen(['gzip', '-dc', DONOR], stdout=sp.PIPE) as process:
        sp.run(['cpio', '--quiet', '-idm', '--no-absolute-filenames', *keep], stdin=process.stdout,
               cwd=root, check=True)
        check('donor_decode', process.wait(), 0)
    (root/'debian/usr').rename(root/'usr')
    (root/'debian/etc/ssl/openssl.cnf').rename(root/'etc/ssl/openssl.cnf')
    shutil.rmtree(root/'debian')
    (root/'lib').symlink_to('usr/lib')
    (root/'usr/lib/ld-linux-aarch64.so.1').symlink_to('aarch64-linux-gnu/ld-linux-aarch64.so.1')
    (root/'bin').mkdir()
    (root/'bin/sh').symlink_to('../network/busybox')
    (root/'var/run').symlink_to('../run')
    for mod in modules.glob('*/*.ko'):
        if mod.name != 'rfkill-gpio.ko':
            shutil.copyfile(mod, root/'mods'/mod.name)
    install(root, 'etc/passwd', 'root:*:0:0::/root:/bin/sh\nlab:*:1000:1000::/home/lab:/bin/sh\n'
            'sshd:*:996:65534::/run/sshd:/bin/sh\n', 0o644)
    install(root, 'etc/group', 'root:x:0:\nlab:x:1000:\nnogroup:x:65534:\n', 0o644)
    install(root, 'etc/nsswitch.conf', 'passwd: files\ngroup: files\nhosts: files\n', 0o644)
    install(root, 'etc/shells', '/bin/sh\n', 0o644)
    for key in ['server', 'client']:
        sp.run(['ssh-keygen', '-q', '-t', 'ed25519', '-C', 'vm', '-N', '', '-f', root/key], check=True)
    install(root, 'known', 'vm '+(root/'server.pub').read_text())
    install(root, 'etc/ssh/sshd_config', '''Port 2222
AddressFamily inet
HostKey /server
AuthorizedKeysFile /client.pub
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
AllowUsers lab
DisableForwarding yes
PermitUserEnvironment no
PermitUserRC no
MaxSessions 1
MaxStartups 2
UsePAM no
PidFile /run/ssh.pid
''')
    # All credentials and endpoints are local to this disposable simulation.
    network = ipaddress.IPv4Network(((10 << 24) + (secrets.randbits(16) << 8), 24))
    install(root, 'lan', f'AP={network[1]}\nCLIENT={network[2]}\nMASK={network.netmask}\n')
    install(root, 'leases', f'''start {network[2]}
end {network[2]}
max_leases 1
interface wlan1
lease_file /run/leases
pidfile /run/dhcp.pid
option subnet {network.netmask}
option router {network[1]}
option lease 120
min_lease 30
''')
    name, secret = secrets.token_hex(10), secrets.token_hex(16)
    for mode, role in enumerate(['sta', 'ap']):
        settings = 'mode=2\nfrequency=2412' if mode else 'scan_freq=2412'
        install(root, role+'.conf', f'''ctrl_interface=/run/{role}
network={{
    ssid="{name}"
    psk="{secret}"
    proto=RSN
    pairwise=CCMP
    group=CCMP
    key_mgmt=WPA-PSK
    {settings}
}}
''')
    (root/'detached-vm').touch()
    for name in ['init', 'station']:
        install(root, name, (SRC/(name+'.sh')).read_text(), 0o755)
    install(root, 'lease', (SRC/'dhcp.sh').read_text(), 0o755)


def boot(folder, root, reference):
    image = folder/'lab.cpio'
    names = sorted(str(p.relative_to(root)) for p in root.rglob('*'))
    with image.open('wb') as stream:
        sp.run(['cpio', '-o', '--quiet', '-H', 'newc', '--owner=0:0'], cwd=root,
               input=('\n'.join(names)+'\n').encode(), stdout=stream, check=True)
    cmd = ['flock', '-w', '300', LOCK, 'timeout', '-k', '5', '200', QEMU,
           '-machine', 'virt,gic-version=3,virtualization=on', '-cpu', 'cortex-a76', '-smp', '2',
           '-accel', 'tcg,thread=single', '-m', '640', '-nodefaults', '-nic', 'none', '-no-reboot',
           '-display', 'none', '-monitor', 'none', '-serial', 'stdio', '-kernel', KERNEL, '-initrd', image]
    log = folder.parent/'console.log'
    with log.open('xb') as stream:
        result = sp.run(cmd, cwd=folder, stdin=sp.DEVNULL, stdout=stream, stderr=sp.STDOUT,
                        env=dict(PATH='/usr/bin:/bin', LC_ALL='C',
                                 LD_LIBRARY_PATH=str(QEMU.parents[1]/'lib/x86_64-linux-gnu')))
    lines = log.read_text(errors='replace').splitlines()
    print('VM', result.returncode, len(lines), flush=True)
    check('vm_exit', result.returncode, 0)
    for expected in reference:
        check('native_guest_agreement', lines.count(expected), 1)
    check('authenticated_lab_sessions', lines.count('H0 key login passed'), 2)
    check('reconnect', lines.count('H0 returned without USB or reboot'), 1)
    check('renewal', lines.count('H0 DHCP renewed without listener restart'), 1)
    check('vm_end', lines.count('DETACHED PASS'), 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--closed', type=Path, action='append', default=[],
                        help='additional completed BV21 30 minute run directory')
    args = parser.parse_args()
    os.umask(0o077)
    os.nice(8)
    pinned(KERNEL, 'ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591')
    pinned(DONOR, '3961978e512d07befd656dcc079043f9ebd433075a168a4ed9deae61979a4873')
    pinned(QEMU, '15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e')
    logs = Path(tempfile.mkdtemp(dir=SCRATCH, prefix='detached-'))
    print(logs, flush=True)
    with tempfile.TemporaryDirectory(dir=logs) as work:
        folder = Path(work)
        modules = folder/'modules'
        os.environ.update(TMPDIR=work)
        sp.run(['bash', SRC/'radios.sh', modules, ACM], stdout=sp.DEVNULL, check=True, timeout=400)
        root = folder/'guest'
        fixture(root, modules)
        reference = exercise(root, args.closed)
        boot(folder, root, reference)


if __name__ == '__main__':
    main()
