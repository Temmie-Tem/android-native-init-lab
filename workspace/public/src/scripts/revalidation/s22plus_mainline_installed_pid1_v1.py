"""Enrolled single-mount installed-init child of the bounded FYG8 server goal."""
import errno
from pathlib import Path

import s22plus_mainline_profile_v1 as profile
from s22plus_native_records_v3 import pin, read, require, verify

POLICY = 'docs/operations/S22PLUS_MAINLINE_SINGLE_MOUNT_V1.md'
BASE = 'workspace/private/outputs/s22plus-single-mount-h0-20261202-1'
IMAGE = 'c4b5d81ceaa53234f26ba60eec4f43debf12a5113b07753900225b97b7e0ce03'
MANIFEST = 'ff4a2d0db282a9e037e5f5c3d6d94d0dde461d4db56e1fc1f1fe42b9b32b2637'
SOURCES = (
    'workspace/public/src/scripts/revalidation/s22plus_mainline_installed_pid1_v1.py',
    'workspace/public/src/mainline/s22plus_root_handoff_h0/single_mount_intake.py',
    'workspace/public/src/mainline/s22plus_root_handoff_h0/host_intake.py',
    'workspace/public/src/mainline/s22plus_root_handoff_h0/post_wire.py',
    'workspace/public/src/mainline/s22plus_ufs_link_h0/link_wire.py',
    'workspace/public/src/mainline/s22plus_ufs_link_h0/report_modes.py',
    'workspace/public/src/mainline/s22plus_ufs_link_h0/root_census_bounds.py',
)


def binding(image, *, artifact_bytes=False):
    base = profile.ROOT/BASE
    image_pin = pin(base/'image.json')
    manifest_pin = pin(base/'pid1/init/result.json')
    require(image_pin['sha256'] == IMAGE and manifest_pin['sha256'] == MANIFEST and
            read(verify(image_pin)) == image, 'single-mount image or manifest differs')
    manifest = read(verify(manifest_pin))
    require(verify(image['key'], maximum=32) == Path(manifest['key_path']), 'single-mount observer key changed')
    verify(image['qualification'])
    if artifact_bytes:
        ap = image['ap']
        with profile.transport.pin_boot_only_ap(Path(ap['path']), label='installed PID1',
                expected_size=ap['size'], expected_sha256=ap['sha256']) as handle:
            require(profile.transport.boot_only_member_receipt(handle,label='installed PID1') == image['member'],
                    'single-mount AP member differs')
    return dict(manifest, debian_ram=dict(schema=profile.codec.LINK_SCHEMA, observer=manifest['observer'],
                inittab_sha256='bb9ce46a1388192b3dfd5eb8af5bf464d1283b03853953e236c348698b01ff99'),
                report_version=22, witness_floor_ms=60000, usb_route=True)


def validate(root, task):
    require(root == profile.ROOT, 'single-mount owner checkout differs')
    binding(task['N'], artifact_bytes=True)


def classify(root, operation, terminal):
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_mainline_ufs_access_v1 import rederive_return
    directory = Path(operation['task']['path']).parent/'operation-0001'
    require(read(directory/'operation.json') == operation, 'different installed PID1 operation')
    link = rederive_return(Adapter(root, directory), operation)['link']
    facts = link['result']
    historical = terminal['mainline']
    require(historical.get('ufs_evidence') == link and historical.get('installed_pid1') is facts['installed_pid1'],
            'installed PID1 terminal differs from original reports')
    if facts['installed_pid1'] and historical['status'] == 'PASS_MAINLINE_INSTALLED_PID1':
        return 'proved'
    require(historical['status'] == 'NO_PROOF' and not facts['load_errno'] and not facts['read_errno']
            and facts['post_errno'] == errno.EBUSY, 'unresolved single-mount outcome')
    return 'expected-negative'
