"""One immutable S22+ enumeration image, with original-owner recovery."""
from pathlib import Path

import s22plus_boot_only_f1_transport as transport
from s22plus_native_records_v3 import private_path, read, require, verify

QUALIFICATION = '27a40fe23dfc9577251bde3d62c5b287e919bad12fb96b7eab876af7f50d5d39'
AP = '972a5b75f10ba77c515625bd5b776a5bc5b218f3bc2497963071b0851080531b'


def image_fields(root, receipt):
    import s22plus_mainline_profile_v1 as profile

    require(receipt['sha256'] == QUALIFICATION, 'unqualified Wi-Fi enumeration build')
    private_path(root, receipt['path'])
    q = read(verify(receipt))
    require(q['ap']['sha256'] == AP and q['member']['name'] == 'boot.img.lz4',
            'Wi-Fi enumeration package changed')
    for item in (q['client'], q['known']):
        private_path(root, item['path'])
        verify(item)
    verify(q['ssh'], maximum=32 << 20)
    image = dict(schema=profile.WIFI_SCHEMA, profile=profile.PROFILE, version=profile.VERSION,
                 namespace=profile.NAMESPACE, run_id_hex=AP[:32], qualification=receipt, ap=q['ap'],
                 member=q['member'], runtime_sources=dict(kernel_sha256=q['parts']['Image'],
                 dtb_sha256=q['parts']['dtb'], ramdisk_sha256=q['parts']['ramdisk']))
    return image, dict(wifi_enumeration=True, network=q['network'], client=q['client'],
                       known=q['known'], ssh=q['ssh'])


def image_binding(image, *, artifact_bytes=False):
    import s22plus_mainline_profile_v1 as profile

    expected, manifest = image_fields(profile.ROOT, image['qualification'])
    require(image == expected, 'enumeration image differs from the reviewed candidate')
    if artifact_bytes:
        ap = image['ap']
        with transport.pin_boot_only_ap(private_path(profile.ROOT, ap['path']), label='Wi-Fi enumeration',
                                        expected_size=ap['size'], expected_sha256=AP) as fd:
            require(transport.boot_only_member_receipt(fd, label='Wi-Fi enumeration') == image['member'],
                    'enumeration boot member changed')
    return manifest
