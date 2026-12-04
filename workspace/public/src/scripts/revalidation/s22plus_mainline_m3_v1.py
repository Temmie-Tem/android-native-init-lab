"""Exact S22+ attended USB service measurement following the healthy M2 return."""
from pathlib import Path
import json

import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_m2_v1 as m2
from s22plus_native_records_v3 import digest, pin, read, read_bytes, require, verify

POLICY = profile.M3_POLICY
SCOPE = 'S22PLUS_MAINLINE_GOAL_INSTALLED_SHORT_LOAD_V1'
DELIVERY = Path('workspace/private/outputs/s22plus-m3-baseline-h0-20261204')
PREDECESSOR = '14673e298362e8b8b2380298d5cf90352ca82b0463fd7bec4d5b218ca0a42e43'
AP_SHA = 'acb934594e868318e42e44cbf443e00b69c27ceec88524fcd8387fe58d4807ef'
DESCRIPTOR_SHA = '3a66d9e4debe23715f4b6a7b2c155e17bcceb72975c07b1045ebc412cc69d557'
INDEX_SHA = '27f05729695eb3c73919d8fce591f1eefaa400131c854b83c2783c54b88ee234'
MAIN = 'workspace/public/src/mainline/s22plus_m3_short_h0/'
SOURCES = tuple(sorted({*m2.SOURCES, POLICY,
    'workspace/public/src/scripts/revalidation/s22plus_mainline_m3_v1.py',
    *(MAIN+n for n in ('m3_host.py','m3_build.py','m3_result.h','m3_proto.h','m3_owner.h','load_worker.c'))}))


def source_pins(root):
    return [dict(pin(root/path), path=path) for path in SOURCES]


def authenticated_json(path, expected):
    data = read_bytes(path)
    require(digest(data)==expected, 'M3 signed input digest differs')
    return json.loads(data)


def expected_image(root):
    folder = root/DELIVERY/'candidate'
    descriptor = pin(root/DELIVERY/'delivery/candidate.json')
    index = pin(root/DELIVERY/'delivery/artifacts.json')
    require(descriptor['sha256']==DESCRIPTOR_SHA and index['sha256']==INDEX_SHA, 'M3 delivery differs')
    d, assets = read(verify(descriptor)), read(verify(index))
    guest, check = read(verify(d['guest'])), read(verify(d['static']))
    require(d['predecessor_closure_sha256']==PREDECESSOR and d['schema']=='s22plus-m3-short-delivery-v1'
            and d['ap']==assets['AP.tar.md5'] and d['ap']['path']==str(folder/'AP.tar.md5') and d['ap']['sha256']==AP_SHA
            and check['status']=='M3_EXACT_H0_IMAGE_CHECKED' and check['ap']['sha256']==AP_SHA
            and check['guest']['sha256']==d['guest']['sha256'] and guest['schema']=='s22plus-m3-short-guest-h0-v1'
            and guest['vm'] is False and d['candidate_id']==guest['candidate_id']
            and d['key']==assets['guest/init/key.bin'] and read(verify(d['odin']))['ap']==d['ap'],
            'different qualified M3 image')
    rt = {role:assets[path] for role,path in (
        ('kernel','runtime/Image'),('loader','loader/loader.bin'),('init','runtime/init'),('observer','guest/init/observer'),
        ('dtb','runtime/dtb'),('initramfs','guest/init/initramfs.cpio.gz'),('module','runtime/g0q_ml030.ko'))}
    return dict(schema=profile.M3_SCHEMA, profile=profile.PROFILE,namespace=profile.NAMESPACE,version=profile.VERSION,
                run_id_hex=d['candidate_id'][:32],ap=d['ap'],member=d['member'],key=d['key'],qualification=descriptor,
                debian_ram=descriptor,download_return=descriptor,ufs_link=True,runtime_sources=rt,
                lan_plan=d['lan_plan'],lan_files=d['lan_files'])


def binding(image, *, artifact_bytes=False):
    root=profile.ROOT
    require(image==expected_image(root), 'unqualified M3 image')
    assets=authenticated_json(root/DELIVERY/'delivery/artifacts.json',INDEX_SHA)
    init=root/DELIVERY/'candidate/init/result.json'
    require(assets['init/result.json']['path']==str(init), 'M3 init manifest path differs')
    original=authenticated_json(init,assets['init/result.json']['sha256'])
    return m2.runtime_binding(image,original,artifact_bytes=artifact_bytes)


def validate(root, task):
    require(root==profile.ROOT, 'different M3 target root')
    binding(task['N'],artifact_bytes=True)


def classify(root, operation, terminal):
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_mainline_ufs_access_v1 import rederive_return
    op=Path(operation['task']['path']).parent/'operation-0001'
    result=rederive_return(Adapter(root,op),operation)
    link=result['link']
    saved=terminal['mainline']
    measured=link['result']['m3']
    require(result['accepted'] and saved['ufs_evidence']==link and saved['original_a_return_proved'] is True
            and saved['automatic_download_return_proved'] is True and measured['verdict']==saved['status']
            and measured['writes']==0 and measured['gate'] is not None, 'M3 original return or gate unresolved')
    if measured['verdict']=='PASS_M3_SHORT_BASELINE':
        return 'proved'
    require(measured['verdict']=='NO_PROOF' and measured['cleanup'] and
            measured['status'] in ('HOT','WARM','SENSOR','SSH','TIMING'), 'unresolved M3 result')
    return 'expected-negative'
