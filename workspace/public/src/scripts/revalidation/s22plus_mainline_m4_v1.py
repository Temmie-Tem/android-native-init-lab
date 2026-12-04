"""Exact attended FYG8 service-file owner and evidence. No standalone device commands."""
from pathlib import Path

from s22plus_native_records_v3 import Journal, host_boot, pin, publish, read, require, verify

SCHEMA = 's22plus-mainline-m4-service-file-image-v1'
AP = '4ef3cc6c5d826ffee22888c8d6660d9e324acb568654df3502e671f324028a77'
SEALED = '8e85df886e824eb837ec0e0cc5f0e8cdd8f37b95d37579f8a19ca086372f03eb'
PREVIOUS = '90049d90193ed88c70e603469dcd98129c1aaccd56f60b4498efc60c8c8e84b8'
OWNER = 'workspace/private/outputs/s22plus-m4-service-attended-h0-20261205-1'
DELIVERY = 'workspace/private/outputs/s22plus-m4-candidate-r3-hM256i3f/delivery.json'
REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_m4_service_v1_review.json'
SCOPE = 'S22PLUS_FYG8_M4_ONE_SERVICE_FILE_TWO_BOOTS'
STATUS = 'AUTHENTICATED_SERVICE_FILE_RETAINED'
BASE = 'workspace/public/src/'
CANDIDATE_SOURCES = tuple(BASE + p for p in (
    'mainline/s22plus_root_handoff_h0/m4_collect.py',
    'mainline/s22plus_root_handoff_h0/m4_control.py',
    'mainline/s22plus_native_data_backup_h0/receive_tls.py',
    'mainline/s22plus_native_data_backup_h0/model_receive.py',
    'native-init/s22plus_fyg8_max77705_result_parser.inc.c',
    'mainline/s22plus_canary_h0/max77705_route_record.py',
    'mainline/s22plus_root_handoff_h0/resident/m4_handset_init.c',
    'mainline/s22plus_root_handoff_h0/resident/m4_handset_io.c',
    'mainline/s22plus_root_handoff_h0/resident/m4_handset_io.h',
    'mainline/s22plus_root_handoff_h0/resident/m4_installed_service.inc',
    'mainline/s22plus_root_handoff_h0/resident/m4_control.go',
    'mainline/s22plus_root_handoff_h0/resident/build_m4_ufs.py',
    'mainline/s22plus_root_handoff_h0/resident/m4_ufs_gate.patch',
    'mainline/s22plus_root_handoff_h0/resident/m4_boot_media.patch',
    'mainline/s22plus_root_handoff_h0/resident/m4_window_controller.patch',
    'mainline/s22plus_root_handoff_h0/resident/m4_write_window.h',
    'mainline/s22plus_root_handoff_h0/resident/m4_boot_media.h',
    'mainline/s22plus_root_handoff_h0/resident/m4_window_controller.h',
))
SOURCES = CANDIDATE_SOURCES + tuple(BASE + 'scripts/revalidation/' + p + '.py' for p in (
    's22plus_mainline_m4_v1', 's22plus_mainline_backup_v1', 's22plus_mainline_m2_v1',
    's22plus_mainline_smp_v1', 's22plus_mainline_base_v1', 's22plus_wifi_odin_preflight_v1',
))


def require_recovery_image(image):
    require(image['schema'] == SCHEMA and image['ap']['sha256'] == AP and
            image['qualification']['sha256'] == SEALED, 'M4 recovery identity differs')


def delivery(root):
    receipt = pin(root / DELIVERY)
    require(receipt['sha256'] == SEALED, 'M4 qualification changed')
    return receipt, read(verify(receipt))


def image_for(root):
    receipt, value = delivery(root)
    require(value['ap']['sha256'] == AP, 'M4 AP differs')
    return dict(schema=SCHEMA, profile='mainline-ram-v1', namespace='ml001', version='mainline-ram-1',
                run_id_hex=AP[:32], ap=value['ap'], member=value['member'], qualification=receipt,
                runtime_sources=value['runtime_sources'])


def backup_ready(value):
    # Archive and booted restore qualification are sealed in the exact carrier delivery.
    from s22plus_boot_only_f1_transport import pin_regular_file
    archive = value['archive']
    with pin_regular_file(Path(archive['path']), label='M4 recoverable native_data archive',
                          expected_size=archive['size'], expected_sha256=archive['sha256']):
        pass
    restored = read(verify(value['restore']))
    require(restored['status'] == 'RESTORABLE_FILE_COPY_VERIFIED' and
            restored['source_sha256'] == archive['sha256'] and restored['closure'] == value['predecessor'],
            'M4 restored root qualification differs')
    verify(restored['boot']['fsck'])
    verify(restored['boot']['boot_log'])


def binding(root, image, *, artifact_bytes=False):
    from s22plus_mainline_backup_v1 import tls_context
    from s22plus_mainline_smp_v1 import member_receipt
    from s22plus_wifi_odin_preflight_v1 import verify_evidence
    _, value = delivery(root)
    require(image == image_for(root), 'unqualified M4 image')
    if artifact_bytes:
        for receipt in value['runtime_sources'].values():
            verify(receipt, maximum=128 << 20)
        require(member_receipt(value['ap']) == value['member'], 'M4 BOOT member changed')
        verify_evidence(root, value['ap'], read(verify(value['odin'])))
        tls_context(value)
        for result in value['qemu']:
            verify(result)
        backup_ready(value)
    return dict(candidate_id=AP, network=value['network'], port=value['port'])


def verify_predecessor(root, base, previous):
    from s22plus_mainline_backup_v1 import OWNER as previous_owner
    from s22plus_native_target_io_v3 import health_projection
    require(base == root/OWNER and previous == pin(root/previous_owner/'task-1/closed.json') and
            previous['sha256'] == PREVIOUS, 'wrong M4 predecessor or owner')
    closed = read(verify(previous))
    terminal = read(verify(closed['current_android_terminal']))
    task = read(verify(closed['task']))
    health = read(verify(read(verify(terminal['terminal_result']))['health']))
    require(closed['terminal_state'] == terminal['terminal_state'] == 'ANDROID_CLOSED_HEALTHY' and
            terminal['research_closed'] and closed['original_A_transfers_total'] == closed['original_N_transfers_total'] == 1 and
            health == health_projection(health['captures'], task['target'], task['A']) and health['rooted_android_health'],
            'M4 predecessor did not recover Android')


def owner_binding(request, value):
    grant = read(verify(request['grant']))
    require(grant['task'] == request['task'] and read(verify(request['task']))['N'] == request['N'],
            'M4 control belongs to another task')
    return dict(task=bytes.fromhex(request['task']['sha256']),
                **{key: bytes.fromhex(value['media'][key]) for key in ('identity', 'initial', 'fs_uuid')})


def observe(adapter, request, guard):
    import s22plus_mainline_profile_v1 as profile
    from mainline.s22plus_root_handoff_h0 import m4_collect
    from s22plus_native_session_v3 import Step
    manifest = binding(adapter.root, request['N'])
    _, value = delivery(adapter.root)
    adapter.recover_transfer_result(Step('install-native-first', 'transfer', 'N'), request)
    grant = read(verify(request['grant']))
    require(host_boot() == grant['host_boot'], 'different M4 grant epoch')
    root = adapter.folder(profile.SELECTION, create=True)
    operation = pin(adapter.directory/'operation.json')
    intent = publish(root/'m4-collection.json', dict(operation=operation, grant=request['grant'], task=request['task']))
    journal = Journal(adapter.directory/'journal')
    journal.append('m4-collection-intent', intent=intent)
    result = m4_collect.collect(adapter, request, manifest, value, owner_binding(request, value), grant, guard,
                                grant['deadline_ns'] - m4_collect.ANDROID_RESERVE - m4_collect.DOWNLOAD_OBSERVATION)
    receipt = publish(root/'m4-result.json', dict(intent=intent, proof=result))
    journal.append('m4-collection-complete', receipt=receipt)
    return rederive(adapter, request)


def rederive(adapter, request):
    import s22plus_mainline_profile_v1 as profile
    from cryptography import x509
    from cryptography.exceptions import InvalidSignature
    from mainline.s22plus_root_handoff_h0 import m4_control
    root = adapter.folder(profile.SELECTION)
    _, value = delivery(adapter.root)
    cert = x509.load_pem_x509_certificate(verify(value['credentials']['server.crt']).read_bytes())
    try:
        proof = m4_control.retained_result(root/'m4', cert, **owner_binding(request, value))
    except InvalidSignature as error:
        raise ValueError('M4 retained device signature differs') from error
    intent = pin(root/'m4-collection.json')
    receipt = pin(root/'m4-result.json')
    rows = Journal(adapter.directory/'journal').rows()
    require(read(verify(intent)) == dict(operation=pin(adapter.directory/'operation.json'), grant=request['grant'],
                                         task=request['task']) and read(verify(receipt)) == dict(intent=intent, proof=proof)
            and [(r['event'], r['data']) for r in rows if r['event'].startswith('m4-collection-')] ==
            [('m4-collection-intent', dict(intent=intent)), ('m4-collection-complete', dict(receipt=receipt))],
            'M4 signed observation differs from its original owner')
    return dict(proof=proof, receipt=receipt, intent=intent)
