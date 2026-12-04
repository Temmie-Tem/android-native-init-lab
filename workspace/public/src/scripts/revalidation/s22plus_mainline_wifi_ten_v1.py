"""Exact attended ten-minute S22+ station continuity following the healthy M3 return."""
from pathlib import Path
import json
import ipaddress

import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_m2_v1 as m2
from s22plus_native_records_v3 import digest, pin, read, read_bytes, require, verify

POLICY = profile.LONG_POLICY
SCOPE = 'S22PLUS_MAINLINE_GOAL_INSTALLED_WIFI_TEN_MINUTE_V1'
DELIVERY = Path('workspace/private/outputs/s22plus-wifi-ten-minute-qualified-h0-20261204-2')
PREDECESSOR = 'c4d8773c9cf4c59110a8b067012e281a9aab3afa3476607dda4abc01dd43f33b'
AP_SHA = '496e23234e788cd7a3efae76e176ce4cf422933c90afb6aaaf659a685bd11dc9'
DESCRIPTOR_SHA = 'eb1a89d817a57fcc112b09ebdd8d6f599b1006b18b2cab3854a38cf4e2974519'
INDEX_SHA = '011a0cf3139fa7abe986b6cd85d6899e3679adec67733489a03b8f8c7ec8d403'
MAIN = 'workspace/public/src/mainline/s22plus_wifi_ten_minute_h0/'
SOURCES = tuple(sorted({*m2.SOURCES, POLICY,
    'workspace/public/src/scripts/revalidation/s22plus_mainline_m3_v1.py',
    'workspace/public/src/scripts/revalidation/s22plus_mainline_wifi_ten_v1.py',
    'workspace/public/src/mainline/s22plus_m3_short_h0/m3_host.py',
    *(MAIN+n for n in ('collector.py','build.py','build_dhcp.py','udhcpc-renew.patch','long_result.h','long_proto.h','long_owner.h','long_station.h','thermal.h','station_watch.h','mlme_watch.h'))}))


def source_pins(root):
    return [dict(pin(root/path), path=path) for path in SOURCES]


def authenticated_json(path, expected):
    data = read_bytes(path)
    require(digest(data)==expected, 'ten-minute signed input digest differs')
    return json.loads(data)


def expected_image(root):
    folder = root/DELIVERY/'candidate'
    descriptor = pin(root/DELIVERY/'delivery/candidate.json')
    index = pin(root/DELIVERY/'delivery/artifacts.json')
    require(descriptor['sha256']==DESCRIPTOR_SHA and index['sha256']==INDEX_SHA, 'ten-minute delivery differs')
    d, assets = read(verify(descriptor)), read(verify(index))
    guest, check = read(verify(d['guest'])), read(verify(d['static']))
    require(d['predecessor_closure_sha256']==PREDECESSOR and d['schema']=='s22plus-wifi-ten-minute-delivery-v1'
            and d['ap']==assets['AP.tar.md5'] and d['ap']['path']==str(folder/'AP.tar.md5') and d['ap']['sha256']==AP_SHA
            and check['status']=='WIFI_TEN_EXACT_H0_IMAGE_CHECKED' and check['ap']['sha256']==AP_SHA
            and check['guest']['sha256']==d['guest']['sha256'] and guest['schema']=='s22plus-wifi-ten-minute-guest-h0-v1'
            and guest['vm'] is False and d['candidate_id']==guest['candidate_id']
            and d['key']==assets['guest/init/key.bin'] and read(verify(d['odin']))['ap']==d['ap'],
            'different qualified ten-minute image')
    wlan=ipaddress.IPv4Interface(d['lan_plan']['host'])
    usb=ipaddress.IPv4Interface(guest['network']['host_ip']+'/'+guest['network']['netmask'])
    require(str(wlan.ip)==guest['lan_peer'] and str(usb.network)==d['lan_plan']['usb_network']
            and not wlan.network.overlaps(usb.network) and check['lan_prefix']==wlan.network.prefixlen,
            'wrong fixed WLAN plan')
    rt = {role:assets[path] for role,path in (
        ('kernel','runtime/Image'),('loader','loader/loader.bin'),('init','runtime/init'),('observer','guest/init/observer'),
        ('dtb','runtime/dtb'),('initramfs','guest/init/initramfs.cpio.gz'),('module','runtime/g0q_ml030.ko'))}
    return dict(schema=profile.LONG_SCHEMA, profile=profile.PROFILE,namespace=profile.NAMESPACE,version=profile.VERSION,
                run_id_hex=d['candidate_id'][:32],ap=d['ap'],member=d['member'],key=d['key'],qualification=descriptor,
                debian_ram=descriptor,download_return=descriptor,ufs_link=True,runtime_sources=rt,
                lan_plan=d['lan_plan'],lan_files=d['lan_files'])


def binding(image, *, artifact_bytes=False):
    root=profile.ROOT
    require(image==expected_image(root), 'unqualified ten-minute image')
    assets=authenticated_json(root/DELIVERY/'delivery/artifacts.json',INDEX_SHA)
    init=root/DELIVERY/'candidate/init/result.json'
    require(assets['init/result.json']['path']==str(init), 'ten-minute init manifest path differs')
    original=authenticated_json(init,assets['init/result.json']['sha256'])
    return m2.runtime_binding(image,original,artifact_bytes=artifact_bytes)


def validate(root, task):
    require(root==profile.ROOT, 'different ten-minute target root')
    binding(task['N'],artifact_bytes=True)


def classify(root, operation, terminal):
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_mainline_ufs_access_v1 import rederive_return
    op=Path(operation['task']['path']).parent/'operation-0001'
    result=rederive_return(Adapter(root,op),operation)
    link=result['link']
    saved=terminal['mainline']
    measured=link['result']['wifi_ten']
    require(result['accepted'] and saved['ufs_evidence']==link and saved['original_a_return_proved'] is True
            and saved['automatic_download_return_proved'] is True and measured['verdict']==saved['status']
            and measured['writes']==0 and measured['gate'] is not None, 'ten-minute original return or gate unresolved')
    if measured['verdict']=='PASS_INSTALLED_WIFI_TEN_MINUTES':
        return 'proved'
    require(measured['verdict']=='NO_PROOF' and measured['cleanup'] and
            measured['status'] in ('THERMAL','SENSOR','SSH','TIMING','STATION'), 'unresolved ten-minute result')
    return 'expected-negative'


def exact_arrival_span(image):
    # The original A path must survive loss of the N file after its durable intent.
    require(image.get('schema')==profile.LONG_SCHEMA and image.get('profile')==profile.PROFILE and
            image['ap']['sha256']==AP_SHA and len(AP_SHA)==64 and
            image['qualification']['sha256']==DESCRIPTOR_SHA, 'wrong extended arrival owner')
    return 930_000_000_000


def require_return_reserve(image,grant,now):
    # Original A transport (240s), Android ready wait (180s), seven fixed health reads (260s).
    require(now+exact_arrival_span(image)+680_000_000_000<=grant['deadline_ns'],
            'insufficient original-A transfer and health reservation')
