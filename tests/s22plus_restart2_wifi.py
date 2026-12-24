"""H0 guest only. Use the rendered station and real supplicant, no physical WLAN."""
from pathlib import Path
import os
import re
import shutil
import subprocess as sp
from tempfile import TemporaryDirectory

import s22plus_detached_vm as lab
from s22plus_detached_vm import install, check, pinned

HERE = lab.SRC.parent/'restart_trials'
BOARD = lab.SCRATCH/'restart2/capped/board-final'
WIFI = lab.OUTPUTS.parent/'analysis/s22plus-wifi-20261129/followup/debian-wifi/tree/usr'


def polls():
    """Replay an idle, busy, unavailable or ambiguous control peer without a NIC."""
    shell = (HERE/'association.sh').read_text()
    shell = shell.replace('/run/wpa-root/run/wpa.log', 'events').replace('>/dev/kmsg', '')
    shell = shell.replace('/run/net/wpa_cli', 'reply').replace('"$b" sleep 1', ':')
    stub = r'''
set -eu
b=busybox
matched() { test "$i" -ge 11; }
reply() {
    case "$7" in
        status) echo "wpa_state=$state_for_test" ;;
        reassociate) echo "$i" >>calls; echo "$answer" ;;
        *) exit 2 ;;
    esac
}
'''
    with TemporaryDirectory(dir=lab.SCRATCH) as td:
        root = Path(td)
        (root/'events').write_text('CTRL-EVENT-ASSOC-REJECT status_code=30\n'
                                   'CTRL-EVENT-DISCONNECTED reason=3 locally_generated=1\n'
                                   'CTRL-EVENT-AUTH-REJECT status_code=65536\n'
                                   'CTRL-EVENT-DISCONNECTED reason=secret\n')
        for state, ack, slots in [('DISCONNECTED','OK','4 10'), ('INACTIVE','FAIL','4'),
                                  ('SCANNING','OK',''), ('ASSOCIATING','OK',''),
                                  ('DISCONNECTED','','4')]:
            (root/'calls').write_text('')
            proc = sp.run(['busybox','sh','-c',stub+shell], text=True, cwd=root, timeout=3,
                          env=dict(PATH='/usr/bin:/bin', state_for_test=state, answer=ack),
                          capture_output=True)
            check('ack', proc.returncode, int(ack!='OK'))
            check('requests', ' '.join((root/'calls').read_text().split()), slots)
            check('one_line', len(proc.stdout.splitlines()), 1)
            check('codes', proc.stdout.endswith('status_code=30 reason=3\n'), True)
        print('PASS BusyBox backoff, busy state, refusal, missing acknowledgement and codes')


def guest(root, modules):
    lab.fixture(root, modules)
    for tool, sha in [
        ('hostapd', '15830fd966fdf1fe6d9ee866d2833f89b1b491c06b23dee80a7dae893b6aba87'),
        ('hostapd_cli', '9cd5b554276f92b95ae66b8653d6906631376d6ca1e8af176a5c50e2cff92b38')]:
        binary = WIFI/'sbin'/tool
        pinned(binary, sha)
        shutil.copy(binary, root/'network'/tool)
    for lib in (WIFI/'lib/aarch64-linux-gnu').glob('libnl*.so.200'):
        if not (root/'network/lib'/lib.name).exists():
            (root/'network/lib').chmod(0o755)
            shutil.copy(lib, root/'network/lib'/lib.name)
    conf = (root/'sta.conf').read_text().replace('/run/sta', '/run/wpa_supplicant')
    ssid, psk = re.findall(r'(?:ssid|psk)="([a-f0-9]+)"', conf)
    install(root, 'network/ssid', ssid)
    install(root, 'sta.conf', conf.replace('scan_freq=', 'ieee80211w=1\n    scan_freq='))
    install(root, 'ap.conf', f'''interface=wlan1
driver=nl80211
ctrl_interface=/run/ap
ssid={ssid}
hw_mode=g
channel=1
wpa=2
wpa_passphrase={psk}
wpa_key_mgmt=WPA-PSK
rsn_pairwise=CCMP
ieee80211w=2
''')
    with sp.Popen(['zstd', '-dc', BOARD/'init.cpio.zst'], stdout=sp.PIPE) as decoder:
        script = sp.check_output(['cpio', '--quiet', '-i', '--to-stdout', 'network/station'],
                                 stdin=decoder.stdout, text=True)
        check('decode', decoder.wait(), 0)
    join = script[script.index('    matched()'):script.index('    event p\n')]
    check('association', join.endswith((HERE/'association.sh').read_text()), True)
    install(root, 'join', join)
    prefix = (root/'init').read_text().split('ap_on()')[0].replace('/model /rows','')
    install(root, 'init', prefix+(HERE/'hwsim.sh').read_text(), 0o755)
    c = r'''
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include "leave.inc"
int main(void) {
    int rc=wifi_leave();
    printf("check=disconnect_rc value=%d limit=0\n",rc);
    return rc!=0;
}
'''
    sp.run(['aarch64-linux-gnu-gcc', '-Wall', '-Werror', '-O2', '-static', '-I', HERE,
            '-x', 'c', '-', '-o', root/'leave'], input=c, text=True, check=True)
    sp.run(['file', root/'leave'], check=True)


def run(folder):
    lab.DONOR = lab.ROOT.parent/'android-native-init-lab-honey/workspace/private/scratch/ram30/board-final/init.cpio.gz'
    pinned(lab.KERNEL, 'ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591')
    pinned(lab.DONOR, '3961978e512d07befd656dcc079043f9ebd433075a168a4ed9deae61979a4873')
    pinned(lab.QEMU, '15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e')
    modules = folder.parent/'modules'
    if not modules.exists():
        sp.run(['bash', lab.SRC/'radios.sh', modules, lab.ACM], check=True)
    with TemporaryDirectory(dir=folder) as td:
        root = Path(td)/'guest'
        guest(root, modules)
        image = root.parent/'init.cpio'
        names = sorted(str(p.relative_to(root)) for p in root.rglob('*'))
        with image.open('wb') as stream:
            sp.run(['cpio', '-o', '--quiet', '-H', 'newc', '--owner=0:0'], cwd=root,
                   input=('\n'.join(names)+'\n').encode(), stdout=stream, check=True)
        cmd = ['flock', '-w', '2200', lab.LOCK, 'timeout', '-k', '5', '130', lab.QEMU,
               '-machine', 'virt,gic-version=3,virtualization=on', '-cpu', 'cortex-a76', '-smp', '2',
               '-accel', 'tcg,thread=single', '-m', '640', '-nodefaults', '-nic', 'none', '-no-reboot',
               '-display', 'none', '-monitor', 'none', '-serial', 'stdio', '-kernel', lab.KERNEL, '-initrd', image]
        log = folder/'console.log'
        with log.open('xb') as stream:
            sp.run(cmd, stdin=sp.DEVNULL, stdout=stream, stderr=sp.STDOUT, cwd=td, check=True,
                   env=dict(PATH='/usr/bin:/bin', LC_ALL='C', TMPDIR=td,
                            LD_LIBRARY_PATH=str(lab.QEMU.parents[1]/'lib/x86_64-linux-gnu')))
        lines = log.read_text(errors='replace').splitlines()
        for expected in ('H0 stale PMF association retained', 'H0 stale AP cleared',
                         'H0 late AP enabled', 'H0 late AP cleared', 'RADIO PASS'):
            check(expected, lines.count(expected), 1)
        print('H0 stale and late PASS')


if __name__ == '__main__':
    import sys
    os.umask(0o077)
    os.nice(8)
    polls()
    folder = Path(sys.argv[1]).resolve()
    folder.relative_to(lab.SCRATCH)
    folder.mkdir()
    run(folder)
