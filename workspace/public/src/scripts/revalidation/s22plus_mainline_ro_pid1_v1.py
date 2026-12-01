"""One immutable FYG8 read-only installed-PID1 image and its initial RAM wire view."""
from pathlib import Path

import s22plus_mainline_profile_v1 as profile
from s22plus_native_records_v3 import pin, publish, read, require, verify

ROOT = profile.ROOT
OUTPUTS = ROOT/'workspace/private/outputs'
PACKAGE = OUTPUTS/'s22plus-installed-sysv-handoff-h0-20261202-1/handset2'
PREDECESSOR = profile.RO_PID1_PREDECESSOR
OWNER = profile.RO_PID1_OWNER
AP_SHA = 'dc6587a27d1bde89feccf4ce9d020b54c471321732a14f52acad5fcc240c7b60'
KEY_SHA = 'fa28b4a34f6a18a24658bc1dcf7e3f036fcd10134d1355bd9b41dc9b6adcb215'
MEMBER = {'name': 'boot.img.lz4', 'size': 27828831, 'sha256': '3e07206e03098333869d6722eaa26535facdfc6008509b8c93f4a1c835f66774'}
RECORDS = {
    'init/result.json':'56abf6d40b045a46135d69ba34b5e70f8466dc0922639bfb695911c299c65038',
    'loader/result.json':'4d053dd2e85de639d092ee6bcb2dedabd7bc26354c7eaa9a0ea3c2f876455b28',
    'package/result.json':'a4b7e6cc9d2bc7af9d79043aba3820f49a0b8ceeabc89de4036491a2d03d899f',
}


def inputs():
    values = []
    for name, expected in RECORDS.items():
        receipt = pin(PACKAGE/name)
        require(receipt['sha256'] == expected,'retained PID1 declaration changed')
        values.append(read(verify(receipt)))
    return values


def expected_image():
    manifest, loader, package = inputs()
    key = pin(Path(manifest['key_path']),maximum=32)
    require(key['size']==32 and key['sha256']==KEY_SHA,'PID1 observer key changed')
    ap = package['copies'][0]['ap']
    require(ap['sha256']==AP_SHA,'PID1 AP differs')
    qualification = pin(PACKAGE/'package/result.json')
    kernel = loader['kernel']
    runtime = dict(kernel=dict(path=kernel['image'],sha256=kernel['sha256'],size=kernel['file_size']),
                   loader=loader['loader'], init=manifest['init'], observer=manifest['observer'],
                   dtb=manifest['dtb'], initramfs=manifest['initramfs'],
                   module=manifest['handoff_members']['usr/lib/g0q_ml030.ko'])
    image = dict(schema=profile.RO_PID1_SCHEMA, profile=profile.PROFILE, namespace=profile.NAMESPACE,
                 version=profile.VERSION, run_id_hex=manifest['candidate_id'][:32], ap=ap, key=key,
                 ufs_link=True, qualification=qualification, debian_ram=qualification,
                 download_return=qualification, runtime_sources=runtime)
    return image, manifest


def prepare():
    image, _ = expected_image()
    with profile.transport.pin_boot_only_ap(Path(image['ap']['path']),label='read-only installed PID1',
            expected_size=image['ap']['size'],expected_sha256=AP_SHA) as handle:
        image['member'] = profile.transport.boot_only_member_receipt(handle,label='installed PID1')
    return publish(OWNER/'image.json',image)


def binding(image, *, artifact_bytes=False):
    expected, manifest = expected_image()
    # This is the compressed member of the exact independently packaged AP.
    expected['member'] = MEMBER
    require(image==expected,'exact installed PID1 image binding differs')
    if artifact_bytes:
        with profile.transport.pin_boot_only_ap(Path(image['ap']['path']),label='installed PID1',
                expected_size=image['ap']['size'],expected_sha256=AP_SHA) as handle:
            require(profile.transport.boot_only_member_receipt(handle,label='installed PID1')==MEMBER,
                    'PID1 boot-only archive member differs')
    # Only the initial RAM witness uses the existing Download/link wire schema.
    return dict(manifest, debian_ram=dict(schema=profile.codec.LINK_SCHEMA, observer=manifest['observer'],
                inittab_sha256='bb9ce46a1388192b3dfd5eb8af5bf464d1283b03853953e236c348698b01ff99'),
                report_version=22,witness_floor_ms=60000,usb_route=True)
