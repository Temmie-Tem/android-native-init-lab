"""Exact attended ten-minute S22+ station continuity following the healthy M3 return."""
from pathlib import Path
import json
import ipaddress
import struct
from typing import NamedTuple

import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_m2_v1 as m2
from s22plus_native_records_v3 import digest, pin, read, read_bytes, require, verify

POLICY = profile.LONG_POLICY
SCOPE = 'S22PLUS_MAINLINE_GOAL_INSTALLED_WIFI_TEN_MINUTE_V1'
class Candidate(NamedTuple):
    directory: Path
    ap: str
    descriptor: str
    index: str
    predecessor: str
    guest_schema: str


FIRST = Candidate(
    Path('workspace/private/outputs/s22plus-wifi-ten-minute-qualified-h0-20261204-2'),
    '496e23234e788cd7a3efae76e176ce4cf422933c90afb6aaaf659a685bd11dc9',
    'eb1a89d817a57fcc112b09ebdd8d6f599b1006b18b2cab3854a38cf4e2974519',
    '011a0cf3139fa7abe986b6cd85d6899e3679adec67733489a03b8f8c7ec8d403',
    'c4d8773c9cf4c59110a8b067012e281a9aab3afa3476607dda4abc01dd43f33b',
    's22plus-wifi-ten-minute-guest-h0-v1')
DELIVERY = Path('workspace/private/outputs/s22plus-wifi-45-50-h0-20261204')
PREDECESSOR = 'c511705f78e54e8c7196981da4943c69b6f039825b06f7077d01a3d482cdf247'
AP_SHA = 'f55cd57d705411d74110eef1f5fe6017cb07f26b8c72a641388b94cbb9903fe7'
DESCRIPTOR_SHA = 'bfb1b70740887fe3ee6f4924c1d75609a43523d6da3f3a2fc371abdbcead87d3'
INDEX_SHA = 'c4c72f2f338ff870915e94078181449184d04a492a73aed34bef59ed67b1c45c'


def current_candidate():
    return Candidate(DELIVERY, AP_SHA, DESCRIPTOR_SHA, INDEX_SHA, PREDECESSOR,
                     's22plus-wifi-ten-minute-guest-h0-v2')


def candidate_for(image):
    return FIRST if image['ap']['sha256']==FIRST.ap else current_candidate()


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


def expected_image(root,candidate=None):
    if candidate is None:
        candidate=current_candidate()
    folder = root/candidate.directory/'candidate'
    descriptor = pin(root/candidate.directory/'delivery/candidate.json')
    index = pin(root/candidate.directory/'delivery/artifacts.json')
    require(descriptor['sha256']==candidate.descriptor and index['sha256']==candidate.index, 'ten-minute delivery differs')
    d, assets = read(verify(descriptor)), read(verify(index))
    guest, check = read(verify(d['guest'])), read(verify(d['static']))
    require(d['predecessor_closure_sha256']==candidate.predecessor and d['schema']=='s22plus-wifi-ten-minute-delivery-v1'
            and d['ap']==assets['AP.tar.md5'] and d['ap']['path']==str(folder/'AP.tar.md5') and d['ap']['sha256']==candidate.ap
            and check['status']=='WIFI_TEN_EXACT_H0_IMAGE_CHECKED' and check['ap']['sha256']==candidate.ap
            and check['guest']['sha256']==d['guest']['sha256'] and guest['schema']==candidate.guest_schema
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
    candidate=candidate_for(image)
    require(image==expected_image(root,candidate), 'unqualified ten-minute image')
    assets=authenticated_json(root/candidate.directory/'delivery/artifacts.json',candidate.index)
    init=root/candidate.directory/'candidate/init/result.json'
    require(assets['init/result.json']['path']==str(init), 'ten-minute init manifest path differs')
    original=authenticated_json(init,assets['init/result.json']['sha256'])
    return m2.runtime_binding(image,original,artifact_bytes=artifact_bytes)


def validate(root, task):
    require(root==profile.ROOT, 'different ten-minute target root')
    require(task['N']['ap']['sha256']==AP_SHA,'consumed ten-minute candidate')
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
    if operation['N']['ap']['sha256']==FIRST.ap:
        from mainline.s22plus_wifi_ten_minute_h0 import collector
        from s22plus_mainline_ufs_access_v1 import bytes_for
        require(pin(op.parent/'closed.json')['sha256']==PREDECESSOR,'unknown historical Wi-Fi closure')
        # rederive_return authenticated this frame and all preceding exchanges with the V1 key.
        frame=bytes_for(Adapter(root,op).folder(profile.SELECTION),'lw-final',collector.FINAL+32)
        fields=struct.unpack_from('<22I',frame,40)
        require(fields[1:]==(3,1,0,0,0,0,0,0,0,65535,0,0,0,0,0,0,0,0,0,0,0)
                and measured['max_temperature_mc']==39000 and measured['status']=='THERMAL'
                and measured['verdict']=='NO_PROOF' and measured['events']==[]
                and measured['slots']==[] and measured['authenticated']==[],
                'different pre-station thermal stop')
        return 'expected-negative'
    if measured['verdict']=='PASS_INSTALLED_WIFI_TEN_MINUTES':
        return 'proved'
    require(measured['verdict']=='NO_PROOF' and measured['cleanup'] and
            measured['status'] in ('THERMAL','SENSOR','SSH','TIMING','STATION'), 'unresolved ten-minute result')
    return 'expected-negative'


def exact_arrival_span(image):
    # The original A path must survive loss of the N file after its durable intent.
    candidate=candidate_for(image)
    require(image.get('schema')==profile.LONG_SCHEMA and image.get('profile')==profile.PROFILE and
            image['ap']['sha256']==candidate.ap and len(candidate.ap)==64 and
            image['qualification']['sha256']==candidate.descriptor, 'wrong extended arrival owner')
    return 930_000_000_000


def require_return_reserve(image,grant,now):
    # Original A transport (240s), Android ready wait (180s), seven fixed health reads (260s).
    require(now+exact_arrival_span(image)+680_000_000_000<=grant['deadline_ns'],
            'insufficient original-A transfer and health reservation')
