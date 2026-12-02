"""Exact rebuild4 image, goal evidence and same-stream base-v1 exchange."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import ipaddress
from pathlib import Path

import device_action_raw_capture_v1 as raw
import s22plus_mainline_profile_v1 as profile
from mainline.s22plus_installed_network_h0 import base1_wire, lan
from s22plus_installed_lan_observation_v1 import observe, outcome
from s22plus_mainline_installed_network_v1 import SOURCES as NETWORK_SOURCES
from s22plus_mainline_task_v1 import source_paths
from s22plus_native_records_v3 import clock, pin, private_path, publish, read, read_bytes, require, verify

POLICY = profile.BASE_V1_POLICY
SCOPE = 'S22PLUS_MAINLINE_GOAL_INSTALLED_BASE_V1'
QUALIFICATION = 's22plus-mainline-base-v1-qualification-v1'
AP_SHA = 'c3a0853436e727b516746a659e0c07ea734f77a0769419d7b530c068f3a344da'
BOOT_SHA = '25d6a9ca3091ca24b54115863297eea72ba66030bbb24ff0216c164df0a03c77'
STATIC_SHA = '26d04b9cb875e2959047cc7bbbae5925e49df7fbfa7e0d681dca423b0d94fffd'
PACKAGE_SHA = '3c44377af8909f0087d6433fd74bcfce773786844f1ffe2e09e8b15760ed39fa'
ODIN_SHA = '1d14be27d6664ca4f353b019f27acc1064be39948cd38a990da45ff5856c6074'
IMAGE_SHA = '0d7a5554a396150e4109528c4ff8e91bcc10a43d54ccc3fbab8e911c7b3a3470'
RETAINED = Path('workspace/private/outputs/s22plus-base-v1-rebuild4-20261203/candidate')

# The shared runtime closure can be computed without an enrolled child.
# Add the parent, predecessors, and the rebuild4 production build inputs.
ROOT = profile.ROOT
MAINLINE = 'workspace/public/src/mainline/'
REVALIDATION = 'workspace/public/src/scripts/revalidation/'
GOAL_POLICY = 'docs/operations/S22PLUS_MAINLINE_SERVER_GOAL_V1.md'
BUILD_SOURCES = {
    's22plus_canary_h0': (
        'build_loader.py', 'download-return.h', 'init.c', 'loader_entry_vm.py',
        'max77705-usb-route.h', 'package_loader.py',
        'protocol.h', 'qualify_loader.py', 'sources.json', 'uniloader-g0q-entry.patch',
        'vm.py', 'vm_evidence.py',
    ),
    's22plus_installed_network_h0': (
        'base1_result.h', 'base1_wire.py', 'check_lease.c', 'lease', 'network_result.h',
        'payload.py', 'prepare_delivery.py', 'qualify.py', 'serve.c', 'ssh_proof.c', 'station',
    ),
    's22plus_root_handoff_h0': (
        'build.py', 'coordinator.c', 'exec_seal.py', 'exec_view.c', 'handset_build.py',
        'intake_fixture.py', 'media.c.inc', 'partition_receipt.h', 'pid1_transition.c', 'post_result.h',
        'qualify_artifact.py', 'root_admission.c', 'root_table.py', 'single_mount_partition.h',
        'single_mount_vm.py', 'vm_backend.h', 'vm_trial.py', 'witness.c', 'witness_socket.h',
    ),
    's22plus_ufs_link_h0': (
        'boot_floor.py', 'cold_phy_tables.py', 'dwell.h', 'dwell_vm.py', 'link-report.h', 'link-runtime.h',
        'link_initramfs.py', 'recovery.h', 'usb-admission.h',
    ),
    's22plus_ufs_upstream_h0': (
        'combine_render.py', 'g0q_handover.c', 'g0q_native_mount.h', 'g0q_root_census.h',
        'g0q_ufs_gate.h', 'gate_render.py', 'handover_build.py', 'phy_render.py',
        'root_census_table.py', 'upstream_overlay.py',
    ),
    's22plus_wifi_h0': ('post_arm_gate/Kbuild', 'post_arm_gate/g0q_wlan_gate.c'),
}
SOURCES = tuple(sorted({
    *(str(path.relative_to(ROOT)) for path in source_paths(
        ROOT, image={'schema': profile.BASE_V1_SCHEMA}, recovery=True)),
    *NETWORK_SOURCES,
    POLICY, GOAL_POLICY,
    'docs/operations/S22PLUS_MAINLINE_INSTALLED_NETWORK_V1.md',
    'docs/operations/S22PLUS_MAINLINE_SINGLE_MOUNT_V1.md',
    'workspace/public/src/native-init/s22plus_fyg8_max77705_result_parser.inc.c',
    'workspace/public/src/scripts/analysis/s22plus_mainline_ufs_h0.py',
    'workspace/public/src/scripts/host_tools/s22plus_mainline_terminal_v1.py',
    *(REVALIDATION + name + '.py' for name in (
        'build_s22plus_direct_p3_boot', 'build_s22plus_fyg8_r4w1b_candidate',
        'build_s22plus_fyg8_r4w1c_watchdog_carrier', 'build_s22plus_inplace_m23_dts_exact_qmp_park',
        'build_s22plus_inplace_m4t1_magiskboot', 'build_s22plus_m31b_wdt_managed_park',
        'build_s22plus_marker_m31_boot', 'build_s22plus_ramoops_dtbo_enable', 's22plus_boot_slice',
        's22plus_fyg8_p241_dtbo_role_contract', 's22plus_fyg8_p286_boot_only_packager',
        's22plus_mainline_base_v1', 's22plus_mainline_base_v1_review_record',
        's22plus_mainline_goal_v1', 's22plus_mainline_series_v1', 's22plus_wifi_odin_preflight_v1',
    )),
    *(MAINLINE + directory + '/' + name for directory, names in BUILD_SOURCES.items() for name in names),
}))


def source_pins(root):
    return [dict(pin(root / path), path=path) for path in SOURCES]


def retained_bundle(candidate, *, verify_delivery=False):
    """Bind the copied artifacts to the unchanged offline qualification."""
    depth = len(RETAINED.parts)
    require(candidate.is_absolute() and len(candidate.parents) >= depth,
            'base-v1 requires the retained rebuild4 candidate')
    retained_root = candidate.parents[depth - 1]
    require(private_path(retained_root, candidate) == retained_root / RETAINED,
            'base-v1 requires the retained rebuild4 candidate')
    paths = {'static': ('qualified-static.json', STATIC_SHA),
             'package': ('package/result.json', PACKAGE_SHA),
             'odin': ('odin-candidate/verified.json', ODIN_SHA)}
    receipts = {name: pin(candidate / path) for name, (path, _) in paths.items()}
    require(all(receipts[name]['sha256'] == sha for name, (_, sha) in paths.items()),
            'retained rebuild4 qualification changed')
    static = read(verify(receipts['static']))
    package = read(verify(receipts['package']))
    original_ap = package['copies'][0]['ap']
    require(static['status'] == 'H0_STATIC_BUNDLE_CHECKED'
            and package['status'] == 'H0_BOOT_V4_PACKAGED_NOT_DEVICE_ADMITTED'
            and static['device_actions'] == package['device_actions'] == 0
            and static['activation'] is package['activation'] is False
            and original_ap['sha256'] == AP_SHA
            and all(row['ap']['sha256'] == AP_SHA and row['boot']['sha256'] == BOOT_SHA
                    for row in package['copies']), 'rebuild4 AP or boot image differs')
    # The receipts keep their original paths for provenance. Only the paths
    # used to read candidate files change, and each receipt keeps its digest.
    original = Path(static['manifest']['path']).parents[1]

    def copied_path(path):
        return candidate / Path(path).relative_to(original)

    def copied(receipt):
        return dict(receipt, path=str(copied_path(receipt['path'])))

    ap = copied(original_ap)
    manifest = read(verify(copied(static['manifest'])))
    loader = read(verify(copied(static['loader'])))
    require(manifest['schema'] == 's22plus-installed-base-v1' and manifest['vm'] is False
            and manifest['physical_admitted'] is False and manifest['device_actions'] == 0
            and package['loader_sha256'] == loader['loader']['sha256'],
            'rebuild4 runtime differs from its qualification')
    if verify_delivery:
        from s22plus_wifi_odin_preflight_v1 import verify_capture

        for copy in package['copies']:
            for item in (copy['boot'], copy['ap']):
                verify(copied(item), maximum=128 << 20)
        odin = read(verify(receipts['odin']))
        board = read(retained_root / 'workspace/public/src/device-action/profiles/s22plus_fyg8.json')
        require(Path(ap['path']).name == 'AP.tar.md5' and odin['ap'] == original_ap
                and odin['odin'] == board['transport']['odin']
                and odin['status'] == 'ODIN_ACCEPTED_AP_NO_DEVICE' and odin['device_actions'] == 0,
                'rebuild4 Odin evidence is for a different input')
        verify_capture(Path(original_ap['path']), copied(odin['capture']))

    for name in ('init', 'observer', 'initramfs'):
        manifest[name] = copied(manifest[name])
    manifest['key_path'] = str(copied_path(manifest['key_path']))
    manifest['inputs'] = [
        copied(item) if Path(item['path']).is_relative_to(original) else item
        for item in manifest['inputs']
    ]
    module = 'usr/lib/g0q_ml030.ko'
    manifest['handoff_members'][module] = copied(manifest['handoff_members'][module])
    # The loader already contains exact copies of the external Image and DTB.
    manifest['dtb'] = dict(manifest['dtb'], path=str(candidate / 'loader/source/blob/dtb'))
    loader['loader'] = copied(loader['loader'])
    loader['kernel']['image'] = str(candidate / 'loader/source/blob/Image')
    return retained_root, receipts, ap, manifest, loader


def member_receipt(ap):
    with profile.transport.pin_boot_only_ap(Path(ap['path']), label='installed base v1',
            expected_size=ap['size'], expected_sha256=ap['sha256']) as handle:
        return profile.transport.boot_only_member_receipt(handle, label='installed base v1')


def image_record(candidate, qualification, qualified, manifest, loader):
    key_path = Path(manifest['key_path'])
    key = read_bytes(key_path, maximum=32)
    identity = hashlib.sha256(b'S22PLUS-RO-HANDOFF-1' + key + b''.join(
        bytes.fromhex(row['sha256']) for row in manifest['inputs'])).hexdigest()
    require(len(key) == 32 and identity == manifest['candidate_id'], 'rebuild4 observer key differs')
    plan = qualified['lan_plan']
    files = qualified['lan_files']
    keys = candidate / 'lan'
    net = manifest['network']
    usb = ipaddress.IPv4Interface(net['host_ip'] + '/' + net['netmask'])
    wlan = ipaddress.IPv4Interface(plan['host'])
    require(set(plan) == {'host', 'interface', 'ifindex', 'usb_network', 'known', 'client'}
            and str(wlan.ip) == manifest['lan_peer'] and not wlan.network.overlaps(usb.network)
            and plan['usb_network'] == str(usb.network) and plan['interface']
            and type(plan['ifindex']) is int and plan['ifindex'] > 0
            and plan['known'] == str(keys / 'known') and plan['client'] == str(keys / 'client')
            and set(files) == {'known', 'client', 'ssh', 'ip'}
            and files['known'] in manifest['inputs'] and files['client']['path'] == plan['client']
            and files['ssh']['path'] == str(Path('/usr/bin/ssh').resolve())
            and files['ip']['path'] == str(Path('/usr/sbin/ip').resolve()),
            'base-v1 host plan or pinned files differ')
    kernel = loader['kernel']
    runtime = dict(kernel=dict(path=kernel['image'], sha256=kernel['sha256'], size=kernel['file_size']),
                   loader=loader['loader'], init=manifest['init'], observer=manifest['observer'],
                   dtb=manifest['dtb'], initramfs=manifest['initramfs'],
                   module=manifest['handoff_members']['usr/lib/g0q_ml030.ko'])
    return dict(schema=profile.BASE_V1_SCHEMA, profile=profile.PROFILE, namespace=profile.NAMESPACE,
                version=profile.VERSION, run_id_hex=identity[:32], ap=qualified['ap'],
                key=dict(path=str(key_path), size=32, sha256=hashlib.sha256(key).hexdigest()),
                ufs_link=True, qualification=qualification, debian_ram=qualification,
                download_return=qualification, runtime_sources=runtime, member=qualified['member'],
                lan_plan=plan, lan_files=files)


def binding(image, *, artifact_bytes=False):
    qualification = image['qualification']
    path = private_path(profile.ROOT, qualification['path'])
    admitted = pin(path.with_name('image-final.json'))
    require(path.name == 'qualified-final.json' and admitted['sha256'] == IMAGE_SHA
            and read(verify(admitted)) == image,
            'unpublished base-v1 image')
    qualified = read(verify(qualification))
    candidate = Path(qualified['retained']['static']['path']).parent
    _, receipts, ap, manifest, loader = retained_bundle(candidate)
    require(qualified['schema'] == QUALIFICATION and qualified['status'] == 'QUALIFIED_H0_ONLY'
            and qualified['device_actions'] == 0 and qualified['retained'] == receipts
            and qualified['ap'] == ap and image == image_record(candidate, qualification, qualified, manifest, loader),
            'unregistered base-v1 candidate')
    for item in image['lan_files'].values():
        verify(item, maximum=16 << 20)
    if artifact_bytes:
        require(member_receipt(ap) == image['member'], 'base-v1 AP member differs')
    return dict(manifest, debian_ram=dict(schema=profile.codec.LINK_SCHEMA, observer=manifest['observer'],
                inittab_sha256='bb9ce46a1388192b3dfd5eb8af5bf464d1283b03853953e236c348698b01ff99'),
                lan_plan=image['lan_plan'], lan_files=image['lan_files'],
                report_version=22, witness_floor_ms=60000, usb_route=True)


def validate(root, task):
    require(root == profile.ROOT, 'base-v1 owner checkout differs')
    binding(task['N'], artifact_bytes=True)


def classify(root, operation, terminal):
    from s22plus_mainline_ufs_access_v1 import rederive_return
    from s22plus_native_adapter_v3 import Adapter

    directory = Path(operation['task']['path']).parent / 'operation-0001'
    require(read(directory / 'operation.json') == operation, 'different base-v1 operation')
    returned = rederive_return(Adapter(root, directory), operation)
    link = returned['link']
    proof = link['result']
    historical = terminal['mainline']
    require(historical.get('ufs_evidence') == link
            and historical.get('installed_pid1') is proof['installed_pid1']
            and historical.get('installed_wifi_gateway') is proof['wifi_ok']
            and historical.get('installed_usb_ssh') is proof['usb_ssh']
            and historical.get('installed_lan_ssh') is proof['lan_ssh']
            and historical.get('ufs_gate_write_free') is proof['write_free'],
            'base-v1 terminal differs from its captures')
    require(proof['verdict'] == 'INSTALLED_BASE_V1_OBSERVED'
            and all(proof[name] is True for name in ('installed_pid1', 'wifi_ok', 'usb_ssh', 'lan_ssh', 'write_free'))
            and historical['status'] == 'PASS_INSTALLED_BASE_V1'
            and historical.get('automatic_download_return_proved') is True
            and historical.get('original_a_return_proved') is True,
            'unresolved base-v1 observation; inspect the closed owner')
    return 'proved'


def slots(folder, facts, ready, manifest, endpoint):
    net = manifest['network']
    usb = ipaddress.IPv4Interface(net['host_ip']+'/'+net['netmask'])
    wlan = manifest['lan_plan']
    require(wlan['usb_network'] == str(usb.network) and wlan['ifindex'] != endpoint['ifindex']
            and not ipaddress.IPv4Interface(wlan['host']).network.overlaps(usb.network),
            'base-v1 interfaces or subnets overlap')
    usb_plan = dict(wlan, interface=endpoint['interface'], ifindex=endpoint['ifindex'], host=str(usb))
    for name, att, plan, direct in zip(('usb','lan'),base1_wire.attempts(facts,ready,usb_peer=net['device_ip']),
                                      (usb_plan,wlan),(lan.direct_route,lan.direct)):
        yield name, folder/('ssh-'+name), att, dict(manifest,lan_plan=plan), direct


def rederive_receipts(folder, facts, ready, manifest, endpoint, deadline, receipt_limit):
    link = folder/'link-complete.json'
    receipts = []
    for name, path, att, bound, direct in slots(folder,facts,ready,manifest,endpoint):
        passed = outcome(path,att,bound,deadline,direct=direct,link=link,receipt_limit=receipt_limit)
        record = pin(path/'lan-done.json') if att['listening'] else None
        status = (2 if passed else 1) if att['listening'] else 0
        receipt = path/'disposition.json'
        result = read(receipt)
        completed = read(path/'lan-done.json')['finished_ns'] if record else read(link)['finished_ns']
        require(result == dict(channel=name,status=status,link=pin(link),challenge=att['challenge'],
                               attempt=record,sealed_ns=result['sealed_ns'])
                and completed <= result['sealed_ns'] < receipt_limit, 'base-v1 SSH receipt changed or late')
        receipts.append((status,bytes.fromhex(pin(receipt)['sha256'])))
    return receipts


def observe_attempts(folder, facts, ready, manifest, endpoint, deadline, receipt_limit, guard):
    link = folder/'link-complete.json'
    require(clock()<deadline,'base-v1 SSH window expired before attempts')
    def attempt(slot):
        name, path, att, bound, direct = slot
        path.mkdir(mode=0o700)
        observe(path,att,bound,deadline,guard,direct=direct,link=link)
        passed = outcome(path,att,bound,deadline,direct=direct,link=link,receipt_limit=receipt_limit)
        record = pin(path/'lan-done.json') if att['listening'] else None
        status = (2 if passed else 1) if att['listening'] else 0
        publish(path/'disposition.json',dict(channel=name,status=status,link=pin(link),
                                             challenge=att['challenge'],attempt=record,sealed_ns=clock()))
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(attempt,slots(folder,facts,ready,manifest,endpoint)))
    return rederive_receipts(folder,facts,ready,manifest,endpoint,deadline,receipt_limit)


def observe_finish(client, folder, finish, deadline, capture_frame, guard):
    require(clock()<deadline,'base-v1 finish window expired')
    captured = raw.publish_captured_bytes(folder,'base1-finish',stdout=finish,stderr=b'')
    publish(folder/'base1-finish-intent.json',dict(finish=pin(captured.receipt_path),
            ready=pin(folder/'link-complete.json'),opened_ns=clock(),deadline_ns=deadline))
    guard()
    remaining = (deadline-clock())/1e9
    require(remaining>0,'base-v1 finish dispatch expired')
    client.settimeout(min(1,remaining))
    client.sendall(finish)
    publish(folder/'base1-finish-sent.json',dict(intent=pin(folder/'base1-finish-intent.json'),sent_ns=clock()))
    final = capture_frame(client,folder,'base1-final',base1_wire.FINAL,deadline)
    publish(folder/'base1-complete.json',dict(sent=pin(folder/'base1-finish-sent.json'),
            final=pin(final.receipt_path),finished_ns=clock()))


def rederive_final(folder, finish, deadline, bytes_for):
    intent = read(folder/'base1-finish-intent.json')
    sent = read(folder/'base1-finish-sent.json')
    complete = read(folder/'base1-complete.json')
    require(intent == dict(finish=pin(folder/'base1-finish.capture.json'),ready=pin(folder/'link-complete.json'),
                           opened_ns=intent['opened_ns'],deadline_ns=deadline)
            and sent == dict(intent=pin(folder/'base1-finish-intent.json'),sent_ns=sent['sent_ns'])
            and complete == dict(sent=pin(folder/'base1-finish-sent.json'),final=pin(folder/'base1-final.capture.json'),
                                 finished_ns=complete['finished_ns'])
            and all(read(folder/('ssh-'+name)/'disposition.json')['sealed_ns'] <= intent['opened_ns']
                    for name in ('usb','lan'))
            and read(folder/'link-complete.json')['finished_ns'] <= intent['opened_ns'] <= sent['sent_ns'] <
            complete['finished_ns'] < deadline
            and bytes_for(folder,'base1-finish',base1_wire.FINISH) == finish,
            'base-v1 finish or final capture does not bind the original attempt')
    return bytes_for(folder,'base1-final',base1_wire.FINAL)
