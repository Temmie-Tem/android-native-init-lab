"""Prospective rev94 M2 owner. Its exact independent enrollment is separate."""
from pathlib import Path
import ipaddress

import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_smp_v1 as smp
from s22plus_native_records_v3 import pin, private_path, read, require, verify

POLICY = 'docs/operations/S22PLUS_MAINLINE_SERVICE_RECONNECT_V1.md'
SCOPE = 'S22PLUS_MAINLINE_GOAL_INSTALLED_SERVICE_RECONNECT_V1'
DELIVERY = Path('workspace/private/outputs/s22plus-m2-active-stop-20261203')
DELIVERY_SHA = '0e1191bd5caa0c6753240e176fa3ca82bfdd2adbc7d5b0f04d248763b7be6981'
AP_SHA = 'e84fff7b4fb96fdc8fecd25a411b21469e3be279a00be196fb7ca44677c529c1'
MAIN = 'workspace/public/src/mainline/s22plus_service_reconnect_h0/'
SOURCES = tuple(sorted({*smp.SOURCES, POLICY,
    'workspace/public/src/scripts/revalidation/s22plus_mainline_m2_v1.py',
    *(MAIN+n for n in ('m2_host.py','m2_wire.py','m2_proto.h','m2_result.h','m2_build.py',
                       'service_supervisor.c','supervisor_confinement.h','m2-lease'))}))


def source_pins(root):
    return [dict(pin(root/p), path=p) for p in SOURCES]


def expected_image(root):
    folder = root/DELIVERY/'candidate'
    descriptor = pin(private_path(root, root/DELIVERY/'delivery/candidate.json'))
    require(descriptor['sha256'] == DELIVERY_SHA, 'different M2 delivery')
    d = read(verify(descriptor))
    index = pin(root/DELIVERY/'delivery/artifacts.json')
    require(index['sha256']=='3b6bc8fe9d037d75c2f00daf25dffa7cfa17b14a11f1f320a7526977425fde7c',
            'different M2 artifact set')
    artifacts = read(verify(index))
    g = read(verify(d['guest']))
    static = read(verify(d['static']))
    require(d['ap']['sha256'] == AP_SHA and d['ap']['path'] == str(folder/'AP.tar.md5') and
            g['vm'] is False and d['candidate_id'] == g['candidate_id'] and static['ap']['sha256'] == AP_SHA and
            static['guest']['sha256'] == d['guest']['sha256'] and static['status'] == 'M2_EXACT_H0_IMAGE_CHECKED',
            'different qualified M2 identity')
    for name in ('init/result.json','loader/result.json','guest/init/result.json','verified-image.json'):
        verify(artifacts[name])
    usb = ipaddress.IPv4Interface(g['network']['host_ip']+'/'+g['network']['netmask'])
    wlan = ipaddress.IPv4Interface(d['lan_plan']['host'])
    require(str(wlan.ip) == g['lan_peer'] and d['lan_plan']['usb_network'] == str(usb.network)
            and not wlan.network.overlaps(usb.network) and artifacts['AP.tar.md5'] == d['ap']
            and artifacts['guest/init/key.bin'] == d['key']
            and read(verify(d['odin']))['status'] == 'ODIN_ACCEPTED_AP_NO_DEVICE', 'different M2 image binding')
    runtime = {name:artifacts[rel] for name,rel in (
        ('kernel','runtime/Image'),('loader','loader/loader.bin'),('init','runtime/init'),
        ('observer','guest/init/observer'),('dtb','runtime/dtb'),('initramfs','guest/init/initramfs.cpio.gz'),
        ('module','runtime/g0q_ml030.ko'))}
    return dict(schema=profile.M2_SCHEMA,profile=profile.PROFILE,namespace=profile.NAMESPACE,version=profile.VERSION,
            run_id_hex=d['candidate_id'][:32],ap=d['ap'],member=d['member'],key=d['key'],qualification=descriptor,
            debian_ram=descriptor,download_return=descriptor,ufs_link=True,runtime_sources=runtime,
            lan_plan=d['lan_plan'],lan_files=d['lan_files'])


def binding(image, *, artifact_bytes=False):
    root = profile.ROOT
    require(image == expected_image(root), 'different M2 image')
    d = read(verify(image['qualification']))
    guest = read(verify(d['guest']))
    folder = root/DELIVERY/'candidate'
    for row in [*image['lan_files'].values(),image['key']]:
        verify(row, maximum=16<<20)
    if artifact_bytes:
        require(smp.member_receipt(image['ap']) == image['member'], 'different delivered M2 member')
        for row in image['runtime_sources'].values():
            verify(row,maximum=128<<20)
    rt = image['runtime_sources']
    original = read(folder/'init/result.json')
    return dict(guest, port=47649, key_path=image['key']['path'], init=rt['init'], observer=rt['observer'], dtb=rt['dtb'],
                initrd_address=original['initrd_address'], kernel_release=original['kernel_release'],
                initramfs=rt['initramfs'], lan_plan=image['lan_plan'], lan_files=image['lan_files'],
                debian_ram=dict(schema=profile.codec.SMP_SCHEMA, observer=rt['observer'], inittab_sha256=smp.INITTAB_SHA),
                report_version=22, witness_floor_ms=60000, usb_route=True)


def validate(root, task):
    require(root == profile.ROOT, 'different M2 owner root')
    binding(task['N'],artifact_bytes=True)


def classify(root, operation, terminal):
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_mainline_ufs_access_v1 import rederive_return
    op = Path(operation['task']['path']).parent/'operation-0001'
    owner = Adapter(root,op)
    returned = rederive_return(owner,operation)
    link = returned['link']
    actual = link['result']
    historical = terminal['mainline']
    require(historical['ufs_evidence'] == link and historical['original_a_return_proved'] is True and
            historical['automatic_download_return_proved'] is True and returned['accepted'],
            'M2 original-owner closure is unresolved')
    require(historical['status'] == actual['verdict'], 'different M2 terminal verdict')
    if actual['verdict'] == 'PASS_INSTALLED_SERVICE_RECONNECT_V1':
        return 'proved'
    if actual['verdict'] == 'NO_PROOF':
        evidence = actual['m2']
        require(evidence['write_free'] and evidence['cleanup'] and evidence['lifecycle']['monitor_errno'] != 0,
                'unexplained M2 incomplete result; do not advance the goal')
        return 'expected-negative'
    require(actual['verdict'].startswith('EXPECTED_NEGATIVE_'), 'M2 result is unproved; do not advance the goal')
    return 'expected-negative'
