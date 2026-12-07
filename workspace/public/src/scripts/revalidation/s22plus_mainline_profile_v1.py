"""Mainline RAM-only artifact admission, independent of vendor native profiles."""
from pathlib import Path
import hashlib
import json
import re
import sys

from s22plus_native_records_v3 import pin,publish,read,require,verify
import s22plus_boot_only_f1_transport as transport
import s22plus_boot_verify as boot

ROOT=Path(__file__).resolve().parents[5]
sys.path.insert(0,str(ROOT/'workspace/public/src'))
from mainline.s22plus_canary_h0 import verify as codec

PROFILE='mainline-ram-v1'
OPERATION='mainline-ram'
SELECTION='mainline-evidence'
POLICY='docs/operations/S22PLUS_MAINLINE_RAM_V1.md'
REVIEW='workspace/public/src/device-action/bindings/s22plus_mainline_ufs_link_bcm_alias_v1_review.json'
NAMESPACE='ml001'
VERSION='mainline-ram-1'
SECONDS=1800
OBSERVATION_NS=120_000_000_000
TASK_SCHEMA='s22plus-mainline-task-v1'
REVIEW_SCHEMA='s22plus-mainline-ram-review-v1'
REVIEW_SCOPE='MAINLINE_RAM_F1_CAPABILITY'
UDC_DECLARATION = 'workspace/public/src/device-action/bindings/s22plus_mainline_udc_observation_ml049.json'
UDC_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_udc_observation_v1_review.json'
UDC_KERNEL = 'bd698eb32680520050f6cb4e2ba72d70462acf7764d2489b39df929d308673d1'
UDC_TIMER_KERNEL = 'f64d35fb04eb3e3487058dc1c015b1beac881630c9da9ab4cd61c2b379c36bae'
UDC_TIMER_AP = 'edc7185ee3e908d8369644252fd06efcec551ed1625c5a44246736d9c12a467a'
UDC_TIMER_DECLARATION = 'workspace/public/src/device-action/bindings/s22plus_mainline_udc_observation_ml050.json'
UDC_TIMER_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_udc_timer_v1_review.json'


def timed_udc(image):
    # Used after N consumption as well. Exact immutable task metadata is
    # enough for selection; recovery never opens a candidate file or key.
    return (image.get('schema') == 's22plus-mainline-image-v1' and image.get('profile') == PROFILE and
            'udc_observation' in image and image.get('ap', {}).get('sha256') == UDC_TIMER_AP and
            image.get('runtime_sources', {}).get('kernel', {}).get('sha256') == UDC_TIMER_KERNEL)




def unchanged(receipt,maximum=128*1024*1024):
    from s22plus_native_task_v3 import unchanged as cached
    cached(receipt,maximum=maximum)
    return Path(receipt['path'])


SCM_POLICY = 'docs/operations/S22PLUS_MAINLINE_SCM_USB_V1.md'
SCM_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_scm_usb_v1_review.json'
SCM_SCOPE = 'S22PLUS_ONE_ATTENDED_SCM_USB_V1'
SCM_CUE_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_scm_ordinary_cue_v24_review.json'
SCM_CUE_SCOPE = 'S22PLUS_ONE_ATTENDED_SCM_USB_WITH_ORDINARY_CUE_V1'
SCM_CUE_ADOPTION = b'Ordinary cue status: **REVIEW_GATED_CAPABILITY**'
SCM_MODULE = 'workspace/public/src/scripts/revalidation/s22plus_mainline_scm_v1.py'
SCM_SCHEMA = 's22plus-mainline-scm-image-v1'
SCM_STATUS = 'AUTHENTICATED_SCM_USB_TRANSCRIPT'
SCM_WIRE_SCHEMA = 's22plus-fyg8-debian-scm-usb-v1'


def scm_board(image):
    return image.get('schema') == SCM_SCHEMA


MX_POLICY = 'docs/operations/S22PLUS_MAINLINE_MAX77705_USB_V1.md'
MX_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_max77705_usb_v22_review.json'
MX_SCOPE = 'S22PLUS_ONE_ATTENDED_MAX77705_USB_V1'
MX_MODULE = 'workspace/public/src/scripts/revalidation/s22plus_mainline_max77705_v1.py'
MX_SCHEMA = 's22plus-mainline-max77705-image-v1'
MX_STATUS = 'AUTHENTICATED_MAX77705_USB_TRANSCRIPT'
MX_WIRE_SCHEMA = 's22plus-fyg8-debian-max77705-usb-v1'


def max77705_board(image):
    return image.get('schema') == MX_SCHEMA


# Stage 2: the same observation plus one gated CONTROL1_W(COM_USB).
MXR_POLICY = 'docs/operations/S22PLUS_MAINLINE_MAX77705_ROUTE_V1.md'
MXR_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_max77705_route_v20_review.json'
MXR_SCOPE = 'S22PLUS_ONE_ATTENDED_MAX77705_ROUTE_V1'
MXR_MODULE = 'workspace/public/src/scripts/revalidation/s22plus_mainline_max77705_route_v1.py'
MXR_SCHEMA = 's22plus-mainline-max77705-route-image-v1'
MXR_STATUS = 'AUTHENTICATED_MAX77705_ROUTE_TRANSCRIPT'
MXR_WIRE_SCHEMA = 's22plus-fyg8-debian-max77705-route-v1'


def max77705_route_board(image):
    return image.get('schema') == MXR_SCHEMA


# Hands-off cycle unit: the same route observer with the ML050 timer child.
# No cue exists for it; return is the child's single 555 s Download attempt.
MXT_POLICY = 'docs/operations/S22PLUS_MAINLINE_MAX77705_ROUTE_TIMER_V1.md'
MXT_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_max77705_route_timer_v19_review.json'
MXT_SCOPE = 'S22PLUS_ONE_ATTENDED_NO_TOUCH_MAX77705_ROUTE_TIMER_V1'
MXT_MODULE = 'workspace/public/src/scripts/revalidation/s22plus_mainline_max77705_route_timer_v1.py'
MXT_SCHEMA = 's22plus-mainline-max77705-route-timer-image-v1'
MXT_STATUS = 'AUTHENTICATED_MAX77705_ROUTE_TIMER_TRANSCRIPT'
MXT_WIRE_SCHEMA = 's22plus-fyg8-debian-max77705-route-timer-v1'
# Guest composition the qualified board was built from: the reviewed closure
# pins these bytes and the binding module requires the qualification to match.
MXT_GUEST = tuple('workspace/public/src/mainline/' + path for path in (
    's22plus_canary_h0/max77705_route_timer_h0.py', 's22plus_canary_h0/max77705_route_h0.py',
    's22plus_canary_h0/max77705-usb-route.h', 's22plus_canary_h0/max77705_route_record.py',
    's22plus_canary_h0/init.c', 's22plus_canary_h0/protocol.h', 's22plus_canary_h0/download-return.h',
    's22plus_ufs_link_h0/recovery.h')) + ('workspace/public/src/native-init/s22plus_fyg8_max77705_result_parser.inc.c',)
MXT_COMPILE_FLAGS = ('-DCANARY_DEBIAN_RAM', '-DG0Q_AUTOMATIC_RECOVERY')


def max77705_route_timer_board(image):
    return image.get('schema') == MXT_SCHEMA


WIFI_SCHEMA = 's22plus-mainline-wifi-enumeration-image-v1'
WIFI_POLICY = 'docs/operations/S22PLUS_MAINLINE_WIFI_ENUMERATION_V1.md'
WIFI_MODULE = 'workspace/public/src/scripts/revalidation/s22plus_mainline_wifi_enum_v1.py'
WIFI_ACCESS = 'workspace/public/src/scripts/revalidation/s22plus_mainline_wifi_access_v1.py'
WIFI_PROXY = 'workspace/public/src/scripts/host_tools/s22plus_wifi_bound_socket_v1.py'
WIFI_REPORT = 'workspace/public/src/mainline/s22plus_wifi_h0/enumeration_report.py'
WIFI_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_wifi_enum_v2_review.json'
WIFI_ODIN = 'workspace/public/src/scripts/revalidation/s22plus_wifi_odin_preflight_v1.py'
WIFI_CANDIDATE_SOURCES = (WIFI_MODULE, WIFI_ACCESS, WIFI_PROXY, WIFI_REPORT, WIFI_ODIN)
WIFI_SCOPE = 'S22PLUS_ONE_ATTENDED_WIFI_ENUMERATION_V1'
WIFI_STATUS = 'VERIFIED_WIFI_ENUMERATION_REPORTS'


STATION_SCHEMA = 's22plus-mainline-wifi-station-image-v1'
STATION_POLICY = 'docs/operations/S22PLUS_MAINLINE_WIFI_STATION_V1.md'
STATION_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_wifi_station_v6_review.json'
STATION_SCOPE = 'S22PLUS_ATTENDED_WIFI_INTERNET_V1'
STATION_STATUS = 'VERIFIED_WIFI_STATION_REPORTS'
STATION_SOURCES = ('docs/operations/S22PLUS_MAINLINE_WIFI_INTERNET_V1.md',
                   'workspace/public/src/scripts/revalidation/s22plus_mainline_wifi_station_v1.py',
                   'workspace/public/src/mainline/s22plus_wifi_h0/station_report.py')


def station_board(image):
    return image.get('schema') == STATION_SCHEMA


def wifi_board(image):
    return image.get('schema') in (WIFI_SCHEMA, STATION_SCHEMA)


RO_PID1_SCHEMA = 's22plus-mainline-ro-pid1-image-v1'
RO_PID1_POLICY = 'docs/operations/S22PLUS_MAINLINE_RO_PID1_V1.md'
RO_PID1_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_ro_pid1_v1_review.json'
RO_PID1_SCOPE = 'S22PLUS_EXACT_READ_ONLY_INSTALLED_PID1_V1'


RO_PID1_OWNER = ROOT/'workspace/private/outputs/s22plus-ro-pid1-h0-20261202-1'
RO_PID1_PREDECESSOR = ROOT/'workspace/private/outputs/s22plus-root-paths-h0-20261202-2/task-1/closed.json'
RO_PID1_PREDECESSOR_SHA = 'd41dc8eb5ab3581f429fb7feea6b1f7a8f0df03cfd4b9a0f2c7787047ea201de'


NETWORK_TOPICS = ('installed-wifi', 'installed-lan-ssh')
BASE_V1_TOPIC = 'installed-base-v1'
BASE_V1_SCHEMA = 's22plus-mainline-installed-base-v1'
BASE_V1_POLICY = 'docs/operations/S22PLUS_MAINLINE_BASE_V1.md'
BASE_V1_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_base_v1_review.json'
SMP_TOPIC = 'kernel-smp-v1'
SMP_SCHEMA = 's22plus-mainline-kernel-smp-v1'
SMP_POLICY = 'docs/operations/S22PLUS_MAINLINE_SMP_V1.md'
SMP_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_smp_v2_review.json'
M2_TOPIC = 'installed-service-reconnect-v1'
M2_SCHEMA = 's22plus-mainline-installed-service-reconnect-v1'
M2_POLICY = 'docs/operations/S22PLUS_MAINLINE_SERVICE_RECONNECT_V1.md'
M2_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_m2_pretransfer_v1_review.json'
M3_TOPIC = 'installed-short-load-v1'
M3_SCHEMA = 's22plus-mainline-installed-short-load-v1'
M3_POLICY = 'docs/operations/S22PLUS_MAINLINE_M3_SHORT_BASELINE_V1.md'
M3_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_m3_short_v1_review.json'
LONG_TOPIC = 'installed-wifi-ten-minute-v1'
LONG_SCHEMA = 's22plus-mainline-installed-wifi-ten-minute-v1'
LONG_POLICY = 'docs/operations/S22PLUS_MAINLINE_TEN_MINUTE_WIFI_V1.md'
LONG_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_wifi_ten_minute_return_v1_review.json'
GOAL_TOPICS = ('installed-pid1', *NETWORK_TOPICS, BASE_V1_TOPIC, SMP_TOPIC, M2_TOPIC, M3_TOPIC, LONG_TOPIC)


def integrated_network(image):
    return image.get('schema') == 's22plus-mainline-installed-network-v1'


def base_v1(image):
    return image.get('schema') == BASE_V1_SCHEMA


def smp_v1(image):
    return image.get('schema') == SMP_SCHEMA


def m2_v1(image):
    return image.get('schema') == M2_SCHEMA


def m3_v1(image):
    return image.get('schema') == M3_SCHEMA


def wifi_ten(image):
    return image.get('schema') == LONG_SCHEMA


def service_exchange(image):
    return m2_v1(image) or m3_v1(image) or wifi_ten(image)


def smp_witness(image):
    return smp_v1(image) or service_exchange(image)


def base1_exchange(image):
    """Base v1 and its SMP successor share the installed-root/SSH/final-gate exchange."""
    return base_v1(image) or smp_v1(image)


def goal_topic(image):
    if integrated_network(image):
        return 'installed-wifi'
    if base_v1(image):
        return BASE_V1_TOPIC
    if wifi_ten(image):
        return LONG_TOPIC
    if m3_v1(image):
        return M3_TOPIC
    if m2_v1(image):
        return M2_TOPIC
    if smp_v1(image):
        return SMP_TOPIC
    for topic in GOAL_TOPICS:
        if topic not in (BASE_V1_TOPIC, SMP_TOPIC, M2_TOPIC, M3_TOPIC, LONG_TOPIC) and image.get('schema') == f's22plus-mainline-goal-{topic}-v1':
            return topic
    return None


def goal_review(topic):
    if topic not in GOAL_TOPICS:
        raise ValueError('unknown mainline goal topic')
    if topic == BASE_V1_TOPIC:
        return BASE_V1_REVIEW
    if topic == LONG_TOPIC:
        return LONG_REVIEW
    if topic == M3_TOPIC:
        return M3_REVIEW
    if topic == M2_TOPIC:
        return M2_REVIEW
    if topic == SMP_TOPIC:
        return SMP_REVIEW
    if topic in NETWORK_TOPICS:
        return 'workspace/public/src/device-action/bindings/s22plus_mainline_installed_network_v1_review.json'
    revision = 2 if topic == 'installed-pid1' else 1
    name = topic.replace('-', '_')
    return f'workspace/public/src/device-action/bindings/s22plus_mainline_goal_{name}_v{revision}_review.json'


def installed_pid1(image):
    return goal_topic(image) == 'installed-pid1'


def pid1_exchange(image):
    return ro_pid1(image) or installed_pid1(image) or integrated_network(image) or base1_exchange(image) or service_exchange(image)


def ro_pid1(image):
    return image.get('schema') == RO_PID1_SCHEMA


def backup_image(image):
    return image.get('schema') in ('s22plus-mainline-mountless-backup-image-v1','s22plus-mainline-file-backup-image-v1')


def lan_service_image(image):
    from s22plus_mainline_m4_v1 import HTTP_RELEASES, LAN_RELEASES
    return any(image.get('schema') == version.schema for version in (*LAN_RELEASES, *HTTP_RELEASES))


def watchdog_image(image):
    from s22plus_mainline_m4_v1 import WATCHDOG_RELEASES
    return any(image.get('schema') == version.schema for version in WATCHDOG_RELEASES)


def m4_image(image):
    return (image.get('schema') in ('s22plus-mainline-m4-service-file-image-v1', 's22plus-mainline-m4-cold-readback-image-v1')
            or lan_service_image(image) or watchdog_image(image))


def timed_return(image):
    """Boards whose only normal return is the armed child's Download attempt."""
    return m4_image(image) or backup_image(image) or timed_udc(image) or max77705_route_timer_board(image) or wifi_board(image)


def ordinary_cue(adapter, request):
    """Only a task bound to its board's dedicated reviewed cue scope can issue cues.

    SCM has a no-cue and a cue scope; the MAX77705 observations need the
    replug (Stage 2 as its fallback), so they exist only with their cue scopes."""
    image = request['N']
    if 'udc_observation' in image or image.get('ufs_link'):
        return False
    if scm_board(image):
        review = SCM_CUE_REVIEW
    elif max77705_board(image):
        review = MX_REVIEW
    elif max77705_route_board(image):
        review = MXR_REVIEW
    else:
        return False
    return adapter.configuration(request)['review']['path'] == str(adapter.root / review)


def observation_wire(manifest):
    if manifest.get('debian_ram', {}).get('schema') == SCM_WIRE_SCHEMA:
        from s22plus_mainline_scm_v1 import wire
        return wire(manifest)
    if manifest.get('debian_ram', {}).get('schema') == MX_WIRE_SCHEMA:
        from s22plus_mainline_max77705_v1 import wire as mx_wire
        return mx_wire(manifest)
    if manifest.get('debian_ram', {}).get('schema') == MXR_WIRE_SCHEMA:
        from s22plus_mainline_max77705_route_v1 import wire as mxr_wire
        return mxr_wire(manifest)
    if manifest.get('debian_ram', {}).get('schema') == MXT_WIRE_SCHEMA:
        from s22plus_mainline_max77705_route_timer_v1 import wire as mxt_wire
        return mxt_wire(manifest)
    return codec


def image_binding(image,*,artifact_bytes=False):
    if m4_image(image):
        from s22plus_mainline_m4_v1 import binding
        return binding(ROOT, image, artifact_bytes=artifact_bytes)
    if backup_image(image):
        from s22plus_mainline_backup_v1 import binding
        return binding(ROOT, image, artifact_bytes=artifact_bytes)
    topic=goal_topic(image)
    if topic is not None:
        try:
            # Admission is decided by the goal's enrolled ADAPTERS. Binding also
            # serves a completed predecessor's rederivation from sealed captures.
            from s22plus_mainline_goal_v1 import decoder
            return decoder(topic).bind_image(image,artifact_bytes=artifact_bytes)
        except (ImportError, SyntaxError) as error:
            raise ValueError("installed-root topic validator unavailable") from error
    if ro_pid1(image):
        try:
            from s22plus_mainline_ro_pid1_v1 import binding
        except (ImportError, SyntaxError) as error:
            raise ValueError('installed PID1 candidate validator unavailable') from error
        return binding(image,artifact_bytes=artifact_bytes)
    if wifi_board(image):
        from s22plus_mainline_wifi_enum_v1 import image_binding as wifi_binding
        return wifi_binding(image, artifact_bytes=artifact_bytes)
    if scm_board(image):
        from s22plus_mainline_scm_v1 import image_binding as bind_scm
        return bind_scm(image, artifact_bytes=artifact_bytes)
    if max77705_board(image):
        from s22plus_mainline_max77705_v1 import image_binding as bind_max77705
        return bind_max77705(image, artifact_bytes=artifact_bytes)
    if max77705_route_board(image):
        from s22plus_mainline_max77705_route_v1 import image_binding as bind_route
        return bind_route(image, artifact_bytes=artifact_bytes)
    if max77705_route_timer_board(image):
        from s22plus_mainline_max77705_route_timer_v1 import image_binding as bind_route_timer
        return bind_route_timer(image, artifact_bytes=artifact_bytes)
    if 'ufs_link' in image:
        try:
            from s22plus_mainline_ufs_image_v1 import binding
            return binding(image, artifact_bytes=artifact_bytes)
        except (ImportError,SyntaxError) as error:
            raise ValueError('reviewed ML030 candidate validator is unavailable') from error
    keys={'schema','profile','namespace','version','run_id_hex','ap','member','key','qualification','runtime_sources'}
    if 'udc_observation' in image:keys.add('udc_observation')
    if 'retained_marker' in image:keys.add('retained_marker')
    if 'entry_park' in image:keys.add('entry_park')
    if 'debian_ram' in image:keys.add('debian_ram')
    if 'download_return' in image:keys.add('download_return')
    require(set(image)==keys and image['schema']=='s22plus-mainline-image-v1' and image['profile']==PROFILE and
            image['namespace']==NAMESPACE and image['version']==VERSION and
            re.fullmatch('[0-9a-f]{32}',image['run_id_hex']),'mainline image shape differs')
    qualified=read(unchanged(image['qualification']))
    require(set(qualified)=={'schema','status','image','package','loader','init_manifest','entry_review',
                            'loader_tests','entry_tests','device_actions'} and
            qualified['schema']=='s22plus-mainline-qualification-v1' and
            qualified['status']=='PASS_H0_MAINLINE_CANDIDATE' and qualified['device_actions']==0 and
            qualified['image']=={k:v for k,v in image.items() if k!='qualification'},'mainline qualification differs')
    package=read(unchanged(qualified['package']));loader=read(unchanged(qualified['loader']))
    manifest=read(unchanged(qualified['init_manifest']));review=read(unchanged(qualified['entry_review']))
    timer = timed_udc(image)
    require(manifest.get('udc_timer_return', False) is timer,
            'timed return outside the exact UDC image')
    require(('debian_ram' in image)==('debian_ram' in manifest) and
            not ('debian_ram' in image and 'entry_park' in image), 'Debian RAM mode admission differs')
    require(('download_return' in image)==codec.has_download(manifest),'Download mode admission differs')
    require(package['status']=='H0_BOOT_V4_PACKAGED_NOT_DEVICE_ADMITTED' and package['activation'] is False and
            package['device_actions']==0 and package['loader_sha256']==loader['loader']['sha256'] and
            package['copies'][0]['ap']==image['ap'] and
            package['copies'][0]['boot']['sha256']==package['copies'][1]['boot']['sha256'] and
            package['copies'][0]['ap']['sha256']==package['copies'][1]['ap']['sha256'], 'mainline package join differs')
    require(loader['status']=='H0_LOADER_BUILT_RUNTIME_PLACEMENT_GUARDED' and loader['device_actions']==0 and
            loader['physical_entry']=='NOT_ADMITTED_H0_ONLY' and
            loader['initramfs_manifest']==qualified['init_manifest']['path'], 'mainline loader join differs')
    require(manifest['vm'] is False and manifest['status']=='H0_INITRAMFS_BUILT_NOT_DEVICE_AUTHORITY' and
            re.fullmatch('[0-9a-f]{64}',manifest['candidate_id']) and
            image['run_id_hex']==manifest['candidate_id'][:32] and manifest['port']==47649 and
            image['key']['path']==manifest['key_path'] and image['key']['size']==32, 'physical canary identity differs')
    key=unchanged(image['key'],32).read_bytes()
    identity=hashlib.sha256(json.dumps({'inputs':manifest['inputs'],'vm':False,
        'key_commitment':hashlib.sha256(key).hexdigest()},sort_keys=True,separators=(',',':')).encode()).hexdigest()
    require(identity==manifest['candidate_id'],'key does not join the embedded canary identity')
    for record,status,field in [(qualified['loader_tests'],'PASS_H0_ACTUAL_ARM64_LOADER','qualification_sha256'),
                                (qualified['entry_tests'],'PASS_H0_QEMU_ACTUAL_EXCEPTION_LEVELS','entry_vm_sha256')]:
        value=read(unchanged(record))
        require(value['status']==status and value['loader_sha256']==loader['loader']['sha256'] and
                package[field]==record['sha256'] and value['device_actions']==0,'mainline actual-blob tests differ')
    require(review['status']=='PASS_H0_SOURCE_BOUND_LOADER_ENTRY_AND_BOOT_PACKAGE' and not review['findings'],
            'loader/package independent review absent')
    reviewed={r['path']:r for r in review['artifact_and_raw_evidence_pins']}
    for receipt in (qualified['loader'],qualified['package'],qualified['init_manifest'],qualified['loader_tests'],qualified['entry_tests']):
        key=str(Path(receipt['path']).relative_to(ROOT))
        require(key in reviewed and all(reviewed[key][k]==receipt[k] for k in ('size','sha256')),
                'candidate evidence was not covered by retained entry review')
    require(('retained_marker' in image)==('retained_marker' in loader)==('retained_marker' in loader['kernel']),
            'instrumented loader lacks its marker admission')
    require(('udc_observation' in image) == (loader['kernel']['sha256'] in (UDC_KERNEL, UDC_TIMER_KERNEL)),
            'late UDC measurement declaration differs from kernel')
    if 'udc_observation' in image:
        require((loader['kernel']['sha256'] == UDC_TIMER_KERNEL) == timer,
                'UDC timer runtime or exact AP differs')
        declaration = read(ROOT / (UDC_TIMER_DECLARATION if timer else UDC_DECLARATION))
        measured = read(unchanged(image['udc_observation']))
        require(set(image) == {'schema','profile','namespace','version','run_id_hex','ap','member','key',
                               'qualification','runtime_sources','debian_ram','udc_observation'} and
                declaration == dict(schema='s22plus-mainline-udc-observation-exact-v1',
                                    observation_sha256=image['udc_observation']['sha256'],
                                    kernel_sha256=loader['kernel']['sha256'], ap_sha256=image['ap']['sha256']) and
                measured['ap'] == image['ap'] and measured['kernel'] == image['runtime_sources']['kernel'] and
                measured['debian'] == image['debian_ram'] and
                reviewed.get(str(Path(image['udc_observation']['path']).relative_to(ROOT)), {}).get('sha256')
                == image['udc_observation']['sha256'], 'exact ML049 observation qualification differs')
    if 'retained_marker' in image:
        marked=marker_binding(image,manifest,loader)
        receipts=[image['retained_marker'],marked['config'],marked['tests'],marked['entry_vm']]
        if 'hook_tests' in marked:receipts.append(marked['hook_tests'])
        for receipt in receipts:
            path=str(Path(receipt['path']).relative_to(ROOT))
            require(path in reviewed and all(reviewed[path][k]==receipt[k] for k in ('size','sha256')),
                    'retained marker evidence lacks exact independent coverage')
    entry_park_presence(image,loader)
    if 'entry_park' in image:
        park=entry_park_binding(image,loader)
        for receipt in (image['entry_park'],park['linked']['source'],park['linked']['elf'],park['checker']):
            path=str(Path(receipt['path']).relative_to(ROOT))
            require(path in reviewed and all(reviewed[path][k]==receipt[k] for k in ('size','sha256')),
                    'entry-park evidence lacks exact independent coverage')
    for receipt in image['runtime_sources'].values():unchanged(receipt)
    runtime_sources={
        'loader':dict(path=loader['loader']['path'],size=loader['loader']['size'],sha256=loader['loader']['sha256']),
        'kernel':dict(path=loader['kernel']['image'],size=loader['kernel']['file_size'],sha256=loader['kernel']['sha256']),
        'init':pin(Path(manifest['init']['path']),maximum=4*1024*1024),
        'initramfs':manifest['initramfs'],'dtb':pin(Path(manifest['dtb']['path']))}
    if 'debian_ram' in image:
        runtime_sources['observer']=manifest['debian_ram']['observer']
        debian=debian_ram_binding(image,manifest,qualified['init_manifest'],runtime_sources['kernel'])
        for receipt in (image['debian_ram'],debian['vm_manifest'],debian['positive_capture'],
                        debian['negative_capture'],debian['positive_result'],debian['negative_result']):
            path=str(Path(receipt['path']).relative_to(ROOT))
            require(path in reviewed and all(reviewed[path][k]==receipt[k] for k in ('size','sha256')),
                    'Debian RAM evidence lacks exact independent coverage')
        if 'ssh' in debian:
            for case in debian['ssh']['cases'].values():
                for receipt in (case['capture'],case['result'],case['ssh_capture']):
                    path=str(Path(receipt['path']).relative_to(ROOT))
                    require(path in reviewed and all(reviewed[path][k]==receipt[k] for k in ('size','sha256')),
                            'SSH failure evidence lacks exact independent coverage')
        if 'download_return' in image:
            download=download_return_binding(image,manifest,qualified['init_manifest'],debian,runtime_sources['kernel'])
            receipts=[image['download_return'],download['source_audit'],download['fixtures']]
            for case in download['cases'].values():receipts.extend((case['capture'],case['result']))
            for receipt in receipts:
                path=str(Path(receipt['path']).relative_to(ROOT))
                require(path in reviewed and all(reviewed[path][k]==receipt[k] for k in ('size','sha256')),
                        'Download evidence lacks exact independent coverage')
    require(image['runtime_sources']==runtime_sources,'mainline runtime identity differs')
    require(image['runtime_sources']['init']['sha256']==manifest['init']['sha256'] and
            image['runtime_sources']['dtb']['sha256']==manifest['dtb']['sha256'],'canary measurements differ')
    if artifact_bytes:
        with transport.pin_boot_only_ap(Path(image['ap']['path']),label='mainline RAM candidate',
                expected_size=image['ap']['size'],expected_sha256=image['ap']['sha256']) as ap:
            require(transport.boot_only_member_receipt(ap,label='mainline RAM candidate')==image['member'],
                    'mainline AP member differs')
    return manifest


def debian_ram_binding(image,manifest,manifest_pin,kernel):
    from s22plus_mainline_task_v1 import capability
    capability(ROOT,image=image)
    try:
        from mainline.s22plus_canary_h0 import debian_ram
        runtime=debian_ram.validate(manifest)
    except (ImportError,SyntaxError) as error:
        raise ValueError('reviewed Debian RAM validator is unavailable') from error
    value=read(unchanged(image['debian_ram']))
    ssh=codec.has_ssh(manifest)
    require(set(value)=={'schema','status','physical_manifest','kernel','vm_manifest','positive_capture',
                         'negative_capture','positive_result','negative_result','physical_pid1_proved','device_actions'}|({'ssh'} if ssh else set()) and
            value['schema']=='s22plus-mainline-debian-ram-qualification-v1' and
            value['status']=='PASS_H0_DEBIAN_SYSVINIT_RAM' and value['physical_pid1_proved'] is False and
            value['device_actions']==0 and value['physical_manifest']==manifest_pin and value['kernel']==kernel,
            'Debian RAM qualification differs')
    vm=read(unchanged(value['vm_manifest']));debian_ram.validate(vm)
    require(vm['vm'] is True and vm['debian_ram']['schema']==runtime['schema'] and vm['debian_ram']['members']==runtime['members'] and
            vm['debian_ram']['inittab_sha256']==runtime['inittab_sha256'] and
            vm['kernel_release']==manifest['kernel_release'] and vm['inputs']==manifest['inputs'],
            'Debian VM and physical runtime sources differ')
    positive=read(unchanged(value['positive_result']));negative=read(unchanged(value['negative_result']))
    require(positive['status']=='PASS_H0_VM_DEBIAN_SYSVINIT_RAM' and
            positive['runtime_schema']==runtime['schema'] and positive['pid']==1 and
            positive['responder_pid']>1 and positive['responder_ppid']==1 and
            positive['actual_pid1_sha256']==manifest['init']['sha256'] and
            positive['actual_observer_sha256']==vm['debian_ram']['observer']['sha256'] and
            positive['inittab_sha256']==runtime['inittab_sha256'] and
            positive['pid_namespace_consistent'] is True and positive['runlevel']=='2' and
            positive['previous_runlevel']=='N' and
            negative['status']=='PASS_H0_VM_UNAUTHENTICATED_REQUEST_REJECTED' and
            positive['kernel_sha256']==negative['kernel_sha256']==kernel['sha256'] and
            positive['device_actions']==negative['device_actions']==0, 'Debian RAM VM proof differs')
    for name,bad_key in (('positive_capture',False),('negative_capture',True)):
        capture=read(unchanged(value[name]))
        require(capture['schema']=='g0q-h0-vm-capture-v1' and capture['bad_key'] is bad_key and
                capture['device_actions']==0 and
                capture['inputs']['manifest']=={k:value['vm_manifest'][k] for k in ('path','sha256')} and
                capture['inputs']['kernel']=={k:kernel[k] for k in ('path','sha256')},
                'Debian VM raw capture input differs')
        folder=Path(value[name]['path']).parent
        extra=set()
        if codec.has_download(manifest) and not bad_key:
            download_vm=download_checker()
            download_vm.check_case(folder,vm,value['vm_manifest'],kernel,'positive')
            extra=download_vm.EVIDENCE|{'prefix.raw'}
        if ssh and not bad_key:
            from mainline.s22plus_canary_h0 import ssh_ram
            ssh_ram.check_case(folder,vm,value['vm_manifest'],kernel,'positive')
            extra=set(capture['evidence'])-{'command.json','nonce.bin','request.raw','response.raw','serial.log','qemu.stderr'}
        require(set(capture['evidence'])=={'command.json','nonce.bin','request.raw','response.raw','serial.log','qemu.stderr'}|extra,
                'Debian VM capture evidence incomplete')
        for filename,expected in capture['evidence'].items():
            require(hashlib.sha256((folder/filename).read_bytes()).hexdigest()==expected, 'Debian VM raw evidence changed')
        require((folder/'response.raw').stat().st_size==0 if bad_key else
                capture['evidence']['response.raw']==positive['raw_sha256'], 'Debian VM raw result join differs')
    if ssh:
        from mainline.s22plus_canary_h0 import ssh_ram
        proof=value['ssh'];require(set(proof)=={'executable','positive','cases','physical_ssh_proved'} and
            proof['physical_ssh_proved'] is False and set(proof['cases'])==set(ssh_ram.VM_CASES)-{'positive'} and
            runtime['keys']==vm['debian_ram']['keys'], 'SSH qualification/key shape differs')
        positive_case=ssh_ram.check_case(Path(value['positive_capture']['path']).parent,vm,value['vm_manifest'],kernel,'positive')
        require(proof['positive']==positive_case and proof['executable']==positive_case['executable'],
                'SSH positive evidence differs')
        for case,record in proof['cases'].items():
            require(record==ssh_ram.check_case(Path(record['capture']['path']).parent,vm,value['vm_manifest'],kernel,case) and
                    record['executable']==proof['executable'], 'SSH rejection/forced-command evidence differs')
    return value


def download_checker():
    try:
        from mainline.s22plus_canary_h0 import download_vm
        return download_vm
    except (ImportError,SyntaxError) as error:
        raise ValueError('reviewed Download checker is unavailable') from error


def download_return_binding(image,manifest,manifest_pin,debian,kernel):
    download_vm=download_checker()
    cycle=codec.has_cycle(manifest)
    download_ram=download_vm.wire_for(manifest)
    from mainline.s22plus_canary_h0.prepare import nodes,config_values
    value=read(unchanged(image['download_return']))
    require(set(value)=={'schema','status','physical_manifest','vm_manifest','kernel','cases','source_audit','fixtures',
                         'physical_download_proved','device_actions'} and
            value['schema']==('s22plus-mainline-rc-ssh-qualification-v1' if cycle else 's22plus-mainline-download-qualification-v1') and
            value['status']==('PASS_H0_RC_SSH_CYCLE' if cycle else 'PASS_H0_DOWNLOAD_CONTROL') and
            value['physical_manifest']==manifest_pin and value['vm_manifest']==debian['vm_manifest'] and value['kernel']==kernel and
            value['physical_download_proved'] is False and value['device_actions']==0 and
            set(value['cases'])==set(download_vm.CASES) and
            (cycle or manifest['debian_ram']['download_return']==download_ram.declaration()), 'Download qualification differs')
    if cycle:
        require(json.dumps(manifest['debian_ram']['service_cycle'],sort_keys=True,allow_nan=False)==
                json.dumps(download_ram.scope(),sort_keys=True),'rc service declaration differs')
    vm=read(unchanged(value['vm_manifest']))
    for case,record in value['cases'].items():
        require(record==download_vm.check_case(Path(record['capture']['path']).parent,vm,value['vm_manifest'],kernel,case),
                'Download VM case changed')
    require(value['cases']['positive']['capture']==debian['positive_capture'] and
            value['cases']['positive']['result']==debian['positive_result'],'Download/base positive evidence differs')
    if cycle:
        positive=value['cases']['positive']
        require(positive['service_ack']['status']=='AUTHENTICATED_RC6_SSH_STOP' and
                debian['ssh']['positive']==dict(capture=positive['capture'],result=positive['result'],**positive['ssh']),
                'service stop and same-boot SSH lack a common capture')
    tree=nodes(manifest['dtb']['path']);mode=tree['/reboot-mode']
    require(mode['compatible']==b'nvmem-reboot-mode\0' and mode['nvmem-cell-names']==b'reboot-mode\0' and
            {k:v.hex() for k,v in mode.items() if k.startswith('mode-')}==
            {'mode-recovery':'00000001','mode-bootloader':'00000002','mode-download':'00000015'},'Download DT modes differ')
    cells=[(p,v) for p,v in tree.items() if v.get('phandle')==mode['nvmem-cells']]
    require(len(cells)==1 and cells[0][0]=='/soc@0/spmi@c400000/pmic@0/nvram@7100/reboot-reason@48' and
            cells[0][1]['reg'].hex()=='0000004800000001' and cells[0][1]['bits'].hex()=='0000000100000007',
            'Download SDAM cell differs')
    audit=read(unchanged(value['source_audit']))
    require(audit['status']=='PASS_H0_FIXED_DOWNLOAD_SOURCE_AND_CELL_JOIN' and audit['device_actions']==0 and
            audit['proposed_logical_magic']==21 and audit['physical_write_or_reset_proved'] is False,
            'Download source/cell audit absent')
    for receipt in [audit['source'],audit['stock_module'],audit['config'],*audit['dt_inputs'],
                    *audit['mainline_sources'],*audit['vendor_sources']]:unchanged(receipt)
    configs=[p for p in manifest['inputs'] if p['path'].endswith('/kernel-build/.config')]
    require(len(configs)==1 and configs[0]['sha256']==audit['config']['sha256'],'Download source audit kernel config differs')
    kernel_source=Path(configs[0]['path']).parent.parent/'kernel-source'
    for receipt in audit['mainline_sources']:
        relative=receipt['path'].split('/kernel-source/',1)[1]
        unchanged(dict(receipt,path=str(kernel_source/relative)))
    values=config_values(Path(configs[0]['path']).read_text())
    require(all(values[name]=='y' for name in audit['already_builtin']),'Download driver configuration differs')
    fixtures=read(unchanged(value['fixtures']))
    require(set(fixtures)=={'schema','status','sources','evidence','actual_arm64_code','device_actions','physical_download_proved'} and
            fixtures['schema']==('s22plus-mainline-rc-ssh-fixtures-v1' if cycle else 's22plus-mainline-download-fixtures-v1') and
            fixtures['status']==('PASS_H0_ACTUAL_RC_SSH_FAILURE_BOUNDARIES' if cycle else 'PASS_H0_ACTUAL_DOWNLOAD_C_AND_HOST_BOUNDARIES') and fixtures['device_actions']==0 and
            fixtures['physical_download_proved'] is False and fixtures['actual_arm64_code'] is True,
            'Download producer/failure fixtures absent')
    for receipt in fixtures['sources']:unchanged(receipt)
    source_by_path={r['path']:r['sha256'] for r in fixtures['sources']}
    required_sources={'init.c','protocol.h','download-return.h','s22plus_fyg8_max77705_result_parser.inc.c'}
    if cycle:required_sources|={'service-cycle.h','service_ram.py','ssh_ram.py'}
    require(required_sources<={Path(item['path']).name for item in manifest['inputs']},'Download runtime source closure incomplete')
    for item in manifest['inputs']:
        if Path(item['path']).name in required_sources:
            require(source_by_path.get(item['path'])==item['sha256'],'Download C fixtures used another runtime source')
    for receipt in fixtures['evidence']:unchanged(receipt)
    return value


def entry_park_presence(image,loader):
    source_park=('retained_marker' in loader and
                 'entry_park' in read(unchanged(loader['retained_marker']['kernel_source'])))
    require(('entry_park' in image)==('entry_park' in loader)==('entry_park' in loader['kernel'])==source_park,
            'entry-park candidate lacks diagnostic admission')


def entry_park_binding(image,loader):
    """Admit only the fixed diagnostic; its VM receipt never proves PID1."""
    require('retained_marker' in image and loader['entry_park']==loader['kernel']['entry_park']==
            loader['kernel']['retained_marker']==loader['retained_marker']['kernel_source'],
            'entry-park source join differs')
    source=read(unchanged(loader['entry_park']))
    require(set(source.get('entry_park',{}))=={'schema','stop','source'} and
            source['entry_park']['schema']=='s22plus-mainline-entry-park-source-v1' and
            source['entry_park'].get('stop')=='after-v1-before-record_mmu_state',
            'entry-park source is not the fixed V1 diagnostic')
    unchanged(source['entry_park']['source'])
    config=read(unchanged(source['config']))
    require(config['schema']=='s22plus-mainline-retained-marker-v1','entry park requires V1')
    value=read(unchanged(image['entry_park']))
    require(set(value)=={'schema','status','loader','linked','checker','qemu','gdb','cases',
                        'physical_entry_proved','physical_park_proved','pid1_proved','device_actions'} and
            value['schema']=='s22plus-mainline-entry-park-qualification-v1' and
            value['status']=='PASS_H0_ACTUAL_ENTRY_PARK' and value['device_actions']==0 and
            all(value[k] is False for k in ('physical_entry_proved','physical_park_proved','pid1_proved')) and
            value['loader']==loader['loader'] and value['linked']['source']==loader['entry_park'] and
            value['linked']['kernel']==dict(path=loader['kernel']['image'],size=loader['kernel']['file_size'],
                                          sha256=loader['kernel']['sha256']),
            'entry-park exact artifact qualification differs')
    linked=value['linked']
    require(set(linked)=={'kernel','elf','source','entry_pc','park_pc','park_end_pc','record_mmu_state_pc','loop_bytes'} and
            linked['park_pc']==linked['entry_pc']+4 and linked['park_end_pc']==linked['park_pc']+8 and
            linked['loop_bytes']=='5f2003d5ffffff17','entry-park linked layout differs')
    for receipt in (linked['elf'],value['checker']):unchanged(receipt)
    # Emulator/debugger identities describe the completed H0 producer. They
    # are not device-runtime inputs (the installed QEMU also has hardlinks).
    for name in ('qemu','gdb'):
        receipt=value[name]
        require(set(receipt)=={'path','size','sha256'} and type(receipt['path']) is str and
                type(receipt['size']) is int and receipt['size']>0 and
                re.fullmatch('[0-9a-f]{64}',receipt['sha256']), 'park tool provenance differs')
    expected=[(1,'valid'),(2,'valid'),(1,'bad-magic'),(1,'short-index')]
    require([(x['actual_entry_el'],x['case']) for x in value['cases']]==expected,
            'entry-park actual EL/skip cases differ')
    for case in value['cases']:
        require(set(case)=={'actual_entry_el','final_el','case','park_pc','record_mmu_state_reached',
                           'park_wait_observed','park_pc_trace','sctlr','expected_frames_present','header_and_outside_slots_preserved',
                           'whole_actual_image_copied','register_state_modified','raw'} and
                case['final_el']==case['actual_entry_el'] and case['park_pc']==linked['park_pc'] and
                type(case['sctlr']) is int and case['sctlr']&0x2001005==0 and
                case['record_mmu_state_reached'] is False and case['register_state_modified'] is False and
                case['expected_frames_present'] is (case['case']=='valid') and
                len(case['park_pc_trace'])==3 and case['park_pc_trace'][0]==linked['park_pc'] and
                all(pc in (linked['park_pc'],linked['park_pc']+4) for pc in case['park_pc_trace']) and
                all((a,b) in ((linked['park_pc'],linked['park_pc']),
                             (linked['park_pc'],linked['park_pc']+4),
                             (linked['park_pc']+4,linked['park_pc']))
                    for a,b in zip(case['park_pc_trace'],case['park_pc_trace'][1:])) and
                all(case[k] is True for k in ('park_wait_observed','header_and_outside_slots_preserved',
                                              'whole_actual_image_copied')) and len(case['raw'])==8,
                'entry-park actual execution evidence differs')
        for receipt in case['raw']:unchanged(receipt)
        require(read(unchanged(case['raw'][0]))=={k:v for k,v in case.items() if k!='raw'},
                'entry-park summary differs from its raw producer result')
    return value


def marker_codec():
    # A stopped owner may probe historical USB evidence before selecting A.
    # Candidate-only code must be reviewed before import, and an unavailable
    # decoder is an ordinary failed candidate validation, never a new recovery
    # prerequisite or an uncaught import failure.
    from s22plus_mainline_task_v1 import capability
    capability(ROOT)
    try:
        from mainline.s22plus_canary_h0 import retained_marker
    except (ImportError,SyntaxError) as error:
        raise ValueError('reviewed marker codec is unavailable') from error
    return retained_marker


def marker_binding(image,manifest,loader):
    marker=marker_codec()
    value=read(unchanged(image['retained_marker']))
    fields={'schema','status','config','tests','entry_vm','device_actions'}
    require(set(value) in (fields,fields|{'hook_tests'}),'marker qualification fields differ')
    config=read(unchanged(value['config']))
    if marker.version(config) in (9,10):fields.add('hook_tests')
    require(set(value)==fields and
            value['schema']=='s22plus-mainline-marker-qualification-v1' and
            value['status']=='PASS_H0_MAINLINE_RETAINED_MARKER' and value['device_actions']==0,
            'marker qualification shape differs')
    require(value['config']==loader['retained_marker']['config'],'loader marker config differs')
    key=unchanged(image['key'],32).read_bytes()
    marker.validate(config,manifest['candidate_id'],key)
    tests=read(unchanged(value['tests']));vm=read(unchanged(value['entry_vm']))
    for result,status in ((tests,'PASS_H0_ACTUAL_RETAINED_MARKERS'),(vm,'PASS_H0_ACTUAL_EL_RETAINED_MARKERS')):
        require(result['status']==status and result['config']==value['config'] and
                result['loader_sha256']==image['runtime_sources']['loader']['sha256'] and
                result['kernel_sha256']==image['runtime_sources']['kernel']['sha256'] and
                result['device_actions']==0 and result['physical_retention_proved'] is False,
                'actual marker artifact tests differ')
    require(vm['qualification_sha256']==value['tests']['sha256'],'marker actual EL test input differs')
    if marker.version(config) in (9,10):
        probe_binding(config,tests,vm,image,value['hook_tests'])
    elif marker.version(config)==8:
        trace_binding(config,tests,vm,image)
    elif marker.c_stages(config):
        require(tests.get('mmu_on',{}).get('status')=='PASS_H0_ACTUAL_EARLY_C' and
                vm.get('mmu_on',{}).get('status')=='PASS_H0_ACTUAL_KERNEL_MMU_MARKERS' and
                tests['mmu_on']['kernel_sha256']==vm['mmu_on']['kernel_sha256']==
                    image['runtime_sources']['kernel']['sha256'],
                'C marker lacks actual C and MMU-on kernel qualification')
    if marker.version(config) in (3,4,5,6,7):
        require(vm['mmu_on'].get('post_paging_no_linear_alias_proved') is True and
                vm['mmu_on'].get('qualified_c_stages')==tests['mmu_on'].get('qualified_c_stages')==list(marker.c_stages(config)),
                'later C marker lacks post-paging no-map and two-site qualification')
    if marker.version(config) in (4,5,6,7):
        stages=list(marker.c_stages(config))
        cases=vm['mmu_on'].get('cases',[])
        require(vm['mmu_on'].get('late_fixmap_proved') is True and cases and
                all(r.get('late_context_stages')==r.get('no_linear_alias_stages')==stages and
                    r.get('late_fixmap_proved') is True and r.get('first_c_returned') is True and
                    r.get('mapping_slots_restored') is True for r in cases),
                'late marker lacks both contexts, aliases or cleanup')
        normal={r['case']:r for r in cases if r.get('case') in ('normal','normal-el1')}
        require(set(normal)=={'normal','normal-el1'} and
                normal['normal'].get('actual_c_el')==2 and normal['normal-el1'].get('actual_c_el')==1 and
                all(r.get('temporary_mapping_attribute_stages')==stages for r in normal.values()),
                'late marker lacks actual EL1/EL2 mapping attributes at both sites')
        if marker.version(config)==5:
            expected=[dict(stage=s,initial_task=True,boot_cpu=0,online_cpus=1,
                           preempt_count_low32=1,irq_masked=s==9) for s in stages]
            require(vm['mmu_on'].get('bootstrap_context_proved') is True and
                    all(r.get('bootstrap_contexts')==expected for r in cases),
                    'V5 marker lacks exact bootstrap task/CPU/preemption/IRQ context')
        if marker.version(config) in (6,7):
            layout=vm['mmu_on'].get('task_layout',{})
            compiler=tests['mmu_on'].get('layout_compiler',{})
            require(set(compiler)=={'path','sha256','version'} and
                    layout.get('status')=='PASS_H0_SAME_BUILD_TASK_LAYOUT' and
                    layout.get('config_sha256')==tests['mmu_on'].get('layout_config_sha256') and
                    re.fullmatch('[0-9a-f]{64}',str(layout.get('config_sha256'))) is not None and
                    layout.get('command',{}).get('compiler')=={k:compiler[k] for k in ('path','sha256')},
                    'init-thread marker lacks same-build layout toolchain/config binding')
            require(vm['mmu_on'].get('mapping_initramfs')==tests['mmu_on'].get('mapping_initramfs')==
                    image['runtime_sources'].get('initramfs') and image['runtime_sources'].get('initramfs') is not None,
                    'init-thread mapping fixture lacks the physical candidate initramfs')
            expected=[dict(stage=s,phase=phase,pid=1,initial_namespace_reaper=True,
                same_task_as_kernel_init_entry=True,init_task_pid=0,kthreadd_pid=2,boot_cpu=0,
                online_cpus=1,preempt_count_low32=0,irq_masked=False,system_state=1,late_selector=1)
                for s in stages for phase in ('entry','return')]
            require(vm['mmu_on'].get('init_thread_context_proved') is True and
                    all(r.get('init_thread_contexts')==expected for r in cases),
                    'init-thread marker lacks exact PID1 entry/return context and calibration')
    source=read(unchanged(loader['retained_marker']['kernel_source']))
    require(source['config']==value['config'] and source['init_manifest']['sha256']==
            pin(Path(loader['initramfs_manifest']))['sha256'],'kernel marker provenance differs')
    return value


def probe_binding(config,tests,vm,image,hook_ref):
    """Join the selected probe's catalog, contexts and persistent-gate proof."""
    from mainline.s22plus_canary_h0 import retained_probe_v10 as priority
    is_v10=config['schema']==priority.SCHEMA
    fixed=len(priority.FIXED) if is_v10 else 20
    sparse=priority.SPARSE_BASE if is_v10 else 20
    first=priority.FIXED.index('pre-basic-setup') if is_v10 else 0
    worker=priority.FIXED.index('phase-1-worker-enter') if is_v10 else 16
    last=priority.FIXED.index('post-async-sync') if is_v10 else 5
    actual=tests.get('mmu_on',{});mapped=vm.get('mmu_on',{})
    total=len(config['frames']);sparse_end=sparse+2*len(config['initcall_ordinals'])
    required=list(range(fixed))+list(range(sparse,sparse_end))
    require(actual.get('status')=='PASS_H0_ACTUAL_DEFERRED_PROBE_C' and
            mapped.get('status')=='PASS_H0_ACTUAL_KERNEL_MMU_DEFERRED_PROBE' and
            actual.get('kernel_sha256')==mapped.get('kernel_sha256')==image['runtime_sources']['kernel']['sha256'] and
            actual.get('declared_slots')==mapped.get('declared_slots')==total and
            actual.get('declared_span')==mapped.get('declared_span')==config['span'],
            'V9 lacks its actual writer and real worker MMU qualification')
    table=read(unchanged(actual['table']));entries=table.get('entries',[]);bounds=table.get('boundaries',[])
    require(table.get('status')=='PASS_H0_FINAL_PROBE_TABLE' and
            table.get('schema')=='s22plus-mainline-probe-table-v'+('10' if is_v10 else '9') and
            table.get('image')==image['runtime_sources']['kernel'] and
            table.get('dtb')==image['runtime_sources']['dtb'] and
            table.get('elf',{}).get('sha256')==actual.get('elf_sha256') and
            table.get('frame_array_matches') is True and
            table.get('regular_count')==len(entries)==config['initcall_count'] and
            table.get('selected_ordinals')==config['initcall_ordinals'] and
            table.get('node_paths')==config['node_paths'] and
            [r.get('ordinal') for r in entries]==list(range(len(entries))) and
            len(bounds)==9 and all(type(v) is int for v in bounds) and
            bounds[-1]-bounds[0]==4*len(entries) and
            table.get('counts_by_level')==[(b-a)//4 for a,b in zip(bounds,bounds[1:])],
            'V9 final table/catalog artifact identity differs')
    anchors=[r['ordinal'] for r in entries if 'boot_wait_for_devices' in r.get('functions',[])]
    require(len(anchors)==1 and anchors[0]+2<len(entries) and
            'sync_state_resume_initcall' in entries[anchors[0]+1]['functions'] and
            'deferred_probe_initcall' in entries[anchors[0]+2]['functions'] and
            config['initcall_ordinals']==sorted({(b-bounds[0])//4 for b in bounds[:-1]}|set(range(anchors[0],len(entries)))),
            'V9 sparse selection lacks its final-table anchor')
    layout=mapped.get('task_layout',{});compiler=actual.get('layout_compiler',{})
    require(set(compiler)=={'path','sha256','version'} and
            layout.get('status')=='PASS_H0_SAME_BUILD_TASK_LAYOUT' and
            layout.get('config_sha256')==actual.get('layout_config_sha256') and
            layout.get('command',{}).get('compiler')=={k:compiler[k] for k in ('path','sha256')} and
            mapped.get('mapping_initramfs')==actual.get('mapping_initramfs')==image['runtime_sources']['initramfs'] and
            mapped.get('post_paging_no_linear_alias_proved') is True and
            mapped.get('late_fixmap_proved') is True and mapped.get('pid1_and_worker_context_proved') is True,
            'V9 layout, physical initramfs or mapping context differs')
    cases=mapped.get('cases',[]);names={r.get('case') for r in cases}
    expected={'normal-el1','normal-el2','page-crossing','short-history','bad-header','header-map-full',
              'slot-map-full','drift-before','drift-commit','timing-el1','timing-el2'}
    if is_v10:expected|={'earliest-only-short-history','early-drift-before','early-drift-commit'}
    require(names==expected and len(cases)==len(expected),'probe real-MMU case set incomplete')
    samples=([0,1] if is_v10 else [])+[first,worker,last]
    attributes={'normal-el1':samples,'normal-el2':samples,'page-crossing':samples,
        'short-history':[0,1,first] if is_v10 else [0,5],
        'bad-header':[],'header-map-full':samples[1:],'slot-map-full':samples[1:],
        'drift-before':samples[:-2],'drift-commit':samples[:-1],'timing-el1':[],'timing-el2':[]}
    if is_v10:
        attributes.update({'earliest-only-short-history':[0],'early-drift-before':[0],
                           'early-drift-commit':[0,1]})
    for case in cases:
        timing=case['case'].startswith('timing-');early_drift=case['case'].startswith('early-drift-')
        drift=case['case'].startswith('drift-') or early_drift
        events=[0,1] if early_drift else samples[:-1] if drift else samples
        require(all(case.get(k) is True for k in ('real_mmu_boot','real_mapping_api','full_pre_free_init_traversal',
                'worker_dispatch_closed','catalog_refs_released','mapping_slots_restored',
                'header_and_outside_window_preserved','post_paging_no_linear_alias_proved',
                'incoming_fdt_captured_before_c_setup')) and case.get('physical_timing_proved') is False and
                case.get('counter_breakpoints_used') is (not timing) and
                case.get('actual_c_el')==(1 if case['case'] in ('normal-el1','timing-el1') else 2) and
                case.get('no_linear_alias_events')==([first,last] if timing else events) and
                case.get('temporary_mapping_attribute_events')==attributes[case['case']],
                'V9 context/lifetime, actual EL/mapping or timing claim differs')
        if timing:
            require(case.get('per_event_counts') is None and case.get('event_order') is None and
                    type(case.get('wall_seconds_between_boundaries')) in (int,float) and
                    case['wall_seconds_between_boundaries']>0,'V9 timing uses counters or lacks duration')
            continue
        counts=case.get('per_event_counts',[]);order=case.get('event_order',[])
        require(len(counts)==total and all(type(n) is int and n in (0,1) for n in counts) and
                len(order)==sum(counts) and len(set(order))==len(order) and
                set(order)=={i for i,n in enumerate(counts) if n}, 'V9 write cardinality differs')
        if not drift:
            require(all(counts[i]==1 for i in required) and
                    [e for e in order if sparse<=e<sparse_end]==list(range(sparse,sparse_end)),
                    'V9 body/worker/sparse traversal incomplete')
        else:
            require(counts[0]==counts[1 if early_drift else worker]==1 and
                    not any(counts[e] for e in (last-2,last-1,last)),
                    'V9 drift did not close subsequent writer calls')
            if early_drift:require(sum(counts)==2,'early drift did not stop later direct/worker recording')
        missing=case.get('fixture_catalog_unresolved',[])
        require(type(missing) is list and len(set(missing))==len(missing) and
                all(p in config['node_paths'] and p.startswith('/memory@') and p.count('/')==1 for p in missing) and
                case.get('fixture_catalog_resolved')==(None if early_drift else len(config['node_paths'])-len(missing)),
                'V9 fixture catalog lacks actual incoming-DTB lookup accounting')
        if is_v10:
            require(case.get('catalog_lookup_checked') is (not early_drift),
                    'V10 fixture overclaims an unchecked catalog')
            require(case.get('bootstrap_mark_returns')==[
                        dict(event=e,initial_task=True,preempt_count_low32=1,irq_masked=True) for e in (0,1)] and
                    len(case.get('early_no_alias_page_tables',[]))==1 and
                    all(type(r.get('walked_tables')) is int and 0<r['walked_tables']<4096 and
                        type(r.get('roots')) is list and len(r['roots'])==2 and
                        type(r.get('tcr')) is int and r['tcr']&63==r.get('lower_t0sz')==16 and
                        (r['tcr']>>14)&3==r.get('lower_tg0')==0
                        for r in case['early_no_alias_page_tables']),
                    'V10 bootstrap return or complete early-table alias proof missing')
        contexts=case.get('writer_contexts',[])
        require([(r.get('event'),r.get('phase')) for r in contexts]==[(e,p) for e in events for p in ('entry','return')] and
                all(r.get('boot_cpu')==0 and r.get('online_cpus')==1 and
                    (r.get('preempt_count_low32')==2 and r.get('irq_masked') is True and
                     r.get('system_state')==0 and r.get('late_selector')==r['event'] and
                     r.get('pid')==0 and r.get('initial_task') is True
                     if is_v10 and r['event'] in (0,1) else
                     r.get('preempt_count_low32')==1 and r.get('irq_masked') is False and
                     r.get('system_state')==1 and r.get('late_selector')==1 and
                     ((r.get('pid',0)>2 and r.get('initial_namespace_reaper') is False) if r['event']==worker else
                      (r.get('pid')==1 and r.get('initial_namespace_reaper') is True))) for r in contexts),
                'V9 lacks calibrated PID1/worker entry-return contexts')
    hooks=read(unchanged(hook_ref));hook_cases={r.get('name') for r in hooks.get('cases',[])}
    required_hooks={'preprepare-all-ops-inert','prepare-owned-once-and-held-refs',
        'context-hardirq-reject-before-dispatch','context-softirq-reject-before-dispatch',
        'context-nmi-reject-before-dispatch','context-multi-online-cpu-reject-before-dispatch',
        'context-wrong-cpu-reject-before-dispatch','first-entry-token-nested-retry-and-cross-phase-return',
        'null-missing-node-and-unknown-buckets','mapping-failure-consumes-entry-attempt',
        'disabled-recorder-owner-disarm-clears-gate','finish-balanced-references-after-disarm-outside-preempt',
        'postfree-real-init-range-unmapped-all-ops-noop','finish-without-arm-clears-prepared-gate',
        'normal-disarm-preserves-direct-pid1-later-milestones','setup-marker-once-no-token'}
    if is_v10:
        required_hooks|={'bootstrap-mark-restores-pre-scheduler-count',
            'early-late-marks-share-latch-and-priority-layout','early-header-drift-keeps-late-dispatch-closed',
            'tlmm-three-entry-observed-groups-and-first-owner','tlmm-exact-of-and-unresolved-catalog-rejection',
            'tlmm-first-entry-failed-map-is-consumed','tlmm-nested-entry-zero-token-no-donation',
            'tlmm-token-owner-and-encoding-rejection','tlmm-entry-phase-token-survives-phase-changes',
            'tlmm-classified-return-closes-group-no-future-marks','tlmm-inconsistent-global-phase-rejection',
            'tlmm-preprepare-postdisarm-postfree-inert','wrapper-return-class-and-ret-preservation',
            'wrapper-null-token-preserves-return-no-writes'}
        require(hooks.get('wrapper_inner_body_mocked_for_return_abi_cases') is True,
                'V10 wrapper mock boundary is not explicit')
    require(hooks.get('schema')=='s22plus-mainline-v'+('10' if is_v10 else '9')+'-independent-hook-instruction-review-v1' and
            hooks.get('status')=='PASS_H0_ACTUAL_LINKED_HOOK_LIFETIME_TOKENS' and
            hook_cases==required_hooks and len(hooks['cases'])==len(required_hooks) and
            all(hooks.get(k) is True for k in ('actual_kernel_instructions','preemption_count_restored_in_all_cases',
                                             'postfree_init_region_unmapped','cpu_state_mocked',
                                             'of_lookup_and_reference_apis_mocked','mapping_apis_mocked')) and
            hooks.get('real_mmu_translation_proved') is False and hooks.get('device_actions')==0,
            'V9 persistent hook/lifetime qualification incomplete')
    pins=hooks.get('input_pins',[])
    require(image['runtime_sources']['kernel'] in pins and table['elf'] in pins and
            any(p.get('sha256')==actual['layout_config_sha256'] and Path(p['path']).name=='.config' for p in pins),
            'V9 hook fixture used another kernel/layout')
    for receipt in pins:unchanged(receipt)
    for receipt in hooks['layout'].values():
        if type(receipt) is dict and set(receipt)=={'path','size','sha256'}:unchanged(receipt)


def trace_binding(config,tests,vm,image):
    """V8 has parameterized records and full traversal, not two-site evidence."""
    actual=tests.get('mmu_on',{});mapped=vm.get('mmu_on',{})
    count=config['initcall_count'];total=6+2*count
    require(actual.get('status')=='PASS_H0_ACTUAL_INITCALL_TRACE_C' and
            mapped.get('status')=='PASS_H0_ACTUAL_KERNEL_MMU_INITCALL_TRACE' and
            actual.get('kernel_sha256')==mapped.get('kernel_sha256')==image['runtime_sources']['kernel']['sha256'] and
            actual.get('declared_slots')==mapped.get('declared_slots')==total and
            actual.get('declared_span')==mapped.get('declared_span')==config['span'],
            'V8 trace lacks its actual parameterized writer and full-MMU qualification')
    table=read(unchanged(actual['table']))
    entries=table.get('entries',[]);bounds=table.get('boundaries',[])
    require(table.get('status')=='PASS_H0_FINAL_PREL32_TABLE' and
            table.get('regular_count')==len(entries)==count and
            table.get('image',{}).get('sha256')==actual['kernel_sha256'] and
            table.get('elf',{}).get('sha256')==actual.get('elf_sha256') and
            table.get('frame_array_matches') is True and
            [r.get('ordinal') for r in entries]==list(range(count)) and
            len(bounds)==9 and all(type(x) is int for x in bounds) and
            bounds[-1]-bounds[0]==4*count and
            table.get('counts_by_level')==[(b-a)//4 for a,b in zip(bounds,bounds[1:])] and
            all(r.get('entry_address')==bounds[0]+4*r['ordinal'] and
                type(r.get('level')) is int and 0<=r['level']<8 and
                bounds[r['level']]<=r['entry_address']<bounds[r['level']+1] and r.get('functions')
                for r in entries), 'V8 ordinal labels lack the actual final ELF table')
    layout=mapped.get('task_layout',{});compiler=actual.get('layout_compiler',{})
    require(set(compiler)=={'path','sha256','version'} and
            layout.get('status')=='PASS_H0_SAME_BUILD_TASK_LAYOUT' and
            layout.get('config_sha256')==actual.get('layout_config_sha256') and
            layout.get('command',{}).get('compiler')=={k:compiler[k] for k in ('path','sha256')} and
            mapped.get('mapping_initramfs')==actual.get('mapping_initramfs')==image['runtime_sources'].get('initramfs') and
            image['runtime_sources'].get('initramfs') is not None and
            mapped.get('init_thread_context_proved') is True and mapped.get('late_fixmap_proved') is True and
            mapped.get('post_paging_no_linear_alias_proved') is True,
            'V8 lacks current layout, physical initramfs, late mapping or no-alias proof')
    cases=mapped.get('cases',[])
    names={'normal-el1','normal-el2','page-crossing','short-history','bad-header','header-map-full',
           'slot-map-full','drift-before','drift-commit','timing-el1','timing-el2'}
    require(len(cases)==len(names) and {r.get('case') for r in cases}==names,
            'V8 full-loop normal/fault/timing fixture set differs')
    middle=6+2*(count//2);order=[0,1,2]+list(range(6,total))+[3,4,5]
    attrs={'normal-el1':[0,middle,5],'normal-el2':[0,middle,5],'page-crossing':[0,middle,5],
           'short-history':[0,5],'bad-header':[],'header-map-full':[middle,5],
           'slot-map-full':[middle,5],'drift-before':[0],'drift-commit':[0,middle]}
    for case in cases:
        label=case['case'];timing=label.startswith('timing-')
        samples=[(0,'entry'),(5,'return')] if timing else [(s,p) for s in (0,middle,5) for p in ('entry','return')]
        expected=[dict(event=s,phase=p,pid=1,initial_namespace_reaper=True,same_task_as_kernel_init_entry=True,
            init_task_pid=0,kthreadd_pid=2,boot_cpu=0,online_cpus=1,preempt_count_low32=0,
            irq_masked=False,system_state=1,late_selector=1) for s,p in samples]
        require(case.get('full_pre_free_init_traversal') is True and case.get('real_mmu_boot') is True and
                case.get('real_mapping_api') is True and case.get('mapping_slots_restored') is True and
                case.get('header_and_outside_window_preserved') is True and
                case.get('post_paging_no_linear_alias_proved') is True and
                case.get('no_linear_alias_events')==([0,5] if timing else [0,middle,5]) and
                case.get('temporary_mapping_attribute_events')==([] if timing else attrs[label]) and
                case.get('init_thread_contexts')==expected and
                case.get('actual_c_el')==(1 if label in ('normal-el1','timing-el1') else 2),
                'V8 actual context, alias, mapping attributes or cleanup differs')
        require(case.get('counter_breakpoints_used') is (not timing) and
                case.get('per_event_counts')==(None if timing else [1]*total) and
                case.get('event_order')==(None if timing else order) and
                case.get('physical_timing_proved') is False,
                'V8 traversal counts and timing claims are mixed')


def qualify(package_dir,loader_dir,output,*,loader_qualification,entry_vm,marker_qualification=None,
            entry_park_qualification=None,debian_ram_qualification=None,download_return_qualification=None,
            udc_observation=None):
    """Revalidate existing immutable artifacts, without building or contacting a device."""
    package_dir,loader_dir,output=[Path(p).resolve() for p in (package_dir,loader_dir,output)]
    require(output.is_relative_to(ROOT/'workspace/private') and not output.exists(),'fresh private qualification required')
    package=read(package_dir/'result.json');loader=read(loader_dir/'result.json')
    base=loader_dir.parent
    loader_tests=pin(Path(loader_qualification).resolve()/'result.json')
    entry_tests=pin(Path(entry_vm).resolve()/'result.json')
    require(package['qualification_sha256']==loader_tests['sha256'] and
            package['entry_vm_sha256']==entry_tests['sha256'],
            'explicit test receipts differ from the packaged qualification')
    manifest=read(Path(loader['initramfs_manifest']))
    ap=package['copies'][0]['ap']
    with transport.pin_boot_only_ap(Path(ap['path']),label='mainline H0 image',
            expected_size=ap['size'],expected_sha256=ap['sha256']) as bound:
        member=transport.boot_only_member_receipt(bound,label='mainline H0 image')
        compressed=transport.read_boot_only_member(bound,label='mainline H0 image')
    data=boot.decompress_lz4_stream_python(compressed,maximum=128*1024*1024)
    parsed=boot.parse_boot_v4(data)
    require(len(data)==96*1024*1024 and parsed.kernel==Path(loader['loader']['path']).read_bytes(),
            'actual AP does not contain qualified loader')
    runtime={'loader':pin(Path(loader['loader']['path']),maximum=128*1024*1024),
             'kernel':pin(Path(loader['kernel']['image']),maximum=128*1024*1024),
             'init':pin(Path(manifest['init']['path']),maximum=4*1024*1024),
             'initramfs':manifest['initramfs'],'dtb':pin(Path(manifest['dtb']['path']))}
    require(('debian_ram' in manifest)==(debian_ram_qualification is not None), 'Debian RAM qualification required')
    require(codec.has_download(manifest)==(download_return_qualification is not None),'Download qualification required')
    if 'debian_ram' in manifest:runtime['observer']=manifest['debian_ram']['observer']
    image=dict(schema='s22plus-mainline-image-v1',profile=PROFILE,namespace=NAMESPACE,version=VERSION,
        run_id_hex=manifest['candidate_id'][:32],ap=ap,member=member,key=pin(Path(manifest['key_path']),maximum=32),
        runtime_sources=runtime)
    if udc_observation is not None:image['udc_observation']=pin(Path(udc_observation).resolve())
    if marker_qualification is not None:image['retained_marker']=pin(Path(marker_qualification).resolve())
    if entry_park_qualification is not None:image['entry_park']=pin(Path(entry_park_qualification).resolve())
    if debian_ram_qualification is not None:image['debian_ram']=pin(Path(debian_ram_qualification).resolve())
    if download_return_qualification is not None:image['download_return']=pin(Path(download_return_qualification).resolve())
    record=dict(schema='s22plus-mainline-qualification-v1',status='PASS_H0_MAINLINE_CANDIDATE',image=image,
        package=pin(package_dir/'result.json'),loader=pin(loader_dir/'result.json'),
        init_manifest=pin(Path(loader['initramfs_manifest'])),
        entry_review=pin(base/'review/independent-loader-entry-package-review-1.json'),
        loader_tests=loader_tests,entry_tests=entry_tests,device_actions=0)
    output.mkdir(mode=0o700,parents=True)
    image=dict(image,qualification=publish(output/'qualification.json',record))
    image_binding(image,artifact_bytes=True)
    return publish(output/'image.json',image)
