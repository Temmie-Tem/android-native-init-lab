"""One exact attended, mountless FYG8 backup. Recovery depends only on the original owner."""
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import threading

from s22plus_native_records_v3 import Journal,clock,host_boot,pin,publish,read,require,verify

OWNER='workspace/private/outputs/s22plus-backup-attended-h0-20261205-1'
SCHEMA='s22plus-mainline-mountless-backup-image-v1'
POLICY='docs/operations/S22PLUS_MAINLINE_RAM_BACKUP_V1.md'
REVIEW='workspace/public/src/device-action/bindings/s22plus_mainline_ram_backup_v1_review.json'
SCOPE='S22PLUS_FYG8_CALIBRATED_RAM_BACKUP_V1'
STATUS='AUTHENTICATED_FYG8_BACKUP_RECEIPT'
PREVIOUS='62055523abb225dd17191cd358aa322083af0a082c2c9e1cf9cdf494aeab9aec'
AP='a96916796a42d8232245d3270c9fdb0a21b93a7c5bb96f0c20a4054d166df004'
DELIVERY='workspace/private/outputs/s22plus-usb-backup-image-h0-20261204-1/qualified/delivery.json'
SEALED='dded72c2bbfd714f75ae34f1438af1a53495e22138d538448d1d06072ce9def8'
ARRIVAL_NS=930_000_000_000
SOURCES=(POLICY,
         *('workspace/public/src/scripts/revalidation/'+p+'.py' for p in
           ('s22plus_mainline_m2_v1','s22plus_mainline_goal_v1','s22plus_mainline_smp_v1','s22plus_mainline_base_v1',
            's22plus_wifi_odin_preflight_v1')),'workspace/public/src/scripts/revalidation/s22plus_mainline_backup_v1.py',
         *('workspace/public/src/mainline/s22plus_native_data_backup_h0/'+p for p in
           ('backup_init.c','backup_cdb.h','reader.c','transport.go','receive_tls.py','model_receive.py','build_module.py','build_ram.py')))

def selected(image):
    return image.get('schema')==SCHEMA

def exact_span(image):
    require(selected(image) and image['ap']['sha256']==AP and image['qualification']['sha256']==SEALED,
            'wrong backup return identity')
    return ARRIVAL_NS

def delivery(root):
    ref=pin(root/DELIVERY)
    require(ref['sha256']==SEALED,'backup delivery changed')
    return ref,read(verify(ref))

def image_for(root):
    ref,v=delivery(root)
    return dict(schema=SCHEMA,profile='mainline-ram-v1',namespace='ml001',version='mainline-ram-1',
                run_id_hex=AP[:32],ap=v['ap'],member=v['member'],qualification=ref,runtime_sources=v['runtime_sources'])

def binding(root,image,*,artifact_bytes=False):
    ref,v=delivery(root)
    require(image==image_for(root) and image['ap']['sha256']==AP,'unqualified backup image')
    if artifact_bytes:
        from s22plus_mainline_smp_v1 import member_receipt
        from s22plus_wifi_odin_preflight_v1 import verify_evidence
        for p in v['runtime_sources'].values():verify(p,maximum=128<<20)
        tls_context(v)
        require(v['member']==member_receipt(v['ap']),'backup boot archive member changed')
        verify_evidence(root,v['ap'],read(verify(v['odin'])))
    return dict(candidate_id=AP,network=v['network'],port=47649)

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
    prior=read(base/'connector-preparation.json')['preceding_closed']
    require(prior['sha256']==PREVIOUS and prior==tip(root),'different backup predecessor')
    checked_closure(root,prior)

def check_storage(base):
    require(shutil.disk_usage(base).free >= (18<<30),'insufficient private staging and verification space')

def observe(adapter,request,guard):
    from mainline.s22plus_native_data_backup_h0 import receive_tls
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    import s22plus_mainline_access_v1 as access
    import s22plus_mainline_profile_v1 as profile
    from s22plus_native_session_v3 import Step
    manifest=binding(adapter.root,request['N'])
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
            def permit(boot,rate):
                endpoint('before-permit')
                require(0<rate<=1<<32,'invalid measured rate')
                p=publish(folder/'backup-permit.json',dict(intent=intent,boot_id=boot,rate=rate,when_ns=clock()))
                Journal(adapter.directory/'journal').append('backup-permit-intent',permit=p)
                live()
            try:
                proof=receive_tls.receive(tls,folder/'backup.partial.ext4',cert.fingerprint(hashes.SHA256()),
                          nonce=nonce,before_permit=permit,before_ack=lambda:endpoint('before-ack'))
                require(clock()<limit,'backup completion expired')
                os.chmod(folder/'backup.partial.ext4',0o400)
                complete=publish(folder/'backup-finished.json',dict(intent=intent,proof=proof,finished_ns=clock()))
                Journal(adapter.directory/'journal').append('backup-capture-complete',receipt=complete)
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
    require(i['operation']==pin(adapter.directory/'operation.json') and i['source']==AP and
            i['host_boot']==window['host_boot']==grant['host_boot'] and i['endpoint']==pin(folder/'endpoint.json') and
            i['deadline_ns']==min(grant['deadline_ns'],start+805_000_000_000) and start<=p['when_ns']<fin['finished_ns']<i['deadline_ns']
            and p['intent']==fin['intent']==intent and i['nonce']==v['nonce'] and p['boot_id']==v['boot_id']
            and p['rate']==v['calibrated_Bps'],'backup owner or timing differs')
    journal=Journal(adapter.directory/'journal').rows()
    require([x['data'] for x in journal if x['event'] in ('backup-capture-intent','backup-permit-intent')]==
            [dict(intent=intent),dict(permit=permit)],'backup intents changed')
    require([x['data'] for x in journal if x['event']=='backup-capture-complete']==[dict(receipt=pin(folder/'backup-finished.json'))],
            'backup receipt differs from original completion')
    _,meta=delivery(adapter.root)
    cert=x509.load_pem_x509_certificate(verify(meta['credentials']['server.crt']).read_bytes())
    require(cert.fingerprint(hashes.SHA256()).hex()==v['server_sha256'],'backup peer identity differs')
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
