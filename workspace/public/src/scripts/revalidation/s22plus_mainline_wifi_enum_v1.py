"""One immutable S22+ enumeration image, with original-owner recovery."""
from pathlib import Path

import s22plus_boot_only_f1_transport as transport
from s22plus_native_records_v3 import private_path, read, require, verify

QUALIFICATION = '68db91308dc68810cd19787d42b09b154a0ab0a55f90706535fdd76a55cc2e35'
AP = 'e026ff34419dcb98cf36fcc4817d79b1531a514893bd90a4b816330a4a93c10b'


def image_fields(root, receipt):
    import s22plus_mainline_profile_v1 as profile

    station = receipt['sha256'] != QUALIFICATION
    if station:
        from s22plus_mainline_wifi_station_v1 import STATION_TRIALS
        require(receipt['sha256'] in STATION_TRIALS, 'unqualified Wi-Fi station build')
        expected_ap = STATION_TRIALS[receipt['sha256']]
    else:
        expected_ap = AP
    private_path(root, receipt['path'])
    q = read(verify(receipt))
    require(q['ap']['sha256'] == expected_ap and q['member']['name'] == 'boot.img.lz4',
            'Wi-Fi enumeration package changed')
    from s22plus_wifi_odin_preflight_v1 import verify_evidence
    private_path(root, q['odin_preflight']['path'])
    coverage = read(verify(q['odin_preflight']))
    require(set(coverage) == {'candidate', 'rollback'}, 'missing Odin parser coverage')
    rollback = read(root / 'workspace/public/src/device-action/profiles/s22plus_fyg8.json')['rollback']['ap']
    original = dict(rollback, path=str(root / rollback['path']))
    verify_evidence(root, q['ap'], coverage['candidate'])
    verify_evidence(root, original, coverage['rollback'])
    for item in (q['client'], q['known']):
        private_path(root, item['path'])
        verify(item)
    verify(q['ssh'], maximum=32 << 20)
    image = dict(schema=profile.STATION_SCHEMA if station else profile.WIFI_SCHEMA, profile=profile.PROFILE, version=profile.VERSION,
                 namespace=profile.NAMESPACE, run_id_hex=expected_ap[:32], qualification=receipt, ap=q['ap'],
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
                                        expected_size=ap['size'], expected_sha256=ap['sha256']) as fd:
            require(transport.boot_only_member_receipt(fd, label='Wi-Fi enumeration') == image['member'],
                    'enumeration boot member changed')
    return manifest
