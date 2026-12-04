"""Rev94 M2 corrected successor and the consumed first-trial evidence."""
from pathlib import Path
import ipaddress

import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_smp_v1 as smp
from s22plus_native_records_v3 import pin, private_path, read, require, verify

POLICY = 'docs/operations/S22PLUS_MAINLINE_SERVICE_RECONNECT_V1.md'
SCOPE = 'S22PLUS_MAINLINE_GOAL_INSTALLED_SERVICE_RECONNECT_V1'
DELIVERY = Path('workspace/private/outputs/s22plus-m2-corrected-20261204')
DELIVERY_SHA = '21ccfb8ea809136831e7a87f5de25fe3ca1c4448ab98f6b9487c5c2609805520'
AP_SHA = 'cc9d9fa5982fab284ddc35f188266c0c92a2fd9dbda6ca16b041bfb0b9b73e18'
FIRST_CLOSED = '7e7218edff23e90e68243dd2ec87e0b59fe37fcb663aaac28a64a12c66619a45'
PRETRANSFER_CLOSED = '1dcee1d4b6071c5e107a7bd130d1f88744e314eaaf67630952211617dee347b3'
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
    require(index['sha256']=='e889a40dfc00f929b60cc63ff10a5a1f72affdceedcd28b52586231c81ad809d',
            'different M2 artifact set')
    artifacts = read(verify(index))
    g = read(verify(d['guest']))
    static = read(verify(d['static']))
    require(d['ap']['sha256'] == AP_SHA and d['ap']['path'] == str(folder/'AP.tar.md5') and
            d['predecessor_closure_sha256'] == FIRST_CLOSED and g['vm'] is False and d['candidate_id'] == g['candidate_id'] and static['ap']['sha256'] == AP_SHA and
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
    return runtime_binding(image, read(root/DELIVERY/'candidate/init/result.json'), artifact_bytes=artifact_bytes)


def runtime_binding(image, original, *, artifact_bytes):
    d = read(verify(image['qualification']))
    guest = read(verify(d['guest']))
    for row in [*image['lan_files'].values(),image['key']]:
        verify(row, maximum=16<<20)
    if artifact_bytes:
        require(smp.member_receipt(image['ap']) == image['member'], 'different delivered M2 member')
        for row in image['runtime_sources'].values():
            verify(row,maximum=128<<20)
    rt = image['runtime_sources']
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


def check_first_recovery(root, op, operation, terminal, closed, rows):
    """Reopen only the first incident for a changed comparison of the same milestone."""
    import device_action_raw_capture_v1 as raw
    from s22plus_mainline_session_v1 import automatic_a
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_native_records_v3 import canonical, digest
    from s22plus_native_session_v3 import Step

    expected = root/'workspace/private/outputs/s22plus-m2-reconnect-h0-20261203-1/task-1'
    require(op == expected/'operation-0001' and pin(expected/'closed.json')['sha256'] == FIRST_CLOSED
            and operation['task'] == closed['task'] and closed['source_binding'] == read(verify(closed['task']))['review']
            and closed['scientific_status'] == 'NO_PROOF' and closed['recovered'] is terminal['recovered'] is True,
            'different recovered M2 trial')
    snapshot = read(verify(closed['source_snapshot']))
    for entry in snapshot['sources']:
        verify(entry['retained'])
        require(entry['original']['sha256'] == entry['retained']['sha256'], 'different historical execution source')
    # The bound source raised the ordering error in before_control, before sendall.
    # The false sent flag alone cannot distinguish a partial send.
    receipts = [pin(p) for p in sorted((op/'journal').glob('*.json'))]
    require(digest(canonical(receipts)) == '10ff71d4754769e0bc66e6651a20edfe11b7ce5842059b06a52ac114ef5b21f1'
            and len(rows) == len(receipts) and rows[9]['event'] == 'ml030-return-intent'
            and rows[10]['event'] == 'stopped' and rows[10]['data']['error_message'] == 'ML030 return intent ordering',
            'different M2 return or stop ordering')
    folder = op/'io-mainline-evidence'
    # All original protocol receipts, including the signed result, its sole finish,
    # the empty ACK and the three unopened slots. Routine USB censuses are separate.
    files = sorted(p for p in folder.glob('*.json') if not p.name.startswith('usb-') or
                   p.name == 'usb-before-control.capture.json')
    require(digest(canonical([pin(p) for p in files])) ==
            '93eab2c8f9882e85bac2d58b0ab00c94c020d3bc4ebf7e8e33edda6c78dd1ec6', 'different M2 protocol records')
    for path in files:
        if path.name.endswith('.capture.json'):
            handle = raw.load_handle(path)
            raw.read_stdout(handle, maximum=max(handle.stdout['size'], 1))
            raw.read_stderr(handle, maximum=max(handle.stderr['size'], 1))
    connection = read(folder/'connection.json')
    facts = terminal['mainline']
    proof = facts['ufs_evidence']['result']['m2']
    require(rows[9]['data']['intent'] == pin(folder/'control-intent.json')
            and read(folder/'control-intent.json')['link'] == facts['ufs_evidence']
            and connection['sent_complete_control'] is False and connection['eof'] is False
            and connection['descriptor_closed'] is True and read(folder/'ack.capture.json')['stdout']['size'] == 0
            and proof['write_free'] is True and proof['gate']['scsi_write_ok'] == 0
            and proof['terminal'] == 'WORKER_DIED' and proof['cleanup'] is False
            and proof['lifecycle']['decoded']['station'] == ['signaled', 6]
            and [slot['opened'] for slot in proof['slots']] == [False]*3
            and facts['automatic_download_return_proved'] is facts['automatic_recovery_trigger_proved'] is False
            and facts['automatic_recovery_proved'] is facts['replay_authorized'] is False,
            'different M2 scientific or control evidence')
    adapter = Adapter(root, op)
    for step,role in [('install-native-first','N'), ('recover-android','A')]:
        value = adapter.recover_transfer_result(Step(step,'transfer',role), operation)
        require(value == read(op/(step+'.json')), 'different M2 transfer evidence')
    observed = read(verify(facts['automatic_recovery_observation']))
    require(automatic_a(adapter, observed) and terminal['terminal_step'] == 'recovery-health'
            and terminal['terminal_result'] == pin(op/'recovery-health.json'), 'different M2 recovery owner')
    return 'automatic-owner'


def check_empty_download(odin, folder):
    """One fixed, raw-first list before the original Android departure intent."""
    import device_action_raw_capture_v1 as raw
    import s22plus_boot_only_f1_transport as transport

    with transport.pin_regular_file(Path(odin['path']), label='M2 pre-departure Odin',
                                    expected_size=odin['size'], expected_sha256=odin['sha256']) as exe:
        captured = raw.acquire_command([str(exe.path), '-l'], folder, 'predeparture-odin',
            timeout=5, stdout_maximum=8192, stderr_maximum=4096,
            executable='/proc/self/fd/'+str(exe.descriptor), pass_fds=(exe.descriptor,),
            before_spawn=lambda: transport.revalidate_pinned_path(exe))
        raw.require_success(captured)
        require(raw.read_stdout(captured, maximum=8192) == b'', 'Download census was not empty before M2 departure')


def check_pretransfer_recovery(root, op, operation, terminal, closed, rows):
    """Validate the exact no-transfer stop as history, including its original A."""
    import device_action_raw_capture_v1 as raw
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_native_records_v3 import canonical, digest
    from s22plus_native_session_v3 import Step

    expected = root/'workspace/private/outputs/s22plus-m2-reconnect-h0-20261204-1/task-1'
    require(op == expected/'operation-0001' and pin(expected/'closed.json')['sha256'] == PRETRANSFER_CLOSED
            and closed['recovered'] is terminal['recovered'] is True and closed['scientific_status'] == 'NO_PROOF'
            and operation['N']['ap']['sha256'] == AP_SHA and terminal['terminal_step'] == 'recovery-health'
            and terminal['terminal_result'] == pin(op/'recovery-health.json'), 'different pre-transfer M2 incident')
    receipts = [pin(p) for p in sorted((op/'journal').glob('*.json'))]
    require(digest(canonical(receipts)) == '0b6d4aedf45d41227eacbc6ecff4fbd5cabe1a057dc7261e89757f1a79f2274e'
            and len(rows) == len(receipts), 'different pre-transfer journal')
    effects = [(v['data']['step'],v['data']['action'],v['data']['role']) for v in rows if v['event']=='effect-intent']
    require(effects == [('android-download','download','A'),('recover-android','transfer','A')]
            and not (op/'claim-N.json').exists() and not (op/'install-native-first.json').exists()
            and not (op/'io-mainline-evidence').exists(), 'candidate activity after pre-transfer stop')
    attempt = op/'io-install-native-first'
    require(not list(attempt.rglob('launch.json')) and not list(attempt.rglob('odin.capture.json')),
            'candidate launch evidence after pre-transfer stop')
    items = read(verify(closed['raw_captures']))['captures']
    paths = sorted(expected.rglob('*.capture.json'))
    require([item['receipt'] for item in items] == [pin(p) for p in paths], 'different raw capture set')
    for path in paths:
        h = raw.load_handle(path)
        raw.read_stdout(h, maximum=max(1,h.stdout['size']))
        raw.read_stderr(h, maximum=max(1,h.stderr['size']))
    a = Adapter(root, op)
    result = a.recover_transfer_result(Step('recover-android','transfer','A'), operation)
    require(result == read(op/'recover-android.json') and 'recovery_window' not in read(verify(result['launch'])),
            'different original Android recovery transfer')
    return 'attended-recover'
