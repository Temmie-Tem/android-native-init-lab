"""Exercise Odin's AP parser on the final delivery pathname with no USB visible."""
import os
from pathlib import Path
import device_action_raw_capture_v1 as raw

from s22plus_native_records_v3 import pin, private_path, read, require, verify
from s22plus_boot_only_f1_transport import pin_boot_only_ap, pin_regular_file, revalidate_pinned_path

EMPTY_NODE = '/dev/bus/usb/999/999'
SANDBOX = '''set -eu
/usr/bin/mount --make-rprivate /
/usr/bin/mount -t tmpfs -o nosuid,nodev,noexec none /dev
/usr/bin/mount -t tmpfs -o nosuid,nodev,noexec none /sys
test ! -e /dev/bus/usb
test ! -e /sys/bus/usb
exec "$1" --reboot -a "$2" -d "$3"
'''


def check_output(path, code, stdout, stderr):
    expected = f'Reboot into normal mode\nCheck file : {path}\n{EMPTY_NODE}\nNo such file or directory\nusb device Fail\n'
    require(code == 1 and stdout == os.fsencode(expected) and stderr == b'',
            'Odin did not accept the exact delivery path and reach the isolated missing-device check')


def verify_evidence(root, ap, evidence):
    path = private_path(root, ap['path'])
    profile = read(root / 'workspace/public/src/device-action/profiles/s22plus_fyg8.json')
    odin = profile['transport']['odin']
    require(path.name == 'AP.tar.md5' and evidence['odin'] == odin and evidence['ap'] == ap
            and evidence['status'] == 'ODIN_ACCEPTED_AP_NO_DEVICE' and evidence['device_actions'] == 0,
            'Wi-Fi Odin evidence is for a different input')
    verify_capture(path, evidence['capture'])


def verify_capture(path, capture):
    """Verify captured streams against the AP path recorded by Odin."""
    handle = raw.load_handle(verify(capture))
    require(not handle.timed_out and not handle.output_exceeded and handle.producer_error_type is None,
            'incomplete isolated Odin capture')
    check_output(path, handle.returncode, raw.read_stdout(handle, maximum=8192),
                 raw.read_stderr(handle, maximum=4096))


def qualify(root, ap, folder):
    root = Path(root)
    path = private_path(root, ap['path'])
    profile = read(root / 'workspace/public/src/device-action/profiles/s22plus_fyg8.json')
    odin = profile['transport']['odin']
    exe = Path(odin['path'])
    require(path.name == 'AP.tar.md5', 'deliver the packaged artifact as AP.tar.md5')
    require(pin(exe, maximum=32 << 20) == odin, 'Odin executable differs')
    rollback = profile['rollback']['ap']
    is_original = path == root/rollback['path'] and ap['sha256'] == rollback['sha256']
    with pin_boot_only_ap(path, label='Wi-Fi H0 Odin', expected_size=ap['size'], expected_sha256=ap['sha256'],
                          require_deterministic_metadata=not is_original) as pinned:
        with pin_regular_file(exe, label='H0 Odin', expected_size=odin['size'], expected_sha256=odin['sha256']) as binary:
            def guard():
                revalidate_pinned_path(pinned)
                revalidate_pinned_path(binary)
            handle = raw.acquire_command(['/usr/bin/unshare', '-Urnm', '/bin/sh', '-ec', SANDBOX, 'sh',
                                          str(exe), str(path), EMPTY_NODE], folder, 'isolated-odin',
                                         timeout=20, stdout_maximum=8192, stderr_maximum=4096,
                                         env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, before_spawn=guard)
            guard()
    evidence = dict(status='ODIN_ACCEPTED_AP_NO_DEVICE', odin=odin, ap=ap, device_actions=0,
                    capture=pin(handle.receipt_path))
    verify_evidence(root, ap, evidence)
    return evidence
