"""ML030 same-socket late witness, one module permit and conditional Download."""
from pathlib import Path
import hashlib
import secrets
import socket
import time
import uuid

import device_action_raw_capture_v1 as raw
import s22plus_mainline_access_v1 as access
import s22plus_mainline_attach_v1 as attach
import s22plus_mainline_download_access_v1 as download
import s22plus_mainline_profile_v1 as profile
from s22plus_native_records_v3 import Journal, clock, host_boot, pin, publish, read, require, verify
from mainline.s22plus_ufs_link_h0 import link_wire as wire
from s22plus_mainline_ufs_image_v1 import report_version_for, witness_floor_for

def pid1_intake(image):
    try:
        if profile.installed_pid1(image) or profile.integrated_network(image) or profile.base1_exchange(image) or profile.service_exchange(image):
            from mainline.s22plus_root_handoff_h0 import single_mount_intake
            return single_mount_intake
        from mainline.s22plus_root_handoff_h0 import host_intake
        return host_intake
    except (ImportError, SyntaxError) as error:
        raise ValueError('installed PID1 intake unavailable') from error


def _report_modes():
    """The single report-version declaration beside the module sources."""
    import sys
    source = str(profile.ROOT/'workspace/public/src/mainline/s22plus_ufs_link_h0')
    if source not in sys.path:
        sys.path.insert(0, source)
    import report_modes
    return report_modes


def _automatic(version):
    """Report versions that arm the child-owned automatic Download attempt."""
    modes = _report_modes()
    return type(version) is int and modes.FIRST['hce_handoff'] <= version <= modes.LATEST


LATE_NS=540_000_000_000
GAP_NS=300_000_000_000
# Witness floor (route capability only): the guest refuses a challenge before
# BOOTTIME 60 s. The host waits until the first response's guest uptime plus the
# host gap reaches the floor with a 2 s margin, and at least 1 s in any case.
FLOOR_MS=60_000
FLOOR_MARGIN_NS=2_000_000_000
FLOOR_MIN_GAP_NS=1_000_000_000
assert FLOOR_MS==wire.FLOOR_MS


def floor_for(request):
    """The wire witness floor for this image: None (300 s witness) or FLOOR_MS."""
    return FLOOR_MS if witness_floor_for(request['N']) else None


def witness_gap_ns(request,t0_ms):
    """The host gap from sealing the first response to the late challenge."""
    if not witness_floor_for(request['N']):
        return GAP_NS
    require(type(t0_ms) is int and 0<t0_ms<120_000,'witness floor first uptime')
    return max(FLOOR_MIN_GAP_NS,(FLOOR_MS-t0_ms)*1_000_000+FLOOR_MARGIN_NS)
RETURN_EVENT='ml030-return-intent'


def selected(request):
    return download.selected(request) and request['N'].get('ufs_link') is True


def late_window(adapter,request):
    base=access.window_for(adapter,request)
    grant=read(verify(request['grant']))
    return dict(initial=pin(adapter.folder(profile.SELECTION)/'window.json'),host_boot=base['host_boot'],
                opened_ns=base['opened_ns'],deadline_ns=min(grant['deadline_ns'],base['opened_ns']+(795_000_000_000 if profile.wifi_ten(request['N']) else LATE_NS)))


def capture_frame(client,folder,name,size,deadline):
    writer=raw.RawCaptureWriter(folder,name,stdout_maximum=size,stderr_maximum=0)
    try:
        download.receive(client,writer,size,deadline)
    except BaseException as error:
        writer.finalize(returncode=None,timed_out=clock()>=deadline,producer_error_type=type(error).__name__)
        raise
    return writer.finalize(returncode=0)


def bytes_for(folder,label,maximum):
    handle=raw.load_handle(folder/(label+'.capture.json'))
    raw.require_success(handle)
    return raw.read_stdout(handle,maximum=maximum)


def wire_identity(manifest,base):
    key=Path(manifest['key_path']).read_bytes()
    identity=bytes.fromhex(manifest['candidate_id'])
    first=bytes.fromhex(read(verify(base['attempt']))['nonce'])
    boot=uuid.UUID(base['proof']['boot_id']).bytes
    return key,identity,first,boot,base['proof']['uptime_ms']


def base1_limits(folder, late_ns, t1):
    from mainline.s22plus_installed_network_h0 import base1_wire
    dispatch = read(folder/'witness-intent.json')['requested_ns']
    return base1_wire.attempt_deadline(late_ns,dispatch,t1), min(late_ns,dispatch+(535_000-t1)*1_000_000)


def arm_receipt(adapter,request,base,*,late=False,nonce=None):
    folder=adapter.folder(profile.SELECTION)
    manifest=profile.image_binding(request['N'])
    key,identity,n0,boot,_=wire_identity(manifest,base)
    label='recovery-live' if late else 'recovery-arm'
    done=read(folder/(label+'-complete.json'))
    require(set(done)=={'capture','finished_ns'} and done['capture']==pin(folder/(label+'.capture.json')),
            'recovery arm raw binding')
    window=late_window(adapter,request) if late else read(verify(base['window']))
    start=read(folder/'witness-intent.json')['requested_ns'] if late else read(verify(base['base']))['finished_ns']
    require(start<=done['finished_ns']<window['deadline_ns'],'recovery arm original window')
    decode_arm=wire.recovery_arm
    if profile.wifi_ten(request['N']):
        from mainline.s22plus_wifi_ten_minute_h0.collector import recovery_arm as decode_arm
    facts=decode_arm(bytes_for(folder,label,wire.HEADER.size+32),key,identity,n0,
                            nonce if late else n0,boot,late=late)
    return dict(facts,complete=pin(folder/(label+'-complete.json')))


def rederive_witness(adapter,request):
    require(selected(request),'ML030 witness selection')
    folder=adapter.folder(profile.SELECTION)
    base=download.rederive_base(adapter,request)
    manifest=profile.image_binding(request['N'])
    window=read(folder/'late-window.json')
    require(window==late_window(adapter,request),'ML030 original late window')
    issuance=attach.rederive(adapter.directory,base['window'])
    first_done=read(verify(base['base']))['finished_ns']
    closed=read(verify(issuance))['closed_ns']
    intent=read(folder/'witness-intent.json'); completed=read(folder/'witness-complete.json')
    require(intent==dict(base=base,attach=issuance,window=pin(folder/'late-window.json'),
            query=pin(folder/'late-query.capture.json'),requested_ns=intent['requested_ns']) and
            completed==dict(intent=pin(folder/'witness-intent.json'),reply=pin(folder/'witness.capture.json'),
                            finished_ns=completed['finished_ns']) and
            first_done<=closed<read(verify(base['window']))['deadline_ns'] and
            first_done+witness_gap_ns(request,base['proof']['uptime_ms'])<=intent['requested_ns']<
            completed['finished_ns']<window['deadline_ns'],
            'ML030 witness ordering or records')
    key,identity,n0,boot,t0=wire_identity(manifest,base)
    query=bytes_for(folder,'late-query',wire.HEADER.size+32)
    require(len(query)==wire.HEADER.size+32,'ML030 query size')
    n1=wire.HEADER.unpack_from(query)[3]
    require(query==wire.frame(b'G030ASK1',16,key,identity,n0,n1,boot,t0,0),'ML030 fresh challenge')
    reply=bytes_for(folder,'witness',wire.HEADER.size+32)
    floor=floor_for(request)
    t1=wire.witness(reply,key,identity,n0,n1,boot,t0,floor_ms=floor)
    if floor is not None:
        require(t1>=FLOOR_MS and t1>t0,'witness floor guest uptime')
    recovery={}
    if _automatic(report_version_for(request['N'])):
        recovery=dict(recovery_arm=arm_receipt(adapter,request,base),
                      recovery_live=arm_receipt(adapter,request,base,late=True,nonce=n1))
        require(read(verify(recovery['recovery_live']['complete']))['finished_ns']<=completed['finished_ns'],
                'recovery live receipt must precede witness')
    endpoint=read(verify(base['endpoint']))
    require(access.endpoint(raw.load_handle(folder/'usb-before-witness.capture.json'),manifest)==endpoint,
            'ML030 witness endpoint changed')
    return dict(base=base,window=pin(folder/'late-window.json'),witness=pin(folder/'witness-complete.json'),
                boot_id=base['proof']['boot_id'],uptime_ms=t1,host_gap_ns=intent['requested_ns']-first_done,**recovery)


class SmpPrePermitStop(ValueError):
    """A sealed partial or changed CPU mask: the guest closed before any permit."""


def smp_codec():
    try:
        from mainline.s22plus_canary_h0 import smp_wire
        return smp_wire
    except (ImportError,SyntaxError) as error:
        raise ValueError('SMP CPU witness decoder unavailable') from error


def rederive_smp(adapter,request):
    """Both authenticated CPU witnesses from the sealed base, witness and sidecar captures."""
    require(profile.smp_witness(request['N']),'SMP witness selection')
    folder=adapter.folder(profile.SELECTION)
    witness=rederive_witness(adapter,request)
    done=read(folder/'smp-cpu-complete.json')
    require(done==dict(witness=pin(folder/'witness-complete.json'),capture=pin(folder/'smp-cpu.capture.json'),
                       finished_ns=done['finished_ns']) and
            read(verify(witness['witness']))['finished_ns']<=done['finished_ns']<read(verify(witness['window']))['deadline_ns'],
            'SMP CPU sidecar does not follow its late witness')
    manifest=profile.image_binding(request['N'])
    base=witness['base']
    n0=bytes.fromhex(read(verify(base['attempt']))['nonce'])
    n1=wire.HEADER.unpack_from(bytes_for(folder,'late-query',wire.HEADER.size+32))[3]
    cpu=smp_codec().rederive(raw.load_handle(verify(base['response'])),raw.load_handle(folder/'witness.capture.json'),
                             raw.load_handle(folder/'smp-cpu.capture.json'),manifest,n0,n1)
    require(cpu['late_ms']==witness['uptime_ms'],'SMP late sample is not the witness sample')
    return dict(cpu=cpu,complete=pin(folder/'smp-cpu-complete.json'))


def capture_smp(client,folder,deadline):
    cpu=capture_frame(client,folder,'smp-cpu',smp_codec().LATE_SIZE,deadline)
    return publish(folder/'smp-cpu-complete.json',dict(witness=pin(folder/'witness-complete.json'),
                   capture=pin(cpu.receipt_path),finished_ns=clock()))


def smp_close(client,folder,deadline):
    """After a non-0xff pair the guest sends nothing more and closes before any permit."""
    extra=0
    while True:
        remaining=(deadline-clock())/1e9;require(remaining>0,'SMP pre-permit close window expired')
        client.settimeout(min(1,remaining))
        try:data=client.recv(1)
        except socket.timeout:continue
        extra=len(data);break
    receipt=publish(folder/'smp-close.json',dict(cpu=pin(folder/'smp-cpu-complete.json'),eof=extra==0,
                                                  extra_bytes=extra,finished_ns=clock()))
    require(extra==0,'SMP partial-mask stream carried bytes before its close')
    return receipt


def rederive_smp_close(adapter,request):
    """The sealed negative: one non-0xff pair, a clean pre-permit EOF and no permit intent."""
    smp=rederive_smp(adapter,request);folder=adapter.folder(profile.SELECTION)
    closed=read(folder/'smp-close.json')
    window=read(verify(rederive_witness(adapter,request)['window']))
    rows=[r for r in Journal(adapter.directory/'journal').rows() if r['event']=='effect-intent' and
          r['data']['step']==profile.SELECTION]
    require(not smp['cpu']['stable_eight'] and
            closed==dict(cpu=smp['complete'],eof=True,extra_bytes=0,finished_ns=closed['finished_ns']) and
            read(verify(smp['complete']))['finished_ns']<=closed['finished_ns']<window['deadline_ns'] and
            not (folder/'permit-intent.json').exists() and not (folder/'permit-sent.json').exists() and not rows,
            'SMP negative lacks its clean pre-permit close')
    return dict(smp,close=pin(folder/'smp-close.json'))


def permit_intent(adapter,request):
    witness=rederive_witness(adapter,request);folder=adapter.folder(profile.SELECTION)
    manifest=profile.image_binding(request['N']);value=read(folder/'permit-intent.json')
    require(value==dict(operation=pin(adapter.directory/'operation.json'),witness=witness,
            permit=pin(folder/'permit.capture.json'),requested_ns=value['requested_ns'],
            deadline_ns=read(verify(witness['window']))['deadline_ns'],host_boot=read(verify(witness['window']))['host_boot']) and
            read(verify(witness['witness']))['finished_ns']<=value['requested_ns']<value['deadline_ns'],
            'ML030 permit intent binding')
    key,identity,n0,boot,t0=wire_identity(manifest,witness['base'])
    reply=bytes_for(folder,'witness',wire.HEADER.size+32);n1=wire.HEADER.unpack_from(reply)[3]
    require(bytes_for(folder,'permit',wire.HEADER.size+32)==wire.frame(b'G030GO01',18,key,identity,n0,n1,boot,t0,witness['uptime_ms'],
                                                                    floor_ms=floor_for(request)),
            'ML030 permit bytes')
    rows=[r['data'] for r in Journal(adapter.directory/'journal').rows() if r['event']=='effect-intent' and
          r['data']['step']==profile.SELECTION]
    require(len(rows)==1 and rows[0]['action']==download.ACTION and rows[0]['role']=='N' and
            rows[0]['recovery'] is False and rows[0]['detail']==value,'ML030 unique compound intent')
    return value


def m2_context(adapter, request, intent, manifest):
    """Only the original signed CPU witness, journaled permit and actual USB peer."""
    from mainline.s22plus_root_handoff_h0.single_mount_intake import BootWitness
    folder = adapter.folder(profile.SELECTION)
    witness = intent['witness']
    base = witness['base']
    cpu = rederive_smp(adapter, request)
    require(cpu['cpu']['stable_eight'] and read(verify(cpu['complete']))['finished_ns'] <= intent['requested_ns'],
            'M2 permit preceded the full CPU evidence')
    key, identity, n0, boot, t0 = wire_identity(manifest, base)
    q = bytes_for(folder, 'late-query', wire.HEADER.size+32)
    n1 = wire.HEADER.unpack_from(q)[3]
    dispatch = read(folder/'witness-intent.json')['requested_ns']
    return (bytes_for(folder,'link',wire.result_size(report_version_for(request['N']))),
            bytes_for(folder,'pid1',216),bytes_for(folder,'witness',wire.HEADER.size+32),
            key,identity,BootWitness(n0,n1,boot,t0),manifest,read(verify(base['endpoint'])),
            dispatch,witness['uptime_ms'],intent['deadline_ns'],cpu['cpu'])


def rederive_link(adapter,request,*,include_lan_outcome=True):
    """Independent of Download intent, ACK, step completion, rollback and health."""
    intent=permit_intent(adapter,request);folder=adapter.folder(profile.SELECTION)
    manifest=profile.image_binding(request['N']);base=intent['witness']['base']
    sent=read(folder/'permit-sent.json');done=read(folder/'link-complete.json')
    pilot=profile.pid1_exchange(request['N'])
    post={'post':pin(folder/'pid1.capture.json')} if pilot else {}
    network=profile.integrated_network(request['N'])
    base1=profile.base1_exchange(request['N'])
    smp=profile.smp_v1(request['N'])
    if network or base1: post['network']=pin(folder/'network.capture.json')
    require(sent==dict(intent=pin(folder/'permit-intent.json'),sent_ns=sent['sent_ns']) and
            done==dict(permit=pin(folder/'permit-sent.json'),response=pin(folder/'link.capture.json'),finished_ns=done['finished_ns'],**post) and
            intent['requested_ns']<=sent['sent_ns']<done['finished_ns']<intent['deadline_ns'],
            'ML030 result does not follow original permit')
    require(access.endpoint(raw.load_handle(folder/'usb-before-permit.capture.json'),manifest)==read(verify(base['endpoint'])),
            'ML030 dispatch endpoint changed')
    key,identity,n0,boot,t0=wire_identity(manifest,base)
    data=bytes_for(folder,'link',wire.result_size(report_version_for(request['N'])))
    witness=bytes_for(folder,'witness',wire.HEADER.size+32)
    if pilot:
        intake=pid1_intake(request['N'])
        late_query=bytes_for(folder,'late-query',wire.HEADER.size+32)
        n1=wire.HEADER.unpack_from(late_query)[3]
        binding=intake.BootWitness(n0,n1,boot,t0)
        after=bytes_for(folder,'pid1',216)
        if profile.service_exchange(request['N']):
            from mainline.s22plus_service_reconnect_h0 import m2_host
            facts = intake.derive(data, after, witness, key, identity, binding)
            ctx = m2_context(adapter, request, intent, manifest)
            facts.pop('control_nonce', None)
            service = 'wifi_ten' if profile.wifi_ten(request['N']) else 'm3' if profile.m3_v1(request['N']) else 'm2'
            facts.update(status=service.upper()+'_HANDOFF_ONLY', normal_return=False, recovery_return=False)
            if include_lan_outcome:
                require(access.endpoint(raw.load_handle(folder/f'usb-before-{service}-finish.capture.json'),manifest)
                        == read(verify(base['endpoint'])), 'M2 finish endpoint changed')
                if service == 'wifi_ten':
                    from mainline.s22plus_wifi_ten_minute_h0 import collector
                    evidence, nonce = collector.exchange(None,folder,*ctx)
                elif service == 'm3':
                    from mainline.s22plus_m3_short_h0 import m3_host
                    evidence, nonce = m3_host.exchange(None,folder,*ctx)
                else:
                    evidence, nonce = m2_host.read_original_stream(folder,*ctx)
                allowed = evidence['verdict'] != 'SAFETY_FAILURE_ADMITTED_WRITES'
                facts[service]=evidence
                facts.update(verdict=evidence['verdict'],status=evidence['verdict'],
                             normal_return=False,recovery_return=allowed,control_nonce=nonce)
        elif base1:
            import s22plus_mainline_base_v1 as owner
            codec=owner.base1_wire
            ready=bytes_for(folder,'network',codec.READY)
            facts=codec.readiness(data,after,ready,witness,key,identity,binding)
            if include_lan_outcome:
                endpoint=read(verify(base['endpoint']))
                require(access.endpoint(raw.load_handle(folder/'usb-before-base1-finish.capture.json'),manifest)==endpoint,
                        'base-v1 finish endpoint changed')
                args=(folder,facts,ready,manifest,endpoint)
                cutoff,receipt_limit=base1_limits(folder,intent['deadline_ns'],intent['witness']['uptime_ms'])
                finish=codec.finish_frame(ready,owner.rederive_receipts(*args,cutoff,receipt_limit),key,identity)
                final=owner.rederive_final(folder,finish,receipt_limit,bytes_for)
                facts=codec.final_result(facts,ready,finish,final,witness,key,identity)
                facts['final_capture']=pin(folder/'base1-complete.json')
            facts.update(status=facts['verdict'],normal_return=False)
        elif network:
            from mainline.s22plus_installed_network_h0 import lan
            from s22plus_installed_lan_observation_v1 import outcome
            facts=lan.decode(data,after,bytes_for(folder,'network',lan.SIZE),witness,key,identity,binding)
            if include_lan_outcome:
                facts['lan_ssh']=outcome(folder,facts,manifest,intent['deadline_ns'])
        else:
            facts=intake.derive(data,after,witness,key,identity,binding)
        if not base1 and not profile.service_exchange(request['N']):
            facts.update(status=facts['verdict'],normal_return=facts['installed_pid1'],recovery_return=True)
    else:
        facts=wire.result(data,witness,key,identity,report_version=report_version_for(request['N']))
    if smp:
        cpu=rederive_smp(adapter,request)
        require(cpu['cpu']['stable_eight'] and read(verify(cpu['complete']))['finished_ns']<=intent['requested_ns'],
                'SMP permit requires both full masks before its intent')
        facts=dict(facts,smp=cpu)
        if 'control_nonce' in facts:
            # The guest binds its Download digest to both sealed CPU witnesses.
            facts['control_nonce']=smp_codec().return_digest(facts['control_nonce'],cpu['cpu'])
    if 'control_nonce' in facts:facts=dict(facts,control_nonce=facts['control_nonce'].hex())
    return dict(base=base,witness=intent['witness'],result=facts,response=done['response'],complete=pin(folder/'link-complete.json'))


def return_limit(request, folder, link, deadline):
    if not profile.service_exchange(request['N']):
        return deadline
    dispatch = read(folder/'witness-intent.json')['requested_ns']
    limit_ms = 795_000 if profile.wifi_ten(request['N']) else 465_000
    return min(deadline, dispatch + (limit_ms-link['witness']['uptime_ms'])*1_000_000)


def return_intent(adapter,request):
    link=rederive_link(adapter,request);folder=adapter.folder(profile.SELECTION)
    require(wire.return_allowed(link['result']),'ML030 result cannot select return')
    value=read(folder/'control-intent.json');window=read(verify(link['witness']['window']))
    cutoff=return_limit(request,folder,link,window['deadline_ns'])
    grant=read(verify(request['grant']))
    require(value==dict(operation=pin(adapter.directory/'operation.json'),link=link,control=pin(folder/'control.capture.json'),
            requested_ns=value['requested_ns'],deadline_ns=min(grant['deadline_ns'],value['requested_ns']+600_000_000_000),
            observation_deadline_ns=cutoff,host_boot=window['host_boot']) and
            read(verify(link['complete']))['finished_ns']<=value['requested_ns']<cutoff,
            'ML030 return intent ordering')
    rows=[r for r in Journal(adapter.directory/'journal').rows() if r['event']==RETURN_EVENT]
    require(len(rows)==1 and rows[0]['data']==dict(step=profile.SELECTION,intent=pin(folder/'control-intent.json')) and
            value['requested_ns']<=rows[0]['boottime_ns']<cutoff,'ML030 unique conditional return intent')
    manifest=profile.image_binding(request['N']);key,identity,_,_,_=wire_identity(manifest,link['base'])
    require(bytes_for(folder,'control',download.codec(manifest).CONTROL_SIZE)==download.codec(manifest).control(
            key,identity,bytes.fromhex(link['result']['control_nonce']),link['base']['proof']['boot_id']),
            'ML030 return does not bind the complete signed result')
    return value


def rederive_return(adapter,request):
    intent=return_intent(adapter,request);folder=adapter.folder(profile.SELECTION)
    link=intent['link'];base=link['base'];connection=read(folder/'connection.json')
    manifest=profile.image_binding(request['N'])
    require(connection==dict(attempt=base['attempt'],response=base['response'],ack=pin(folder/'ack.capture.json'),
            sent_complete_request=True,sent_complete_control=True,eof=True,descriptor_closed=True,
            finished_ns=connection['finished_ns']) and
            intent['requested_ns']<connection['finished_ns']<intent['observation_deadline_ns'], 'ML030 return connection incomplete')
    require(access.endpoint(raw.load_handle(folder/'usb-before-control.capture.json'),manifest)==read(verify(base['endpoint'])),
            'ML030 return endpoint changed')
    key,identity,_,_,_=wire_identity(manifest,base);codec=download.codec(manifest)
    accepted=codec.verify_ack(bytes_for(folder,'ack',codec.ACK_SIZE+1),key,identity,
                              bytes.fromhex(link['result']['control_nonce']),base['proof']['boot_id'])
    return dict(base,action=download.ACTION,accepted=accepted,link=link,
                control=pin(folder/'control-intent.json'),ack=pin(folder/'ack.capture.json'),connection=pin(folder/'connection.json'))


def observe(adapter,request,guard,before_permit):
    require(selected(request),'ML030 observation selection')
    manifest=profile.image_binding(request['N']);folder=adapter.folder(profile.SELECTION,create=True)
    window=access.window_for(adapter,request);window_pin=publish(folder/'window.json',window)
    late=late_window(adapter,request);publish(folder/'late-window.json',late)
    def checked_endpoint(phase,limit):
        guard();require(clock()<limit,'ML030 dispatch window expired')
        require(access.endpoint(access.capture_endpoint(folder,'usb-'+phase),manifest)==found,'ML030 endpoint changed')
        require(clock()<limit,'ML030 endpoint capture exceeded window')
    def initial_guard():
        guard();require(clock()<window['deadline_ns'],'ML030 first observation expired')
    found = access.poll_endpoint(folder, manifest, window['deadline_ns'], initial_guard,
                                 attach_operation=adapter.directory)
    found=access.configure(adapter.configuration(request)['mainline_access'],manifest,found,folder,initial_guard,
                           deadline_ns=window['deadline_ns'],attach_operation=adapter.directory)
    def socket_guard(phase):
        require(phase in ('before-connect','after-connect','before-control'),'ML030 socket phase')
        checked_endpoint(phase,late['deadline_ns'] if phase=='before-control' else window['deadline_ns'])
    def after_base(client,proof,nonce):
        base=download.rederive_base(adapter,request);require(base['proof']==proof,'ML030 W0 changed')
        automatic=_automatic(report_version_for(request['N']))
        if automatic:
            armed=capture_frame(client,folder,'recovery-arm',wire.HEADER.size+32,window['deadline_ns'])
            publish(folder/'recovery-arm-complete.json',dict(capture=pin(armed.receipt_path),finished_ns=clock()))
            arm_receipt(adapter,request,base)
        closure=attach.close_issuance(adapter.directory,window_pin,guard=initial_guard)
        ready=read(verify(base['base']))['finished_ns']+witness_gap_ns(request,base['proof']['uptime_ms'])
        require(ready<late['deadline_ns'],'ML030 witness cannot fit original window')
        while clock()<ready:
            time.sleep(min(1,max(0,(ready-clock())/1e9)))
        checked_endpoint('before-witness',late['deadline_ns'])
        n1=secrets.token_bytes(32);key,identity,n0,boot,t0=wire_identity(manifest,base)
        require(nonce==n0,'ML030 W0 nonce changed')
        query=wire.frame(b'G030ASK1',16,key,identity,n0,n1,boot,t0,0)
        packet=raw.publish_captured_bytes(folder,'late-query',stdout=query,stderr=b'')
        publish(folder/'witness-intent.json',dict(base=base,attach=closure,window=pin(folder/'late-window.json'),
                query=pin(packet.receipt_path),requested_ns=clock()))
        require(clock()<late['deadline_ns'],'ML030 late query expired')
        client.settimeout(min(1,(late['deadline_ns']-clock())/1e9));client.sendall(query)
        if automatic:
            live=capture_frame(client,folder,'recovery-live',wire.HEADER.size+32,late['deadline_ns'])
            publish(folder/'recovery-live-complete.json',dict(capture=pin(live.receipt_path),finished_ns=clock()))
            arm_receipt(adapter,request,base,late=True,nonce=n1)
        reply=capture_frame(client,folder,'witness',wire.HEADER.size+32,late['deadline_ns'])
        publish(folder/'witness-complete.json',dict(intent=pin(folder/'witness-intent.json'),reply=pin(reply.receipt_path),finished_ns=clock()))
        witness=rederive_witness(adapter,request)
        if profile.smp_witness(request['N']):
            capture_smp(client,folder,late['deadline_ns'])
            cpu=rederive_smp(adapter,request)['cpu']
            if not cpu['stable_eight']:
                smp_close(client,folder,late['deadline_ns'])
                rederive_smp_close(adapter,request)
                # No permit and no control: the armed child's 555 s fallback is the only return.
                raise SmpPrePermitStop('SMP '+cpu['cpu_result']+'; guest closed before the permit')
        permit=wire.frame(b'G030GO01',18,key,identity,n0,n1,boot,t0,witness['uptime_ms'],floor_ms=floor_for(request))
        planned=raw.publish_captured_bytes(folder,'permit',stdout=permit,stderr=b'')
        def detail():
            value=dict(operation=pin(adapter.directory/'operation.json'),witness=witness,permit=pin(planned.receipt_path),
                       requested_ns=clock(),deadline_ns=late['deadline_ns'],host_boot=host_boot())
            require(value['requested_ns']<late['deadline_ns'],'ML030 permit publication expired')
            publish(folder/'permit-intent.json',value)
            return value
        before_permit(detail)
        permit_intent(adapter,request)
        checked_endpoint('before-permit',late['deadline_ns'])
        client.settimeout(min(1,(late['deadline_ns']-clock())/1e9));client.sendall(permit)
        publish(folder/'permit-sent.json',dict(intent=pin(folder/'permit-intent.json'),sent_ns=clock()))
        post={}
        if profile.pid1_exchange(request['N']):
            result,after=pid1_intake(request['N']).capture_pair(client,folder,late['deadline_ns'],capture_frame)
            post['post']=pin(after.receipt_path)
            if profile.integrated_network(request['N']):
                from mainline.s22plus_installed_network_h0 import lan
                third=capture_frame(client,folder,'network',lan.SIZE,late['deadline_ns'])
                post['network']=pin(third.receipt_path)
            elif profile.base1_exchange(request['N']):
                from mainline.s22plus_installed_network_h0 import base1_wire
                third=capture_frame(client,folder,'network',base1_wire.READY,late['deadline_ns'])
                post['network']=pin(third.receipt_path)
        else:
            result=capture_frame(client,folder,'link',wire.result_size(report_version_for(request['N'])),late['deadline_ns'])
        publish(folder/'link-complete.json',dict(permit=pin(folder/'permit-sent.json'),response=pin(result.receipt_path),finished_ns=clock(),**post))
        if profile.service_exchange(request['N']):
            from mainline.s22plus_service_reconnect_h0 import m2_host
            rederive_link(adapter,request,include_lan_outcome=False)
            ctx = m2_context(adapter,request,permit_intent(adapter,request),manifest)
            if profile.wifi_ten(request['N']):
                from mainline.s22plus_wifi_ten_minute_h0 import collector
                collector.exchange(client,folder,*ctx,guard,
                        before_finish=lambda: checked_endpoint('before-wifi_ten-finish',late['deadline_ns']))
            elif profile.m3_v1(request['N']):
                from mainline.s22plus_m3_short_h0 import m3_host
                m3_host.exchange(client,folder,*ctx,guard,
                        before_finish=lambda: checked_endpoint('before-m3-finish',late['deadline_ns']))
            else:
                m2_host.original_stream(client,folder,*ctx,guard,
                        before_finish=lambda: checked_endpoint('before-m2-finish',late['deadline_ns']))
        elif profile.integrated_network(request['N']):
            from s22plus_installed_lan_observation_v1 import observe as observe_lan
            initial=rederive_link(adapter,request,include_lan_outcome=False)
            observe_lan(folder,initial['result'],manifest,late['deadline_ns'],guard)
        elif profile.base1_exchange(request['N']):
            import s22plus_mainline_base_v1 as owner
            codec=owner.base1_wire
            initial=rederive_link(adapter,request,include_lan_outcome=False)
            ready=bytes_for(folder,'network',codec.READY)
            cutoff,receipt_limit=base1_limits(folder,late['deadline_ns'],initial['witness']['uptime_ms'])
            receipts=owner.observe_attempts(folder,initial['result'],ready,manifest,found,cutoff,receipt_limit,guard)
            finish=codec.finish_frame(ready,receipts,key,identity)
            owner.observe_finish(client,folder,finish,receipt_limit,capture_frame,
                                 lambda: checked_endpoint('before-base1-finish',receipt_limit))
        link=rederive_link(adapter,request)
        require(wire.return_allowed(link['result']),'ML030 hardware result stops normal control')
        return bytes.fromhex(link['result']['control_nonce']),return_limit(request,folder,link,late['deadline_ns'])
    def before_return(proof,packet):
        link=rederive_link(adapter,request);require(link['base']['proof']==proof and wire.return_allowed(link['result']),'ML030 return condition')
        cutoff=return_limit(request,folder,link,late['deadline_ns'])
        guard();now=clock();require(now<cutoff,'ML030 return intent expired')
        grant=read(verify(request['grant']))
        value=dict(operation=pin(adapter.directory/'operation.json'),link=link,control=packet,requested_ns=now,
                   deadline_ns=min(grant['deadline_ns'],now+600_000_000_000),observation_deadline_ns=cutoff,host_boot=host_boot())
        receipt=publish(folder/'control-intent.json',value)
        journal=Journal(adapter.directory/'journal')
        require(not any(row['event']==RETURN_EVENT for row in journal.rows()),'ML030 return already consumed')
        journal.append(RETURN_EVENT,step=profile.SELECTION,intent=receipt)
        return_intent(adapter,request)
        guard();require(clock()<cutoff,'ML030 final return guard expired')
    download.capture_connection(folder,manifest,found,deadline_ns=window['deadline_ns'],guard=socket_guard,
                                before_control=before_return,after_base=after_base)
    value=rederive_return(adapter,request);publish(folder/'result.json',value)
    return value
