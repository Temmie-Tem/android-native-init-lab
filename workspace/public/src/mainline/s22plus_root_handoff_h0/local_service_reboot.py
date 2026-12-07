"""Two locally admitted read-only service boots, one observed normal restart."""
import errno
import hashlib
import ipaddress
import socket
import uuid
from contextlib import nullcontext
from pathlib import Path

import device_action_raw_capture_v1 as raw
import s22plus_installed_lan_observation_v1 as installed
from s22plus_native_records_v3 import clock, host_boot, pin, publish, read, require, verify
from mainline.s22plus_installed_network_h0 import lan
from . import apt_release_owner as owner, apt_wire as wire
from .apt_http import get_once, verify_response
from .m4_collect import check_budget


def ssh_read(folder, plan, keys, station, nonce, boot, body, until, live, *, power_decoder=None, record_transport_failure=False):
    session = dict(station=station,challenge=nonce.hex())
    options = dict(plan,client=str(verify(keys['client'])),known=str(verify(keys['known'])))
    argv = lan.command(session, options)[:-2] + ['-o','HostKeyAlgorithms=ssh-ed25519','lab@'+station,'read-service']
    if live:
        live()
        publish(folder/'ssh-intent.json',dict(argv=argv,boot=boot.hex()))
        try:
            tcp, details = installed.bound_tcp(session,plan,until)
        except OSError as error:
            if not record_transport_failure or (not isinstance(error,TimeoutError) and
                    error.errno not in (errno.ECONNREFUSED,errno.ECONNRESET,errno.ETIMEDOUT)):
                raise
            live()
            failed = dict(station=station,ifindex=plan['ifindex'],boot=boot.hex(),nonce=nonce.hex(),
                          errno=errno.ETIMEDOUT if isinstance(error,TimeoutError) else error.errno,at=clock())
            publish(folder/'ssh-connect-failure.json',failed)
            tcp = None
        if tcp is not None:
            with tcp:
                publish(folder/'ssh-connected.json',details)
                capture,passed = installed.ssh_over_socket(tcp,nonce.hex(),argv,folder,until,live,bounded_proxy=True)
            require(passed,'descriptor handoff failed')
            publish(folder/'ssh-complete.json',dict(capture=pin(capture.receipt_path),finished_ns=clock()))
    require(read(folder/'ssh-intent.json')==dict(argv=argv,boot=boot.hex()),'wrong SSH intent')
    failure=folder/'ssh-connect-failure.json'
    if record_transport_failure and failure.exists():
        event=read(failure)
        at=event['at'];code=event['errno']
        require(event==dict(station=station,ifindex=plan['ifindex'],boot=boot.hex(),nonce=nonce.hex(),errno=code,at=at)
                and type(at) is int and at<until and code in (errno.ECONNREFUSED,errno.ECONNRESET,errno.ETIMEDOUT)
                and not any((folder/q).exists() for q in ('ssh-connected.json','ssh-complete.json','lan-ssh.capture.json')),
                'inconsistent SSH connect failure')
        return None,at,None
    details=read(folder/'ssh-connected.json')
    require(details['peer']==[station,2222] and details['local'][0]==str(ipaddress.IPv4Interface(plan['host']).ip)
            and details['dont_route'] and details['interface']==plan['interface'] and details['ifindex']==plan['ifindex'],'wrong SSH route')
    completion=read(folder/'ssh-complete.json')
    receipt=completion['capture']
    require(verify(receipt).parent==folder,'foreign SSH capture')
    capture=raw.load_handle(verify(receipt))
    raw.require_success(capture)
    prefix=b'1000\n1000\n'+str(uuid.UUID(bytes=boot)).encode()+b'\n'+body
    output=raw.read_stdout(capture,maximum=2048)
    if power_decoder is not None:
        require(output.startswith(prefix),'wrong installed SSH identity or content')
        return keys['host_pub_sha256'],completion['finished_ns'],power_decoder(output[len(prefix):])
    require(output==prefix,'wrong installed SSH identity or content')
    return keys['host_pub_sha256'],completion['finished_ns']


def observe(adapter,request,value,folder,guard=None,*,pc_power=False,ten_minutes=False,power_minutes=None, day=False,watch_rehearsal=False,supply=False,panel_off=False):
    grant,bound=owner.binding(adapter,request,value)
    out=folder/'local-service';plan=value['lan_plan'];net=ipaddress.IPv4Interface(plan['host'])
    key,fields,post=owner.artifacts(value)
    token,block,prior=owner.cold_binding(value)
    expected=wire.content(token);app=hashlib.sha256(expected).digest();tree=post(expected)
    task=bytes.fromhex(request['task']['sha256'])
    def live():
        guard()
        require(host_boot()==bound['host_boot'] and bound['from_ns']<=clock()<bound['end_ns'] and
                socket.if_nametoindex(plan['interface'])==plan['ifindex'],'observation expired or link changed')
    if guard:
        live();out.mkdir(mode=0o700)
        publish(out/'start.json',dict(bound,started_ns=clock()))
    start=read(out/'start.json');last=start['started_ns']
    require(start==dict(bound,started_ns=last) and bound['from_ns']<=last<bound['end_ns'],'foreign observer')
    seen=set();boots=[];rows=[]
    with (owner.checked_socket(plan) if guard else nullcontext(None)) as sock:
        for ordinal,name in enumerate(('first','second')):
            path=out/name
            if guard:path.mkdir(mode=0o700)
            def receive(event,verb):
                nonlocal last
                f=path/(event+'-received.json')
                receive_until=bound['end_ns']
                if day or supply or panel_off:
                    allowance=180 if event=='hello' else (55 if event=='release' else 75)
                    receive_until=min(receive_until,last+allowance*10**9)
                if guard:
                    live()
                    remaining=(receive_until-clock())/1e9
                    require(remaining>0,'observation due time expired')
                    sock.settimeout(remaining)
                    packet,addr=sock.recvfrom(wire.LIMIT+1)
                    publish(f,dict(packet=packet.hex(),station=addr[0],port=addr[1],at=clock()))
                r=read(f);packet=bytes.fromhex(r['packet']);v,b,c,t,data=wire.request(key,packet,day_power=day,watch_rehearsal=watch_rehearsal)
                ip=ipaddress.IPv4Address(r['station'])
                require(last<=r['at']<receive_until and v==verb and c not in seen and
                        t==(wire.ALL_ZERO if verb==wire.HELLO else task) and ip in net.network and
                        ip not in (net.ip,net.network.network_address,net.network.broadcast_address) and
                        0<r['port']<65536,'wrong service observation')
                seen.add(c);last=r['at']
                return r,packet,b,c,data
            def reply(event,r,packet,payload,*,restart=False):
                nonlocal last
                ans=wire.reply(key,packet,payload);f=path/(event+'-send-intent.json')
                if guard:
                    live()
                    if restart:check_budget(grant['deadline_ns'],'reboot',clock())
                    publish(f,dict(at=clock(),response=ans.hex()))
                entry=read(f)
                require(last<=entry['at']<bound['end_ns'] and entry['response']==ans.hex(),'wrong reply')
                if restart:check_budget(grant['deadline_ns'],'reboot',entry['at'])
                last=entry['at']
                if guard:
                    live()
                    if restart:check_budget(grant['deadline_ns'],'reboot',clock())
                    require(sock.sendto(ans,(r['station'],r['port']))==len(ans),'short reply')
            r,pkt,boot,nonce,data=receive('hello',wire.HELLO);ms,=wire.HELLO_BODY.unpack(data)
            require(60000<=ms<420000 and boot not in [prior,*boots],'unexpected boot identity or uptime')
            boots.append(boot);station=r['station']
            if pc_power:
                from . import pc_service_hold
                reply('hello',r,pkt,wire.JOIN.pack(b'B',0,task,token,block,tree))
                if day:
                    from .pc_day_observation import collect
                    return collect(path,receive,reply,live if guard else None,bound['end_ns'],plan,value,
                                   boot,station,tree,block,app,expected,fields['identity'],key,task,rehearsal=watch_rehearsal)
                return pc_service_hold.collect(path,receive,reply,live if guard else None,bound['end_ns'],
                                               plan,value,boot,station,ms,tree,block,app,expected,fields['identity'],ten_minutes=ten_minutes,minutes=power_minutes,supply=supply,panel_off=panel_off)
            intent=dict(boot=boot.hex(),lease=station,sha256=app.hex())
            if guard:
                live();publish(path/'http-get-intent.json',intent)
                get_once(plan,station,expected,min(bound['end_ns'],clock()+12*10**9)/1e9,live,
                         lambda capture:publish(path/'http-response.json',capture))
            require(read(path/'http-get-intent.json')==intent,'wrong HTTP intent')
            capture=read(path/'http-response.json');require(capture['complete'] is True,'incomplete HTTP')
            http=verify_response(bytes.fromhex(capture['raw']),expected)
            host_key,finished=ssh_read(path,plan,value['installed_ssh'],station,nonce,boot,expected,bound['end_ns'],live if guard else None)
            require(last<=finished<bound['end_ns'],'SSH completion outside the observation')
            last=finished
            reply('hello',r,pkt,wire.JOIN.pack(b'B',0,task,token,block,tree))
            r,pkt,current,nonce,data=receive('service',wire.HTTP)
            stamp,root_hash,content,uid,gid,inode=wire.WEB.unpack(data)
            require(current==boot and r['station']==station and ms<=stamp<510000 and
                    (root_hash,content,uid,gid,inode)==(tree,app,33,33,value['init_inode']),'wrong service identity')
            reply('service',r,pkt,b'S')
            r,pkt,current,nonce,data=receive('release',wire.RELEASE)
            require(current==boot and r['station']==station,'wrong release owner')
            wire.released(data,b'B',fields['identity'],block,app,tree,stamp,0,before_ms=540000)
            reply('release',r,pkt,b'N' if ordinal==0 else b'D',restart=ordinal==0)
            rows.append(dict(boot=boot.hex(),http=http,ssh_host_pub_sha256=host_key,ssh_uid=1000))
    return dict(status='AUTHENTICATED_LOCAL_REBOOT_SYSV_HTTP_SSH',boots=rows,http=rows[-1]['http'],
                post_tree=tree.hex(),post_block=block.hex(),write_commands=0,write_blocks=0)
