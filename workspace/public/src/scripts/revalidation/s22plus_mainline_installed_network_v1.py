"""One FYG8 image for both installed-root network milestones."""
from pathlib import Path

import s22plus_mainline_profile_v1 as profile
from s22plus_native_records_v3 import pin, read, require, verify
from s22plus_mainline_installed_pid1_v1 import SOURCES as PID1_SOURCES

POLICY='docs/operations/S22PLUS_MAINLINE_INSTALLED_NETWORK_V1.md'
BASE='workspace/private/outputs/s22plus-installed-network-h0-20261202-1'
IMAGE_SHA='2ed82dff7b4c07eb1e0922cc7e5f6d36acc14ed1a784edf5b828b47e44311fe6'
SOURCES=(*PID1_SOURCES,'workspace/public/src/scripts/revalidation/s22plus_mainline_installed_network_v1.py',
         'workspace/public/src/scripts/revalidation/s22plus_installed_lan_observation_v1.py',
         'workspace/public/src/mainline/s22plus_installed_network_h0/lan.py',
         'workspace/public/src/mainline/s22plus_installed_network_h0/pass_fd.py')


def binding(image, *, artifact_bytes=False):
    base=profile.ROOT/BASE
    admitted=pin(base/'image-final.json')
    require(admitted['sha256']==IMAGE_SHA and read(verify(admitted))==image and profile.integrated_network(image),
            'unregistered installed-network candidate')
    qualification=read(verify(image['qualification']))
    ir=read(verify(qualification['manifest']))
    require(qualification['status']=='QUALIFIED_H0_ONLY' and qualification['ap']==image['ap'] and
            verify(image['key'],maximum=32)==Path(ir['key_path']), 'network qualification or observer key differs')
    for f in image['lan_files'].values(): verify(f,maximum=16<<20)
    if artifact_bytes:
        ap=image['ap']
        with profile.transport.pin_boot_only_ap(Path(ap['path']), label='installed network',
                expected_size=ap['size'],expected_sha256=ap['sha256']) as handle:
            require(profile.transport.boot_only_member_receipt(handle,label='installed network')==image['member'],
                    'installed network AP member differs')
    return dict(ir,debian_ram=dict(schema=profile.codec.LINK_SCHEMA,observer=ir['observer'],
                inittab_sha256='bb9ce46a1388192b3dfd5eb8af5bf464d1283b03853953e236c348698b01ff99'),
                lan_plan=image['lan_plan'],lan_files=image['lan_files'],report_version=22,witness_floor_ms=60000,usb_route=True)


def validate(root,task):
    require(root==profile.ROOT,'installed-network owner checkout differs')
    binding(task['N'],artifact_bytes=True)


def classify(root,operation,terminal):
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_mainline_ufs_access_v1 import rederive_return
    directory=Path(operation['task']['path']).parent/'operation-0001'
    require(read(directory/'operation.json')==operation,'different installed-network operation')
    link=rederive_return(Adapter(root,directory),operation)['link']
    proof=link['result']; historical=terminal['mainline']
    require(historical.get('ufs_evidence')==link and historical.get('installed_pid1') is proof['installed_pid1']
            and historical.get('installed_wifi_gateway') is proof['wifi_ok'] and historical.get('installed_lan_ssh') is proof['lan_ssh'],
            'installed gateway or LAN SSH terminal differs from its captures')
    if proof['lan_ssh'] and proof['wifi_ok'] and historical['status']=='PASS_INSTALLED_LAN_SSH':
        return 'proved-both-network-topics'
    if proof['wifi_ok'] and historical['status']=='PASS_INSTALLED_WIFI':
        return 'proved'
    raise ValueError('unresolved installed network observation; inspect the closed owner')
