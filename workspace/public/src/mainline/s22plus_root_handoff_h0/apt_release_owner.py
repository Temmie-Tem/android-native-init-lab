"""Installed APT observation on the exact operator LAN and the original attended grant."""
import hashlib,ipaddress,json,socket,struct,time
from pathlib import Path
from s22plus_native_records_v3 import clock,host_boot,publish,read,pin,verify,require
from s22plus_native_session_v3 import Step
from mainline.s22plus_root_handoff_h0.m4_collect import check_budget,ANDROID_RESERVE,DOWNLOAD_OBSERVATION
from . import apt_wire as wire,apt_exchange as term,apt_tree
from .apt_http import verify_response

NS=10**9
def checked_socket(plan):
    require(socket.if_nametoindex(plan['interface'])==plan['ifindex'],'APT WLAN peer link changed')
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,plan['interface'].encode()+bytes(1))
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_DONTROUTE,1)
        sock.bind((str(ipaddress.IPv4Interface(plan['host']).ip),48472))
        return sock
    except BaseException:
        sock.close()
        raise

def binding(adapter,request,value):
    grant=read(verify(request['grant']))
    launch=adapter.recover_transfer_result(Step('install-native-first','transfer','N'),request)['launch']
    launchtime=read(verify(launch))['boottime_ns']
    require(grant['task']==request['task'] and read(verify(request['task']))['N']==request['N'],'APT owner task differs')
    cap=grant['deadline_ns']-ANDROID_RESERVE-DOWNLOAD_OBSERVATION
    return grant,dict(operation=pin(adapter.directory/'operation.json'),task=request['task'],grant=request['grant'],launch=launch,
                      host_boot=grant['host_boot'],from_ns=launchtime,end_ns=cap)

def artifacts(value):
    base=read(verify(value['baseline'],maximum=8<<20));rules=read(verify(value['rules'],maximum=2<<20))
    config=verify(value['web_config']).read_bytes()
    peer=verify(value['control_key']).read_bytes()
    require(len(peer)==32 and value['control_port']==48472,'invalid APT credential or fixed endpoint')
    return (peer,dict(identity=bytes.fromhex(value['media']['identity']),m4_digest=bytes.fromhex(value['m4_digest']),
                initial=bytes.fromhex(value['media']['initial']),initial_tree=apt_tree.tree_hash(base),deb=bytes.fromhex(value['package_sha256'])),
            lambda body:apt_tree.post_tree(base,rules,body,config))
def cold_binding(value):
    ref=read(verify(value['cold_service_input']))
    token=bytes.fromhex(ref['token'])
    block=bytes.fromhex(ref['block'])
    require(len(token)==len(block)==32 and block!=wire.ALL_ZERO and
            hashlib.sha256(wire.content(token)).hexdigest()==ref['sha256'],'wrong installed file reference')
    boot=bytes.fromhex(ref['previous_boot'])
    require(len(boot)==16 and boot!=bytes(16) and
            artifacts(value)[2](wire.content(token)).hex()==ref['tree'],'wrong prior boot or installed tree')
    return token,block,boot

def tree_paths(value):
    if value.get('cold_tree_verdict') is not True:return None
    base=read(verify(value['baseline'],maximum=8<<20))
    rules=read(verify(value['rules'],maximum=2<<20))
    paths=sorted(p for p in base.keys()|rules.keys() if p not in rules or rules[p]['expected'] is not None)
    require(0<len(paths)<=65535,'invalid installed reference row count')
    return paths

def collect(adapter,request,value,folder,guard,*,staged=False,stage8_terminal=False,cold=None):
    grant,bound=binding(adapter,request,value)
    plan=dict(value['lan_plan'],init_inode=value['init_inode']);key,fields,post=artifacts(value)
    out=folder/'apt';out.mkdir(mode=0o700)
    def live():
        guard()
        require(host_boot()==bound['host_boot'] and bound['from_ns']<=clock()<bound['end_ns'] and
                socket.if_nametoindex(plan['interface'])==plan['ifindex'],'APT owner expired or link changed')
    def reserve(extra):
        live()
        check_budget(grant['deadline_ns'],'reboot',clock()+extra*NS)
    live();publish(out/'start.json',dict(bound,started_ns=clock()))
    with checked_socket(plan) as sock:
        result=term.transact(sock,out,plan,key,bytes.fromhex(request['task']['sha256']),**fields,
            guard=live,boottime_end=bound['end_ns']/NS,can_reboot=reserve,record=lambda name,v:publish(out/(name+'.json'),v),
            expected_after=post, staged=staged, stage8_terminal=stage8_terminal,cold=cold,
            cold_progress=value.get("cold_service_progress") is True,tree_paths=tree_paths(value))
    require(result==rederive(adapter,request,value,folder,staged=staged,stage8_terminal=stage8_terminal,cold=cold),'live and retained APT evidence differ')
    return result

def verify_recorded(out,plan,key,task,fields,post,start,grant_end,*,staged=False,milestones=None,stage8_terminal=False,cold=None,cold_progress=False,tree_paths=None):
    require(tree_paths is None or cold_progress,"cold stages required")
    require(not cold_progress or (cold is not None and staged), "cold stages require a read-only boot")
    if milestones is None:milestones=[]
    seen=set();last=start['started_ns']/NS
    ip=ipaddress.IPv4Interface(plan['host'])
    block=fields['initial'];tree=fields['initial_tree'];token=None;boot_a=None;http=None
    def read_request(stage,verb):
        nonlocal last
        row=read(out/(stage+'-received.json'))
        raw=bytes.fromhex(row['raw']);v,boot,nonce,who,data=wire.request(key,raw,stage8_terminal=stage8_terminal and stage=='a-package-downloaded',
            tree_terminal=tree_paths is not None and stage=='b-tree-verified')
        station=ipaddress.IPv4Address(row['source'])
        require(v==verb and nonce not in seen and who==(bytes(32) if verb==wire.HELLO else task) and
                station in ip.network and station not in (ip.ip,ip.network.network_address,ip.network.broadcast_address) and
                0<row['port']<65536 and last<=row['at']<start['end_ns']/NS,'invalid APT request sequence')
        seen.add(nonce);last=row['at'];return row,raw,boot,data
    def answer(stage,request,raw):
        nonlocal last
        record=read(out/(stage+'-send-intent.json'));answer=bytes.fromhex(record['response'])
        require(record['sha256']==hashlib.sha256(raw).hexdigest() and record['peer']==request['source'] and
                record['port']==request['port'] and last<=record['at']<start['end_ns']/NS and len(answer)>=72 and
                wire.reply(key,raw,answer[40:-32])==answer,'invalid APT reply intent')
        last=record['at'];return answer[40:-32]
    if cold is not None:
        token,block,boot_a=cold;body=wire.content(token);app=hashlib.sha256(body).digest();tree=after=post(body)
    for phase in ((b'A',b'B') if cold is None else (b'B',)):
        pre=phase.decode().lower()+'-';row,raw,boot,hello=read_request(pre+'hello',wire.HELLO)
        ms,=wire.HELLO_BODY.unpack(hello);require(0<ms<420000,'late APT boot')
        ph,epoch,bound_task,new_token,join_block,join_tree=wire.JOIN.unpack(answer(pre+'hello',row,raw))
        require((ph,bound_task,join_block,join_tree)==(phase,task,block,tree) and epoch>0,'wrong join binding')
        if phase==b'A':boot_a=boot;token=new_token;body=wire.content(token);app=hashlib.sha256(body).digest();after=post(body)
        else:require(boot!=boot_a and token==new_token,'replayed boot or content')
        station=row['source']
        def current(name,verb):
            record,packet,live,payload=read_request(pre+name,verb)
            require(live==boot and record['source']==station,'wrong boot or station')
            return record,packet,payload
        def progress(name,ordinal,earliest,before):
            row,raw,data=current(name,wire.PROGRESS)
            stamp=wire.install_progress(data,ordinal,token,earliest,before,stage8_terminal=stage8_terminal,tree_paths=tree_paths)
            milestones.append(name)
            require(answer(pre+name,row,raw)==bytes([ordinal]),'wrong stage acknowledgement')
            return stamp
        if staged and (phase==b'A' or cold_progress):
            from .apt_stages import STAGES
            count = 4 if phase==b'B' else 9
            for ordinal,name in enumerate(STAGES[:count],1):
                ms=progress(name,ordinal,ms,555000)
        row,raw,data=current('admit',wire.ADMIT)
        limit=wire.admissible(data,phase,fields['identity'],block,fields['m4_digest'],tree,fields['deb'])
        ready=wire.ADMISSION.unpack(data)[1]
        if staged:require(ms<=ready,'admission predates prior guest stage')
        require(answer(pre+'admit',row,raw)==wire.PERMIT.pack(phase,limit),'write deadline or phase differs')
        if phase==b'A':
            check_budget(grant_end,'reboot',round(last*NS)+180*NS)
            if staged:
                ready=progress('write-permit-accepted',10,ready,limit)
        else:
            row,raw,data=current('http',wire.HTTP);webms,observed,actual,uid,gid,ino=wire.WEB.unpack(data)
            require(ready<=webms<510000 and (observed,actual,uid,gid,ino)==(tree,app,33,33,plan['init_inode']),'HTTP runtime identity')
            if staged:ready=webms
            require(read(out/'http-get-intent.json')==dict(boot=boot.hex(),lease=station,sha256=app.hex()),'HTTP intent differs')
            capture=read(out/'http-response.json')
            require(capture.get('complete') is True,'incomplete HTTP reply')
            http=verify_response(bytes.fromhex(capture['raw']),body)
            milestones.append('rebooted-service-http-verified')
            require(answer(pre+'http',row,raw)==b'S','HTTP confirmation')
        row,raw,data=current('release',wire.RELEASE)
        block,tree=wire.released(data,phase,fields['identity'],block,app,tree,ready,limit,before_ms=540000 if staged else 550000)
        require(tree==after,'invalid released tree')
        milestones.append('installed-state-sealed' if phase==b'A' else 'read-only-service-released')
        require(answer(pre+'release',row,raw)==(b'N' if phase==b'A' else b'D'),'invalid release')
        if phase==b'A':check_budget(grant_end,'reboot',round(last*NS))
    return wire.service_result(http,boot_a,boot,tree,block,cold,cold_progress)
def rederive(adapter,request,value,folder,*,staged=False,prefix=False,stage8_terminal=False,failure=None,cold=None):
    grant,bound=binding(adapter,request,value);out=folder/'apt';start=read(out/'start.json')
    require(start==dict(bound,started_ns=start['started_ns']) and bound['from_ns']<=start['started_ns']<bound['end_ns'],'foreign APT observation')
    key,fields,post=artifacts(value)
    args=(out,dict(value['lan_plan'],init_inode=value['init_inode']),key,bytes.fromhex(request['task']['sha256']),fields,post,start,grant['deadline_ns'])
    if prefix:
        milestones=[]
        try:
            verify_recorded(*args,tree_paths=tree_paths(value),cold_progress=value.get("cold_service_progress") is True,staged=True,milestones=milestones,stage8_terminal=stage8_terminal,cold=cold)
        except (wire.Stage8Failure,wire.TreeFailure) as stopped:
            if failure is not None:
                failure.update(stopped.report)
        except (ValueError,OSError,KeyError,TypeError,struct.error):
            pass
        return milestones
    return verify_recorded(*args,tree_paths=tree_paths(value),cold_progress=value.get("cold_service_progress") is True,staged=staged,stage8_terminal=stage8_terminal,cold=cold)
