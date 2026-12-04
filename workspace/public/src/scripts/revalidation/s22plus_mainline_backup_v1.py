"""One exact attended, file-level FYG8 backup. Recovery depends only on the original owner."""
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import threading

from s22plus_native_records_v3 import Journal,clock,host_boot,pin,publish,read,require,verify

PASSIVE_OWNER='workspace/private/outputs/s22plus-backup-attended-h0-20261205-1'
ROUTED_OWNER='workspace/private/outputs/s22plus-backup-route-attended-h0-20261205-1'
CALIBRATION_OWNER='workspace/private/outputs/s22plus-backup-calibration-attended-h0-20261205-1'
UFS_OWNER='workspace/private/outputs/s22plus-backup-ufs-ready-attended-h0-20261205-1'
FILE_OWNER='workspace/private/outputs/s22plus-file-backup-attended-h0-20261205-1'
OWNER='workspace/private/outputs/s22plus-file-calibration-attended-h0-20261205-1'
LEGACY_SCHEMA='s22plus-mainline-mountless-backup-image-v1'
SCHEMA='s22plus-mainline-file-backup-image-v1'
POLICY='docs/operations/S22PLUS_MAINLINE_RAM_BACKUP_V1.md'
REVIEW='workspace/public/src/device-action/bindings/s22plus_mainline_ram_backup_file_calibration_v1_review.json'
SCOPE='S22PLUS_FYG8_USB_FILE_CALIBRATION_V1'
STATUS='AUTHENTICATED_FYG8_BACKUP_RECEIPT'
WIFI_CLOSED='62055523abb225dd17191cd358aa322083af0a082c2c9e1cf9cdf494aeab9aec'
ROUTED_PREVIOUS='65b5b389bce83b8cb14910601b9af3d1ee15c76a7512e382ff32134b7c0933de'
CALIBRATION_PREVIOUS='2f226879be393bf806f6a9e188d2acdc137f743a92910880ffdbfb3fc20d4e24'
UFS_PREVIOUS='8ffb33f87ba2a381adc8da026e29816b0c350c38a5c9807e0f630f095e8b5da5'
FILE_PREVIOUS='ab56d55412accbd3d4a72722f4f3f324d2d9f6ac53a5204b92caa9541d071c70'
PREVIOUS='77fdb8fe32dee9e63d1dcf0bc304678d83e65030b36508d344e6771d796b94ab'
PASSIVE_AP='a96916796a42d8232245d3270c9fdb0a21b93a7c5bb96f0c20a4054d166df004'
ROUTED_AP='f89bdd3cbb22e5787d6159c438af9b110f863adbb49941c13cf7b23514bb51e3'
CALIBRATION_AP='51b02e431de3be9ee12f550b481912014c0a0333609131bed85739ccd9df422c'
UFS_AP='052b40a61e85da1b1c78986267450fe0811d7c97ddb0dbc70fcafbd2c9012617'
FILE_AP='abfe22cd191001f7e8ac49297ff154a34522357e78dec411868e93d3103b37d6'
AP='f39116be9499a3b821b0dc3acdbc602c9f424f92f07813c62fbc4e8b8d1fd1ff'
PASSIVE_DELIVERY='workspace/private/outputs/s22plus-usb-backup-image-h0-20261204-1/qualified/delivery.json'
ROUTED_DELIVERY='workspace/private/outputs/s22plus-backup-route-h0-20261205-1/qualified/delivery.json'
CALIBRATION_DELIVERY='workspace/private/outputs/s22plus-backup-calibration-h0-20261205-1/qualified/delivery.json'
UFS_DELIVERY='workspace/private/outputs/s22plus-backup-ufs-ready-h0-20261205-1/qualified/delivery.json'
FILE_DELIVERY='workspace/private/outputs/s22plus-debian-file-backup-h0-20261205/control/final/delivery.json'
DELIVERY='workspace/private/outputs/s22plus-file-calibration-h0-20261205-1/control/final/delivery.json'
PASSIVE_SEALED='dded72c2bbfd714f75ae34f1438af1a53495e22138d538448d1d06072ce9def8'
ROUTED_SEALED='06161d3a361f025ec16aedacf7a84ce1064e8132bcf8ad357c51e32c752bdc75'
CALIBRATION_SEALED='422cf510a83585b3c705b969d2d5a0546e347738969f0426764cdd27c51ab782'
UFS_SEALED='70cfd239e5108f0b8eaac6f3348dd90bff0e7a1ea82f1a61046797fca582a289'
FILE_SEALED='2883a21a3be624b7d7d7e813fe8407de235656b31edee3c82147874859ab9c90'
SEALED='2837d6c2b54ccf5940c33beb7e85e9c776416063f8496804a6551c107f761743'
# Receipt-only routing remains available to previously consumed recovery owners.
RELEASES = {
    PASSIVE_AP: (PASSIVE_OWNER, WIFI_CLOSED, PASSIVE_DELIVERY, PASSIVE_SEALED),
    ROUTED_AP: (ROUTED_OWNER, ROUTED_PREVIOUS, ROUTED_DELIVERY, ROUTED_SEALED),
    CALIBRATION_AP: (CALIBRATION_OWNER, CALIBRATION_PREVIOUS, CALIBRATION_DELIVERY, CALIBRATION_SEALED),
    UFS_AP: (UFS_OWNER,UFS_PREVIOUS,UFS_DELIVERY,UFS_SEALED),
    FILE_AP: (FILE_OWNER,FILE_PREVIOUS,FILE_DELIVERY,FILE_SEALED),
    AP: (OWNER, PREVIOUS, DELIVERY, SEALED),
}

def release(candidate):
    require(candidate in RELEASES,'unknown backup candidate')
    return RELEASES[candidate]

ARRIVAL_NS=930_000_000_000
SOURCES=(POLICY,'workspace/public/src/mainline/s22plus_canary_h0/max77705_route_record.py',
         *('workspace/public/src/scripts/revalidation/'+p+'.py' for p in
           ('s22plus_mainline_m2_v1','s22plus_mainline_goal_v1','s22plus_mainline_smp_v1','s22plus_mainline_base_v1',
            's22plus_wifi_odin_preflight_v1')),'workspace/public/src/scripts/revalidation/s22plus_mainline_backup_v1.py',
         *('workspace/public/src/mainline/s22plus_native_data_backup_h0/'+p for p in
           ('backup_init.c','backup_cdb.h','reader.c','transport.go','receive_tls.py','model_receive.py','build_module.py','build_ram.py')))

FILE_SOURCES=tuple('workspace/public/src/mainline/s22plus_debian_file_backup_h0/'+f
                   for f in ('collector.py','control.py','ssh_stream.py'))
SOURCES+=FILE_SOURCES+('workspace/public/src/mainline/s22plus_installed_network_h0/lan.py',
                       'workspace/public/src/mainline/s22plus_installed_network_h0/pass_fd.py')

def selected(image):
    return image.get('schema') in (SCHEMA,LEGACY_SCHEMA)

def exact_span(image):
    require(selected(image) and image['qualification']['sha256']==release(image['ap']['sha256'])[3],
            'wrong backup return identity')
    return ARRIVAL_NS

def delivery(root, *, candidate=AP, passive=False):
    _,_,path,seal=release(PASSIVE_AP if passive else candidate)
    ref=pin(root/path)
    require(ref['sha256']==seal,'backup delivery changed')
    return ref,read(verify(ref))

def image_for(root, *, candidate=AP, passive=False):
    ref,v=delivery(root,candidate=candidate,passive=passive)
    return dict(schema=SCHEMA if v['ap']['sha256'] in (FILE_AP,AP) else LEGACY_SCHEMA,profile='mainline-ram-v1',namespace='ml001',version='mainline-ram-1',
                run_id_hex=v['ap']['sha256'][:32],ap=v['ap'],member=v['member'],qualification=ref,runtime_sources=v['runtime_sources'])

def binding(root,image,*,artifact_bytes=False):
    candidate=image['ap']['sha256']
    ref,v=delivery(root,candidate=candidate)
    require(image==image_for(root,candidate=candidate),'unqualified backup image')
    if artifact_bytes:
        from s22plus_mainline_smp_v1 import member_receipt
        from s22plus_wifi_odin_preflight_v1 import verify_evidence
        for p in v['runtime_sources'].values():verify(p,maximum=128<<20)
        tls_context(v)
        if candidate in (FILE_AP,AP):
            require(set(v['ssh'])=={'pc','known'},'file-export SSH key set')
            for key in v['ssh'].values():verify(key)
        require(v['member']==member_receipt(v['ap']),'backup boot archive member changed')
        verify_evidence(root,v['ap'],read(verify(v['odin'])))
    return dict(candidate_id=image['ap']['sha256'],network=v['network'],port=47649)

def tls_context(v):
    from cryptography import x509
    from datetime import datetime,timezone
    credentials={k:verify(p) for k,p in v['credentials'].items()}
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname=False
    ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    ctx.maximum_version=ssl.TLSVersion.TLSv1_3
    ctx.load_verify_locations(cafile=credentials['server.crt'])
    ctx.load_cert_chain(credentials['client.crt'],credentials['client.key'])
    cert=x509.load_pem_x509_certificate(credentials['server.crt'].read_bytes())
    now=datetime.now(timezone.utc)
    require(cert.not_valid_before_utc<=now<cert.not_valid_after_utc, 'backup certificate validity expired')
    return ctx,cert

def original_predecessor(root,base):
    from s22plus_mainline_goal_v1 import tip,checked_closure
    require(base==root/OWNER,'different calibration candidate owner')
    previous=read(base/'connector-preparation.json')['preceding_closed']
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_native_session_v3 import Step
    file_dir=root/FILE_OWNER/'task-1'
    require(previous==pin(file_dir/'closed.json') and previous['sha256']==PREVIOUS,'file calibration predecessor differs')
    check_closed_backup(file_dir,read(verify(previous)),FILE_AP)
    previous=read(file_dir.parent/'connector-preparation.json')['preceding_closed']
    previous_dir=root/UFS_OWNER/'task-1';closed=read(verify(previous))
    require(previous==pin(previous_dir/'closed.json') and previous['sha256']==FILE_PREVIOUS,'exact file-export predecessor')
    op=previous_dir/'operation-0001';request=read(op/'operation.json');terminal=read(verify(closed['current_android_terminal']))
    require(terminal['recovered'] and terminal['terminal_step']=='recovery-health'
            and terminal['terminal_result']==pin(op/'recovery-health.json'),'different original owner recovery')
    transfer=Adapter(root,op).recover_transfer_result(Step('recover-android','transfer','A'),request)
    require(transfer==read(op/'recover-android.json') and transfer['completed'],'original Android transfer evidence')
    check_closed_backup(previous_dir,closed,UFS_AP,attended_recovery=True)
    previous=read(previous_dir.parent/'connector-preparation.json')['preceding_closed']
    for folder,digest,ap in ((CALIBRATION_OWNER,UFS_PREVIOUS,CALIBRATION_AP),(ROUTED_OWNER,CALIBRATION_PREVIOUS,ROUTED_AP),(PASSIVE_OWNER,ROUTED_PREVIOUS,PASSIVE_AP)):
        directory=root/folder/'task-1'
        require(previous==pin(directory/'closed.json') and previous['sha256']==digest,'backup predecessor changed')
        check_closed_backup(directory,read(verify(previous)),ap)
        previous=read(directory.parent/'connector-preparation.json')['preceding_closed']
    require(previous==tip(root) and previous['sha256']==WIFI_CLOSED,'different Wi-Fi chain')
    checked_closure(root,previous)


def check_closed_backup(directory,closed,ap,*,attended_recovery=False):
    from s22plus_native_target_io_v3 import health_projection
    op=directory/'operation-0001'
    require(closed['task']==pin(directory/'task.json') and closed['operation']==pin(op/'operation.json')
            and closed['current_android_terminal']==pin(op/'terminal.json'),'different backup operation')
    task=read(verify(closed['task'])); terminal=read(verify(closed['current_android_terminal']))
    require(task['N']['ap']['sha256']==ap and closed['scientific_status']=='NO_PROOF' and
            terminal['research_closed'] and closed['terminal_state']==terminal['terminal_state']=='ANDROID_CLOSED_HEALTHY'
            and closed['original_A_transfers_total']==closed['original_N_transfers_total']==1
            and ((attended_recovery and ap==UFS_AP) or terminal['mainline'].get('automatic_original_a_dispatched') is True),'backup recovery is unproved')
    rows=Journal(op/'journal').rows()
    require(len(rows)==closed['journal_rows'] and pin(op/'journal'/f'{len(rows)-1:04d}.json')==closed['journal_tail'],
            'backup journal changed')
    health=read(verify(read(verify(terminal['terminal_result']))['health']))
    require(health==health_projection(health['captures'],task['target'],task['A']) and health['rooted_android_health']
            and health['boot_id_sha256']!=read(op/'io-preflight/health.json')['boot_id_sha256'],'backup final health differs')

def check_storage(base):
    require(shutil.disk_usage(base).free >= (18<<30),'insufficient private staging and verification space')

def calibration_recorder(folder, intent):
    """Append bounded host metadata under the existing capture and signed route."""
    sequence = 0
    route = None
    def save(event):
        nonlocal sequence, route
        if route is None:
            route = pin(folder/'backup-route.json')
            require(read(verify(route))['intent']==intent,'calibration route belongs to another capture')
        sequence += 1
        publish(folder/f'calibration-{sequence:02d}.json', dict(intent=intent, route=route, **event))
    return save


def prep_recorder(folder):
    def save(event):
        record=dict(permit=pin(folder/'backup-permit.json'), received_ns=clock(), event=event)
        publish(folder/('ufs-'+event['stage']+'.json'),record)
    return save


def observe(adapter,request,guard):
    from mainline.s22plus_native_data_backup_h0 import receive_tls
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    import s22plus_mainline_access_v1 as access
    import s22plus_mainline_profile_v1 as profile
    from s22plus_native_session_v3 import Step
    manifest=binding(adapter.root,request['N'])
    require(manifest['candidate_id']==AP,'only fresh route candidate can start capture')
    _,v=delivery(adapter.root)
    plan=adapter.configuration(request)['mainline_access']
    folder=adapter.folder(profile.SELECTION,create=True)
    window=access.window_for(adapter,request)
    publish(folder/'window.json',window)
    launch=read(verify(adapter.recover_transfer_result(Step('install-native-first','transfer','N'),request)['launch']))
    grant=read(verify(request['grant']))
    limit=min(grant['deadline_ns'],launch['boottime_ns']+805_000_000_000)
    def live():
        guard()
        require(host_boot()==grant['host_boot'] and clock()<limit,'backup source window expired')
    found=access.poll_endpoint(folder,manifest,window['deadline_ns'],live)
    found=access.configure(plan,manifest,found,folder,live,deadline_ns=window['deadline_ns'])
    def endpoint(phase):
        live()
        require(access.endpoint(access.capture_endpoint(folder,'usb-'+phase),manifest)==found,'backup NCM generation changed')
    check_storage(folder)
    ctx,cert=tls_context(v)
    nonce=secrets.token_bytes(32)
    intent=publish(folder/'backup-intent.json',dict(operation=pin(adapter.directory/'operation.json'),
        endpoint=pin(folder/'endpoint.json'),source=AP,nonce=nonce.hex(),host_boot=grant['host_boot'],deadline_ns=limit))
    Journal(adapter.directory/'journal').append('backup-capture-intent',intent=intent)
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,found['interface'].encode()+b'\0')
        sock.bind((manifest['network']['host_ip'],0))
        endpoint('before-connect');sock.settimeout(5)
        sock.connect((manifest['network']['device_ip'],manifest['port']))
        with ctx.wrap_socket(sock) as tls:
            endpoint('after-connect')
            tls.settimeout(125)
            def interrupt():
                try:tls.shutdown(socket.SHUT_RDWR)
                except OSError:pass
            timer=threading.Timer(max(0,(limit-clock())/1e9),interrupt)
            timer.daemon=True;timer.start()
            def save_route(result):
                endpoint('route-receipt')
                record=publish(folder/'backup-route.json',dict(intent=intent,receipt=result))
                Journal(adapter.directory/'journal').append('backup-route-observed',receipt=record)
            try:
                from mainline.s22plus_debian_file_backup_h0 import collector
                collector.exchange(adapter,folder,tls,cert,v,manifest,intent,nonce,endpoint,limit,save_route)
            finally:timer.cancel()
    return rederive(adapter,request)

def rederive(adapter,request):
    from cryptography.hazmat.primitives.asymmetric import ec
    import s22plus_mainline_profile_v1 as profile
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    import s22plus_mainline_access_v1 as access
    from s22plus_native_session_v3 import Step
    import device_action_raw_capture_v1 as raw
    folder=adapter.folder(profile.SELECTION)
    window=read(folder/'window.json');grant=read(verify(request['grant']))
    start=read(verify(adapter.recover_transfer_result(Step('install-native-first','transfer','N'),request)['launch']))['boottime_ns']
    manifest=binding(adapter.root,request['N'])
    intent=pin(folder/'backup-intent.json');i=read(verify(intent))
    permit=pin(folder/'backup-permit.json');p=read(verify(permit))
    fin=read(folder/'backup-finished.json');v=fin['proof']
    require(i['operation']==pin(adapter.directory/'operation.json') and i['source']==manifest['candidate_id'] and
            i['host_boot']==window['host_boot']==grant['host_boot'] and i['endpoint']==pin(folder/'endpoint.json') and
            i['deadline_ns']==min(grant['deadline_ns'],start+805_000_000_000) and start<=p['when_ns']<fin['finished_ns']<i['deadline_ns']
            and p['intent']==fin['intent']==intent and i['nonce']==v['nonce'] and p['boot_id']==v['boot_id']
            and p['rate']==(int(v['rate'],16) if manifest['candidate_id'] in (FILE_AP,AP) else v['calibrated_Bps']),'backup owner or timing differs')
    journal=Journal(adapter.directory/'journal').rows()
    require([x['data'] for x in journal if x['event'] in ('backup-capture-intent','backup-permit-intent')]==
            [dict(intent=intent),dict(permit=permit)],'backup intents changed')
    require([x['data'] for x in journal if x['event']=='backup-capture-complete']==[dict(receipt=pin(folder/'backup-finished.json'))],
            'backup receipt differs from original completion')
    _,meta=delivery(adapter.root,candidate=manifest['candidate_id'])
    cert=x509.load_pem_x509_certificate(verify(meta['credentials']['server.crt']).read_bytes())
    if manifest['candidate_id'] not in (FILE_AP,AP):
        require(cert.fingerprint(hashes.SHA256()).hex()==v['server_sha256'],'backup peer identity differs')
    if manifest['candidate_id']!=PASSIVE_AP:
        route_pin=pin(folder/'backup-route.json')
        require([x['data'] for x in journal if x['event']=='backup-route-observed']==[dict(receipt=route_pin)],
                'USB route receipt has different owner')
        route=read(verify(route_pin))
        evidence=route['receipt']
        require(route['intent']==intent and evidence['boot_id']==v['boot_id'] and evidence['nonce']==i['nonce']
                and evidence['peer']==cert.fingerprint(hashes.SHA256()).hex(),'USB route session differs')
        from mainline.s22plus_native_data_backup_h0.receive_tls import admit_route, verify_route_signature
        verify_route_signature(cert,evidence)
        admit_route(evidence)
    if manifest['candidate_id'] in (FILE_AP,AP):
        from mainline.s22plus_debian_file_backup_h0.control import verify_final
        verify_final(cert,bytes.fromhex(i['nonce']),p['boot_id'],p['rate'],p['witness'],v)
        require(v['witness_signature']==p['witness_signature'],'permit signature mismatch')
        import stat
        archive=folder/'archive.partial'
        st=archive.lstat()
        require(archive.resolve(strict=True)==archive and stat.S_ISREG(st.st_mode) and st.st_nlink==1 and
                st.st_size==v['size'] and stat.S_IMODE(st.st_mode)==0o400,'private capture staging differs')
        require(fin['ssh_result']==pin(folder/'ssh-result.json') and read(verify(fin['ssh_result']))==dict(intent=intent,size=v['size'],digest=v['digest']),
                'SSH result differs from signed final')
        for phase in ('before-connect','after-connect','before-permit','at-permit','before-ssh','after-ssh-connect','before-ack'):
            require(access.endpoint(raw.load_handle(folder/('usb-'+phase+'.capture.json')),manifest)==read(verify(i['endpoint'])),
                    'retained file-export USB endpoint differs')
        return dict(proof=dict(status=STATUS,receipt=pin(folder/'backup-finished.json')),intent=intent,permit=permit,operation=i['operation'])
    if manifest['candidate_id']==UFS_AP:
        from mainline.s22plus_native_data_backup_h0.receive_tls import PREP_STAGES, verify_prep
        last_guest=0
        last_host=p['when_ns']
        for number,stage in enumerate(PREP_STAGES,1):
            entry=read(folder/('ufs-'+stage+'.json'))
            require(entry['permit']==permit and last_host<=entry['received_ns']<=fin['finished_ns'],
                    'preparation owner or host timestamp differs')
            e=entry['event']
            decoded=verify_prep(cert,bytes.fromhex(i['nonce']),p['boot_id'].encode('ascii'),p['rate'].to_bytes(8,'big'),
                                bytes.fromhex(e['raw']),bytes.fromhex(e['signature']),number,last_guest)
            require(e==decoded and not e['errno'],'preparation milestone differs')
            if stage=='module_result' and e['worker_rc'] is not None:
                require((e['worker_rc'],e['worker_step'])==(0,12),'ready partition contradicts worker result')
            last_guest=e['guest_boot_ms']
            last_host=entry['received_ns']
    for phase in ('before-connect','after-connect','before-permit','before-ack'):
        require(access.endpoint(raw.load_handle(folder/('usb-'+phase+'.capture.json')),manifest)==read(verify(i['endpoint'])),
                'retained backup endpoint differs')
    cert.public_key().verify(bytes.fromhex(v['signature']),b'S22-FYG8-BACKUP-FINAL-v1'+bytes.fromhex(v['transcript_sha256']),
                             ec.ECDSA(hashes.SHA256()))
    return dict(proof=dict(status=STATUS,receipt=pin(folder/'backup-finished.json')),
                intent=intent,permit=permit,operation=i['operation'])

def terminal(adapter,request):
    from cryptography.exceptions import InvalidSignature
    try:value=rederive(adapter,request)
    except (InvalidSignature,ValueError,OSError,KeyError,TypeError) as error:
        return dict(status='NO_PROOF',evidence_error=str(error)[:200])
    return dict(status='AUTHENTICATED_BACKUP_CAPTURED_PENDING_RESTORE_CHECK',authenticated_usb=True,observation=value)
