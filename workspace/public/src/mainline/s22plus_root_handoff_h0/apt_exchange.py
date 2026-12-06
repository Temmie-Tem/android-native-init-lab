"""One volatile protocol session and immutable on-disk phase receipts for an original owner."""
import hashlib,hmac,ipaddress,os,socket,time
from . import apt_wire as wire
from .apt_http import get_once,verify_response
def transact(sock,folder,plan,key,task,identity,m4_digest,initial,initial_tree,deb,guard,boottime_end,can_reboot,record,expected_after,*,staged=False,stage8_terminal=False,cold=None,cold_progress=False,tree_paths=None):
    wire.need(tree_paths is None or cold_progress,"cold stages required")
    wire.need(not cold_progress or (cold is not None and staged), "cold stages require a read-only boot")
    # record(name, value) is an exclusive durable publish; no prior state is reset here.
    token=os.urandom(32) if cold is None else cold[0];expected=wire.content(token);app=hashlib.sha256(expected).digest()
    target_tree=expected_after(expected)
    seen_challenges=set();boot_a=b'';post_block=initial;post_tree=initial_tree
    def get(stage,verb):
        guard();remaining=boottime_end-time.clock_gettime(time.CLOCK_BOOTTIME)
        if remaining<=0:raise TimeoutError('owner observation window elapsed')
        sock.settimeout(remaining)
        raw,sender=sock.recvfrom(wire.LIMIT+1)
        now=time.clock_gettime(time.CLOCK_BOOTTIME)
        wire.need(now<boottime_end,'late packet')
        record(stage+'-received',dict(raw=raw.hex(),at=now,source=sender[0],port=sender[1]))
        v,boot,ch,t,body=wire.request(key,raw,stage8_terminal=stage8_terminal and stage=='a-package-downloaded',
            tree_terminal=tree_paths is not None and stage=='b-tree-verified')
        ip=ipaddress.IPv4Address(sender[0]);host=ipaddress.IPv4Interface(plan['host'])
        wire.need(v==verb and ch not in seen_challenges and ip in host.network and ip not in (host.ip,host.network.network_address,host.network.broadcast_address),'wrong event, address or challenge')
        wire.need(t==(wire.ALL_ZERO if verb==wire.HELLO else task),'wrong task')
        seen_challenges.add(ch);return raw,sender,boot,body
    def send(stage,raw,sender,body,check_at_send=None):
        answer=wire.reply(key,raw,body)
        record(stage+'-send-intent',dict(sha256=hashlib.sha256(raw).hexdigest(),response=answer.hex(),peer=sender[0],port=sender[1],at=time.clock_gettime(time.CLOCK_BOOTTIME)))
        guard()
        if check_at_send is not None:check_at_send()
        wire.need(time.clock_gettime(time.CLOCK_BOOTTIME)<boottime_end,'expired send')
        wire.need(sock.sendto(answer,sender)==len(answer),'short datagram')
    if cold is not None:
        post_block,post_tree,boot_a=cold[1],target_tree,cold[2]
    for phase in ((b'A',b'B') if cold is None else (b'B',)):
        prefix=phase.decode().lower()+'-'
        raw,sender,boot,body=get(prefix+'hello',wire.HELLO)
        ms,=wire.HELLO_BODY.unpack(body);wire.need(0<ms<420000,'late arrival')
        if phase==b'A':boot_a=boot
        else:wire.need(boot!=boot_a,'B retained boot A identity')
        station=sender[0]
        send(prefix+'hello',raw,sender,wire.JOIN.pack(phase,int(time.time()),task,token,post_block,post_tree))
        def current(stage,verb):
            raw,addr,who,payload=get(prefix+stage,verb)
            wire.need(who==boot and addr[0]==station,'foreign boot or lease');return raw,addr,payload
        def progress(name,ordinal,earliest,before):
            pkt,addr,body=current(name,wire.PROGRESS)
            stamp=wire.install_progress(body,ordinal,token,earliest,before,stage8_terminal=stage8_terminal,tree_paths=tree_paths)
            send(prefix+name,pkt,addr,bytes([ordinal]))
            return stamp
        if staged and (phase==b'A' or cold_progress):
            from .apt_stages import STAGES
            count = 4 if phase==b'B' else 9
            for ordinal,name in enumerate(STAGES[:count],1):
                ms=progress(name,ordinal,ms,555000)
        raw,addr,body=current('admit',wire.ADMIT)
        limit=wire.admissible(body,phase,identity,post_block,m4_digest,post_tree,deb)
        ready_ms=wire.ADMISSION.unpack(body)[1]
        # This durable intent is the only permit; loss of the reply cannot reissue it.
        if staged:wire.need(ms<=ready_ms,'admission predates prior guest stage')
        if phase==b'A':can_reboot(180)
        send(prefix+'admit',raw,addr,wire.PERMIT.pack(phase,limit),(lambda:can_reboot(180)) if phase==b'A' else None)
        if staged and phase==b'A':
            ready_ms=progress('write-permit-accepted',10,ready_ms,limit)
        if phase==b'B':
            raw,addr,body=current('http',wire.HTTP)
            ms,tree,actual,uid,gid,ino=wire.WEB.unpack(body)
            wire.need(ready_ms<=ms<510000 and tree==post_tree and actual==app and uid==gid==33 and ino==plan['init_inode'],'application identity')
            if staged:ready_ms=ms
            record('http-get-intent',dict(boot=boot.hex(),lease=station,sha256=app.hex()))
            response=get_once(plan,station,expected,min(boottime_end,time.clock_gettime(time.CLOCK_BOOTTIME)+12),guard,lambda v:record('http-response',v))
            http=verify_response(response,expected)
            send(prefix+'http',raw,addr,b'S')
        raw,addr,body=current('release',wire.RELEASE)
        block,tree=wire.released(body,phase,identity,post_block,app,post_tree,ready_ms,limit,before_ms=540000 if staged else 550000)
        if phase==b'A':
            wire.need(tree==target_tree,'installed tree differs from approved package delta')
            can_reboot(0);post_block,post_tree=block,tree
        send(prefix+'release',raw,addr,b'N' if phase==b'A' else b'D',(lambda:can_reboot(0)) if phase==b'A' else None)
    return wire.service_result(http,boot_a,boot,post_tree,post_block,cold,cold_progress)
