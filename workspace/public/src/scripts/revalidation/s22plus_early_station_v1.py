"""FYG8 attended station trace. Fixed NCM observation. Only BV21 answers one LAN route request."""
from contextlib import suppress
from _thread import start_new_thread
from threading import Event
import hashlib
import hmac
import ipaddress
import os
from pathlib import Path
import secrets
import socket
import uuid

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from s22plus_native_records_v3 import clock, host_boot, read, require, verify, pin, publish, sync_dir
from s22plus_mainline_backup_v1 import tls_context
from mainline.s22plus_native_data_backup_h0.receive_tls import verify_route_signature, admit_route

NS=10**9
ORDER=b'+0A1B2C3D4E5F6Gwrapdolights'
MODULES=('rfkill','cfg80211','brcmutil','brcmfmac','brcmfmac-wcc','g0q_wlan_gate','phy-qcom-qmp-pcie')
STAGES=['authorized']+[m+'-'+phase for m in MODULES for phase in ('start','loaded')]+[
    'interface-start','interface-configured','association-start','associated','dhcp-start','lease-hook','lease-valid',
    'address-readback','gateway-start','gateway-and-ap-confirmed','request-start','send-accepted']
STATUS='AUTHENTICATED_STATION_TRACE'
PORT=47649
LAN_PORT=48479
ARMED_STUDY='BV2-ARMED-FINISH-30M'
SERVER5_STUDY='BV2-SERVER5-6H'


def server5(value, window=None):
    if value.get('study')!=SERVER5_STUDY:
        return False
    require(value.get('variant')=='BV21' and type(value.get('duration')) is int
            and value['duration']==21600, 'wrong server5 study')
    if window is not None:
        require(window.get('study')==SERVER5_STUDY and type(window.get('duration')) is int
                and window['duration']==21600, 'wrong server5 window')
    return True

def digest(b):
    return hashlib.sha256(b).digest()

def exact(stream,n):
    buf=bytearray()
    while len(buf)<n:
        chunk=stream.recv(n-len(buf))
        require(chunk,'short early trace')
        buf.extend(chunk)
    return bytes(buf)

def early_mux(record):
    """Check the BV2 early gate after the shared signed route decoder."""
    from mainline.s22plus_canary_h0.max77705_route_record import OPEN, COM_USB, PHYSICAL_UIC
    events = record["events"]
    require(record["adapter"]=="ok" and record["initial_uic_valid"] and events
            and events[0]["kind"]=="begin" and events[0]["ctrl1_status"]=="ok"
            and not events[0]["uic"] & PHYSICAL_UIC, "missing early CONTROL1 read")
    first = events[0]["ctrl1"]
    pre = [e for e in events if e["kind"]=="prewrite"]
    writes = record["route_writes"]
    if first == COM_USB:
        require(not pre and not record["dwell_start_ms"], "retained mux entered write path")
    else:
        require(first==OPEN and len(pre)==1 and pre[0]["ctrl1_status"]=="ok"
                and pre[0]["ctrl1"]==record["prewrite_ctrl1"]
                and not pre[0]["uic"] & PHYSICAL_UIC and pre[0]["udc"]=="not attached"
                and 0<record["dwell_start_ms"]<=pre[0]["t_ms"]-3000,
                "invalid early mux dwell or pre-read")
    if writes:
        require(first==OPEN and writes==1 and record["gate"]=="written"
                and record["prewrite_ctrl1"]==OPEN, "invalid early mux write")
    else:
        require(record["gate"]=="not-open" and record["prewrite_ctrl1"]==COM_USB,
                "no confirmed COM_USB skip")
    return dict(initial=first, pre_read=record["prewrite_ctrl1"], writes=writes)


def early_receipt(raw):
    """Decode the signed BV2-30M extension without relaxing other route profiles."""
    require(len(raw)==832 and raw[63]==170 and raw[21]==1, 'missing early diagnostic header')
    # Signature verification covers the original bytes. Only the two reserved
    # ranges belong to this extension. Apply the common checks to every other byte.
    common = raw[:26]+bytes(2)+raw[28:56]+bytes(8)+raw[64:]
    record = admit_route(dict(raw=common.hex()))
    gate = early_mux(record)
    mask = raw[22]
    first, required = raw[26:28]
    boot_ms = int.from_bytes(raw[56:60], 'little')
    initial, decision, veto = raw[60:63]
    require(mask < 8 and first == (mask & -mask).bit_length() and
            all(not (mask & (1<<i)) or raw[23+i]==0 for i in range(3)),
            'invalid FSA failure stage or data')
    # BEGIN counters are frozen. The shared total may also include recorded
    # gaps and failed mailbox reads later in the peer polling window.
    # A failed command or strobe can also report 'io' without a failed
    # read. Each gap accounts for one to three failed reads (status
    # short-circuits). In a wrapped event ring only the lower bound survives.
    errors = mask.bit_count()
    events = record['events']
    gaps = sum(e['kind']=='gap' for e in events)
    reads = sum(e['ctrl1_status']=='io' for e in events)
    require(required==0 and initial==0 and veto==int(bool(mask)) and
            0<boot_ms<85000 and errors+gaps<=record['io_errors'] and
            (record['events_total']>len(events) or record['io_errors']<=errors+3*gaps+reads),
            'inconsistent early error evidence')
    if gate['initial']==0x3f:
        for event in events[1:]:
            require(event['udc']=='not attached' and event['kind'] in ('udc','periodic','prewrite'),
                    'lost coverage before early mux decision')
            if event['kind']=='prewrite':
                break
    expected = 3 if gate['writes'] else (1 if gate['initial']==9 else 2)
    require(decision==expected, 'inconsistent early mux decision')
    return dict(**gate, first_stage=('none','fsa00','fsa04','fsa05')[first], boot_ms=boot_ms,
                required_errors=required, initial_status=events[0]['ctrl1_status'],
                decision=('return','skip-initial','skip-fresh','write')[decision],
                old_aggregate_veto=bool(veto), fsa_mask=mask, io_errors=record['io_errors'])


def check_route_boot(folder,value,bound,boot,virtual,receipt):
    permit=read(folder/'route-consumed.json')
    packet=bytes.fromhex(permit['raw'])
    require(permit['boot']==boot==route_request(packet,value) and permit['owner']==bound and
            permit['virtual'] is virtual, 'USB boot differs from route permission')
    if receipt is not None:
        require(receipt['boot_ms']+1000<=int.from_bytes(packet[56:64],'big'),
                'diagnostic outside permitted boot')


def hello_info(value,cert,nonce,hello,*,virtual=False,evidence=None):
    from cryptography.exceptions import InvalidSignature
    peer=cert.fingerprint(hashes.SHA256())
    task=verify(value['binding']).read_bytes()
    require(len(task)==32 and len(nonce)==32 and any(nonce) and
            973<len(hello)<=1053 and len(hello)==973+hello[972] and
            hello[:72]==b'STAHEL01'+task+nonce and any(hello[72:104]),'station hello')
    boot=hello[104:140].decode('ascii')
    require(boot==str(uuid.UUID(boot)),'station boot')
    route=dict(raw=hello[140:972].hex(),signature=hello[973:].hex(),boot_id=boot,
               nonce=nonce.hex(),peer=peer.hex())
    try:verify_route_signature(cert,route)
    except InvalidSignature as exc:raise ValueError('route signature') from exc
    # Charge and soak builds can carry the same signed early-route extension.
    if value.get('variant')=='BV21' and (value.get('study')=='BV2-30M' or hello[140+63]==170):
        receipt=early_receipt(hello[140:972])
        if evidence is not None:
            evidence['early_mux']=receipt
    elif virtual:
        require(hello[140:972]==b'\2\0\0\0\1'+bytes(827),'unexpected VM device')
    else:
        record=admit_route(route)
        if value.get("variant")=="BV21":
            early_mux(record)
    return boot,digest(hello)

def stage(cert,chain,i,prior,body,sig):
    from cryptography.exceptions import InvalidSignature
    require(i<len(ORDER) and len(body)==42 and body[0]==i+1 and
            body[1] in (ORDER[i],33) and 0<len(sig)<=80,'stage order')
    stamp=int.from_bytes(body[2:10],'big')
    require(prior<=stamp<150000 and any(body[10:])==(body[1]==ord('s')),'station fields')
    message=b'S22-STATION-EVENT-v1'+chain+body
    try:cert.public_key().verify(sig,message,ec.ECDSA(hashes.SHA256()))
    except InvalidSignature as exc:raise ValueError('stage signature') from exc
    return digest(message),stamp

def check_packet(value,boot,raw,source,expected):
    key=verify(value['wifi_key']).read_bytes()
    plan=value['lan_plan']
    net=ipaddress.IPv4Interface(plan['host'])
    addr=ipaddress.IPv4Address(source)
    require(addr in net.network and addr not in (net.ip,net.network.network_address,net.network.broadcast_address)
            and len(raw)==164 and digest(raw)==expected and raw[:9]==b'S22APTQ1\5' and
            raw[9:25]==uuid.UUID(boot).bytes and any(raw[25:57]) and
            raw[57:89]==verify(value['binding']).read_bytes() and raw[89:92]==bytes([0,41,1])
            and 0<int.from_bytes(raw[92:100],'big')<150000 and raw[100:132]==digest(b'FYG8-STATION-1')
            and hmac.compare_digest(hmac.digest(key,raw[:132],'sha256'),raw[132:]),'unbound station packet')

def receiver(plan):
    name=plan['interface']
    require(socket.if_nametoindex(name)==plan['ifindex'],'LAN adapter changed')
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,name.encode()+b'\0')
        s.bind((str(ipaddress.IPv4Interface(plan['host']).ip),LAN_PORT))
        return s
    except BaseException:
        s.close()
        raise

def listen(s,value,boot,expected,guard,folder):
    until=clock()+2*NS
    for _ in range(32):
        guard()
        left=until-clock()
        if left<=0:break
        s.settimeout(left/NS)
        try:raw,(source,port)=s.recvfrom(165)
        except TimeoutError:break
        at=clock()
        if len(raw)!=164 or digest(raw)!=expected:continue
        check_packet(value,boot,raw,source,expected)
        require(socket.if_nametoindex(value['lan_plan']['interface'])==value['lan_plan']['ifindex'],
                'LAN changed at receipt')
        publish(folder/'received.json',dict(source=source,port=port,packet=raw.hex(),at=at))
        break

def exchange(tls,udp,cert,value,folder,guard,bound,*,virtual=False):
    require(tls.version()=='TLSv1.3' and not tls.session_reused and
            digest(tls.getpeercert(True))==cert.fingerprint(hashes.SHA256()),'unverified USB')
    nonce=secrets.token_bytes(32)
    guard()
    tls.sendall(b'STAREQ01'+nonce)
    prefix=exact(tls,973)
    hello=prefix+exact(tls,prefix[-1])
    extra={}
    boot,chain=hello_info(value,cert,nonce,hello,virtual=virtual,evidence=extra)
    if value.get("variant")=="BV21":
        check_route_boot(folder,value,bound,boot,virtual,extra.get('early_mux'))
    guard()
    permit=dict(boot=boot,context=chain.hex(),nonce=nonce.hex(),hello=hello.hex(),
                at=clock(),owner=bound,virtual=virtual)
    publish(folder/'consumed.json',permit)
    guard()
    tls.sendall(b'STAGO001'+chain)
    prior=0
    for i in range(len(ORDER)):
        tls.settimeout(52)
        b=exact(tls,42)
        sig=exact(tls,exact(tls,1)[0])
        chain,prior=stage(cert,chain,i,prior,b,sig)
        guard()
        publish(folder/f'event-{i:02}.json',dict(body=b.hex(),signature=sig.hex(),at=clock()))
        guard()
        tls.sendall(chain)
        if b[1]==ord('s'):
            listen(udp,value,boot,b[10:],guard,folder)
            break
        if b[1]==33:break
    publish(folder/'finished.json',dict(chain=chain.hex(),at=clock()))

def decode(folder,value,bound,*,virtual=False):
    _,cert=tls_context(value)
    p=read(folder/'consumed.json')
    extra={}
    boot,chain=hello_info(value,cert,bytes.fromhex(p['nonce']),bytes.fromhex(p['hello']),
                          virtual=virtual,evidence=extra)
    if 'early_mux' in extra:
        check_route_boot(folder,value,bound,boot,virtual,extra.get('early_mux'))
    require(p['context']==chain.hex() and boot==p['boot'] and p['owner']==bound and
            p['virtual'] is virtual and bound['from_ns']<=p['at']<bound['end_ns'],'wrong study context')
    last=p['at']
    prior=0
    rows=[]
    files=sorted(folder.glob('event-*.json'))
    require(0<len(files)<=len(ORDER),'empty or excessive station trace')
    for i,f in enumerate(files):
        row=read(f)
        b=bytes.fromhex(row['body'])
        chain,prior=stage(cert,chain,i,prior,b,bytes.fromhex(row['signature']))
        require(f.name==f'event-{i:02}.json' and last<=row['at']<bound['end_ns'] and
                (b[1]!=33 or i==len(files)-1),'bad trace extent')
        last=row['at']
        rows.append(dict(stage=STAGES[i] if b[1]!=33 else 'stopped',ms=prior,ref=pin(f)))
    sent=b[1]==ord('s')
    require(sent or b[1]==33,'no terminal event')
    received=folder/'received.json'
    endpoint=None
    if received.exists():
        r=read(received)
        require(sent and last<=r['at']<bound['end_ns'] and 0<r['port']<65536,'unexpected LAN receipt')
        check_packet(value,boot,bytes.fromhex(r['packet']),r['source'],b[10:])
        last=r['at']
        endpoint=pin(received)
    done=read(folder/'finished.json')
    require(done['chain']==chain.hex() and last<=done['at']<bound['end_ns'],'incorrect final chain')
    if value.get('variant')=='BV21':
        # These stage times attest the completed pre-route bootstrap in
        # order after TLS authentication, not the original acquisition time.
        for row in rows[1:ORDER.index(b't')]:
            if row['stage']!='stopped':
                row['stage']='confirmed-'+row['stage']
    return dict(**extra,status=STATUS,boot=boot,events=rows,send_accepted=sent,packet_received=endpoint,
                consumed=pin(folder/'consumed.json'),finished=pin(folder/'finished.json'),
                next_unconfirmed=None if sent else STAGES[i],virtual=virtual)

def owner(adapter,request,value):
    from mainline.s22plus_root_handoff_h0 import apt_release_owner
    grant,b=apt_release_owner.binding(adapter,request,value)
    require(grant['recovery_mode']=='attended' and grant['operation_budget']==1 and
            request['N']['ap']==value['ap'] and value['variant'] in ('STA1','SK02','BV21'),'not the station owner')
    if value.get('acm') is True:
        from s22plus_v2_attended_registry import BV2_ACM_SEAL, BV2_SCHEMA, BV2_ID, BV2_SECONDS
        require(value['variant']=='BV21' and request['N']['schema']==BV2_SCHEMA and
                value['study']==BV2_ID and value['duration']==BV2_SECONDS and
                request['N']['qualification']['sha256']==BV2_ACM_SEAL, 'wrong ACM delivery')
        b=dict(b,diagnostic_end_ns=b['end_ns'])
    return dict(b,end_ns=min(b['end_ns'],b['from_ns']+240*NS))


def load_acm():
    # Import only the reviewed observer, never an ambient module named collect.
    import importlib.util
    from s22plus_v2_attended_registry import ACM_COLLECTOR, ROOT
    spec=importlib.util.spec_from_file_location('bv2_acm_collect', ROOT/ACM_COLLECTOR)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def acm_worker(folder, value, bound, topology, stop):
    # All optional imports, discovery and evidence I/O stay off the owner.
    try:
        module=load_acm()
        if not stop.is_set() and clock()<bound['diagnostic_end_ns']:
            module.diagnostic(folder/'acm', topology.removeprefix('usb:'),
                              value['network']['serial'], bound['diagnostic_end_ns']/NS, stop)
    except Exception as exc:
        with suppress(Exception):
            publish(folder/'acm-error.json',dict(error=type(exc).__name__))


def start_acm(folder, value, bound, topology):
    stop=Event()
    # No startup handshake, join, or synchronous error log on this path.
    start_new_thread(acm_worker,(folder,value,bound,topology,stop))
    return stop.set


def collect(adapter,request,value,root,guard):
    bound=owner(adapter,request,value)
    collect_bound(adapter,request,value,root,guard,bound)
    return proof(adapter,request,value,root)


def collect_bound(adapter,request,value,root,guard,bound,*,window=None):
    """Shared wire path. A lean window has its own ACM worker and absolute end."""
    import s22plus_mainline_access_v1 as access
    from mainline.s22plus_root_handoff_h0 import m4_collect
    folder=root/'station'
    folder.mkdir(mode=0o700)
    plan=adapter.configuration(request)['mainline_access']
    net=folder/'network'
    net.mkdir(mode=0o700)
    manifest=dict(candidate_id=value['ap']['sha256'],network=value['network'],port=PORT)
    ctx,cert=tls_context(value)
    def live():
        guard()
        if value['variant']=='BV21':
            stop=folder/'STOP'
            require(not stop.exists() and not stop.is_symlink(),'local BV21 stop requested')
        require(bound['host_boot']==host_boot() and clock()<bound['end_ns'],'expired observation')
    arrival=min(bound['from_ns']+145*NS,bound['end_ns'])
    finish_acm=None
    with receiver(value['lan_plan']) as udp:
        try:
            # The matched diagnostic is independent of WLAN. Start discovery
            # before the departure grace period, never join or await it.
            if window is None and value['variant']=='BV21' and value.get('acm') is True:
                live()
                with suppress(Exception):
                    finish_acm=start_acm(folder,value,bound,access.target.lane.CANDIDATE_TOPOLOGY)
            # Let the outgoing Download generation depart. The guest cannot
            # start its independent NCM probe until guest time +32 seconds.
            import time
            while clock()<bound['from_ns']+10*NS:
                live()
                time.sleep(.2)
            if value['variant']=='BV21':
                if window is None:
                    consume_route(udp,value,folder,live,bound)
                else:
                    consume_route(udp,value,folder,live,bound,window=window)
            found=m4_collect.wait_endpoint(net,manifest,arrival,live)
            found=access.configure(plan,manifest,found,net,live,deadline_ns=arrival)
            def check(label):
                live()
                require(access.endpoint(access.capture_endpoint(net,'usb-'+label),manifest)==found,'station USB changed')
            check('before')
            with socket.socket() as s:
                s.settimeout(5)
                s.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,found['interface'].encode()+b'\0')
                s.bind((value['network']['host_ip'],0))
                s.connect((value['network']['device_ip'],PORT))
                with ctx.wrap_socket(s) as tls:
                    check('tls')
                    exchange(tls,udp,cert,value,folder,live,bound)
            if value['variant'] in ('SK02','BV21'):
                import s22plus_soak12h_owner_v1 as soak
                trace=decode(folder,value,bound)
                if value['variant']=='BV21':
                    route=read(folder/'route-consumed.json')
                    require(route['source']==read(verify(trace['packet_received']))['source'],
                            'route peer differs from station')
                    if window is not None:
                        soak.collect_bound(value,folder,guard,found,trace,bound,window,udp)
                        return soak.proof_bound(value,folder,trace,bound,window)
                    soak.collect(adapter,request,value,folder,guard,found,trace,bound,udp=udp)
                else:
                    soak.collect(adapter,request,value,folder,guard,found,trace,bound)
        finally:
            if finish_acm is not None:
                with suppress(Exception):
                    finish_acm()
            access.cleanup(m4_collect._PhaseNetwork(adapter,net),request)

def proof(adapter,request,value,root):
    bound=owner(adapter,request,value)
    trace=decode(root/'station',value,bound)
    if value['variant'] in ('SK02','BV21'):
        import s22plus_soak12h_owner_v1 as soak
        return soak.proof(adapter,request,value,root/'station',trace,bound)
    return trace


def route_request(raw,value):
    require(len(raw)==96 and raw[:8]==b'BV2ROUTE' and any(raw[44:56]) and
            0<int.from_bytes(raw[56:64],'big')<85000 and
            hmac.compare_digest(raw[64:],hmac.digest(verify(value['wifi_key']).read_bytes(),
                                                     raw[:64],'sha256')), 'BV21 route request')
    boot=raw[8:44].decode('ascii')
    require(str(uuid.UUID(boot))==boot, 'BV21 route boot')
    return boot


def consume_route(udp,value,folder,guard,bound,*,virtual=False,window=None):
    """One-shot network permission. No second answer, including after a reset."""
    guard()
    until=min(bound['end_ns'],bound['from_ns']+128*NS)
    if not virtual:
        from s22plus_v2_attended_registry import BV2_ID, BV2_SECONDS
        expected = (BV2_ID, BV2_SECONDS) if window is None else (window['study'], window['duration'])
        require(value['variant']=='BV21' and (value['study'], value['duration']) == expected,
                'route permission is BV21 only')
    require(bound['from_ns']<=clock()<until,'outside route window')
    udp.settimeout(max(0,(until-clock())/NS))
    raw,peer=udp.recvfrom(97)
    boot=route_request(raw,value)
    if not virtual:
        require(int.from_bytes(raw[56:64],'big')>=32000, 'premature board route')
        plan=value['lan_plan']
        net=ipaddress.IPv4Interface(plan['host'])
        addr=ipaddress.IPv4Address(peer[0])
        require(addr in net.network and addr not in (net.ip,net.network.network_address,net.network.broadcast_address)
                and socket.if_nametoindex(plan['interface'])==plan['ifindex'], 'BV21 route peer')
    guard()
    publish(folder/'route-consumed.json',dict(raw=raw.hex(),boot=boot,owner=bound,source=peer[0],
                                               at=clock(),virtual=virtual))
    # publish fsyncs both the file and its containing directory. Persist
    # the new station directory entry in the observation root as well.
    sync_dir(folder.parent)
    reply=hmac.digest(verify(value['wifi_key']).read_bytes(),b'BV2ALLOW'+raw[8:64],'sha256')
    guard()
    require(clock()<until, 'late BV21 route decision')
    require(udp.sendto(reply,peer)==len(reply),'short BV21 route permission')
    return boot


def verify_shutdown(value,folder,bound,station,*,virtual=False,window=None):
    six=server5(value,window)
    armed=six or value.get('study')==ARMED_STUDY
    if armed:
        require(value['variant']=='BV21' and (virtual or
                (window is not None and (six or value['duration']==1800))), 'unexpected armed finish')
    label, length=(b'BV2ARMED',116) if armed else (b'BV2CLOSE',108)
    permit=read(folder/'route-consumed.json')
    raw=bytes.fromhex(permit['raw'])
    note=read(folder/'shutdown.json')
    payload=bytes.fromhex(note['raw'])
    require(route_request(raw,value)==permit['boot']==station['boot'] and
            permit['owner']==bound and permit['virtual'] is virtual and
            bound['from_ns']<=permit['at']<=read(verify(station['consumed']))['at']<note['at']
            and permit['source']==note['source'] and
            (virtual or permit['source']==read(verify(station['packet_received']))['source']) and
            len(payload)==length and payload[:64]==label+raw[8:64] and
            hmac.compare_digest(payload[-32:],hmac.digest(verify(value['wifi_key']).read_bytes(),
                                                          payload[:-32],'sha256')), 'BV21 shutdown proof')
    ms=int.from_bytes(payload[64:72],'big')
    kicks=int.from_bytes(payload[72:76],'big')
    if virtual:
        require(60000<=ms<43349000 and 0<kicks<=8700, 'VM shutdown limits')
    else:
        from s22plus_v2_attended_registry import BV2_SECONDS, BV2_ID
        study, seconds = (BV2_ID, BV2_SECONDS) if window is None else (window['study'], window['duration'])
        require(value['study']==study and value['duration']==seconds and
                seconds*1000+60000<=ms<(seconds+149)*1000 and
                0<kicks<=seconds//5+60, 'shutdown limits')
    result=dict(disabled=not armed,ms=ms,kicks=kicks,route=pin(folder/'route-consumed.json'),
                shutdown=pin(folder/'shutdown.json'))
    if armed:
        last=int.from_bytes(payload[76:84],'big')
        require(60000<=last<=ms<last+15000, 'stale armed finish')
        result.update(armed=True,last_feed_ms=last)
    return result
