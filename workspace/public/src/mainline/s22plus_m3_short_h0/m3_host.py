"""M3 original-stream collector and offline verifier. All IO is on the existing owner."""
import hashlib
import hmac
import ipaddress
import struct
import uuid

import device_action_raw_capture_v1 as raw
from mainline.s22plus_service_reconnect_h0 import m2_host
from s22plus_native_records_v3 import clock, pin, publish, read, require, verify
from mainline.s22plus_canary_h0 import smp_wire
from mainline.s22plus_installed_network_h0 import lan
from mainline.s22plus_root_handoff_h0 import single_mount_intake, post_wire
from mainline.s22plus_ufs_link_h0 import link_wire as wire

SAMPLES=36
ROW=308
FINAL=228+SAMPLES*ROW+104
NAMES=('idle','load','cooldown')
STATUS=('OK','ADMISSION','TIMING','SENSOR','WARM','HOT','WORKER','SSH','PEER','CLEANUP','CAPACITY')

def sha(b):
    return hashlib.sha256(b).digest()

def chained(previous,b):
    return sha(previous+sha(b))

def signed(key,ident,kind,body):
    return body+wire.tag(key,ident,kind,body)

def check_frame(b,magic,previous,key,ident,kind):
    require(b[:8]==magic and b[8:40]==previous and
            hmac.compare_digest(wire.tag(key,ident,kind,b[:-32]),b[-32:]),'M3 frame chain or tag differs')

def facts_from_final(final,previous,key,ident,events,oks):
    check_frame(final,b'G0QM3FL1',previous,key,ident,54)
    when,status,n,origin,offers,acks,exited,left,owner_wait,ended,done=struct.unpack_from('<11I',final,40)
    require(n<=SAMPLES and status<len(STATUS) and offers==acks==len(oks) and
            events[-1]['when']<=when<450000 and events[-1]['status']==status and
            n==events[-1]['count'] and origin==events[-1]['origin'], 'M3 final status or clock')
    service,worker_wait,used_us,reap_ms,pre_us,post_us,listener_wait,orphans=struct.unpack_from('<8I',final,84)
    slots=[struct.unpack_from('<7I',final,116+i*28) for i in range(3)]
    gate_errno=struct.unpack_from('<I',final,200)[0]
    require(gate_errno<=4095 and not any(final[204:228]),'M3 gate errno or reserved bytes')
    samples=[]; reference=None;eligible=True
    for i in range(n):
        off=228+i*ROW
        begin,end,cpu,idx=struct.unpack_from('<4I',final,off)
        require(idx==i and end>=begin and begin>=origin+i*1000,'M3 sample order')
        diag=smp_wire.diagnostics(final[off+16:off+ROW])
        valid=all(p['related_cpus']['value']==mask and p['driver']['value']=='qcom-cpufreq-hw' and
                  p['current_khz']['value'] is not None for p,mask in zip(diag['cpufreq'].values(),(15,112,128)))
        temps=[x['value'] for x in diag['tsens_millidegrees'].values()]
        valid=valid and all(v is not None and 0<=v<40000 for v in temps)
        if i in (10,11): valid=valid and all(t<=38000 for t in temps)
        if reference is not None:valid=valid and all(a-b<3000 for a,b in zip(temps,reference))
        if i==11 and valid:reference=temps
        eligible=eligible and valid and begin<=origin+i*1000+499 and end-begin<=500 and (not i or end-samples[-1]['end_ms']<=1500)
        samples.append(dict(index=i,begin_ms=begin,end_ms=end,worker_cpu_us=cpu,diagnostics=diag))
    require(not any(final[228+n*ROW:228+SAMPLES*ROW]),'M3 unsigned sample tail differs')
    writes,*words=struct.unpack_from('<26I',final,FINAL-104)
    require(not gate_errno or not any([writes,*words]),'M3 failed gate with data')
    gate=wire.gate_snapshot(words) if not gate_errno else None
    if gate:require(writes<=gate['scsi_allowed'],'M3 impossible write count')
    clean=exited==ended==done==1 and left==owner_wait==listener_wait==orphans==0
    phases_ok=all(oks) and len(oks)==3 and len(events)==4
    for e,slot in zip(events[:-1],slots):
        opened,eligible_peer,wrong,wait,survivors,start,end=slot
        phases_ok=phases_ok and opened==eligible_peer==1 and wrong==survivors==0 and wait in (0,255<<8) and e['when']<=start<=end<e['cutoff']
    measured=(n==36 and eligible and 0<origin<=180000 and origin+24000<=reap_ms<origin+25500 and
              len(events)==4 and reap_ms<=events[2]['when'] and
              0<pre_us<post_us<=used_us<=3000000 and worker_wait==0)
    if n==36:
        usage=[v['worker_cpu_us'] for v in samples]
        measured=measured and usage[:13]==[0]*13 and all(a<=b for a,b in zip(usage,usage[1:])) and usage[24:]==[used_us]*12
    passed=status==service==0 and phases_ok and clean and measured and gate is not None and not writes
    verdict='SAFETY_FAILURE_ADMITTED_WRITES' if writes else 'PASS_M3_SHORT_BASELINE' if passed else 'NO_PROOF'
    return dict(verdict=verdict,status=STATUS[status],samples=samples,slot_receipts=list(oks),slots=[list(s) for s in slots],
                origin_ms=origin,worker_cpu_us=used_us,worker_reaped_ms=reap_ms,worker_before_ssh_us=pre_us,
                worker_after_ssh_us=post_us,cleanup=clean,final_ms=when,gate=gate,writes=writes,gate_errno=gate_errno)

def exchange(client,folder,module,post,witness,key,identity,boot_witness,manifest,endpoint,
             witness_dispatch,late_ms,owner_deadline,cpu_proof,guard=None,*,before_finish=None):
    from s22plus_mainline_ufs_access_v1 import capture_frame,bytes_for
    live=client is not None
    gate=lambda ms:min(owner_deadline,witness_dispatch+(ms-late_ms)*1000000)
    handoff=single_mount_intake.derive(module,post,witness,key,identity,boot_witness)
    installed=handoff['installed_pid1'] and handoff['load_errno']==handoff['read_errno']==0
    require(cpu_proof['stable_eight'] and cpu_proof['late_ms']==late_ms,'M3 handoff or CPU proof missing')
    chain=handoff['control_nonce']
    def incoming(name,size,deadline):
        if live:
            guard()
            capture_frame(client,folder,name,size,deadline)
        b=bytes_for(folder,name,size);require(len(b)==size,'M3 short capture');return b
    def send_once(name,data,deadline):
        intent_path=folder/(name+'-intent.json')
        if live:
            guard();now=clock();require(now<deadline,'M3 send expired')
            intent=publish(intent_path,dict(operation=pin(folder/'link-complete.json'),sha256=sha(data).hex(),opened_ns=now,deadline_ns=deadline))
            raw.publish_captured_bytes(folder,name,stdout=data,stderr=b'')
            guard();remaining=(deadline-clock())/1e9;require(remaining>0,'M3 send deadline')
            client.settimeout(min(1,remaining));client.sendall(data)
            publish(folder/(name+'-sent.json'),dict(intent=intent,completed_ns=clock()))
        intent=read(intent_path);sent=read(folder/(name+'-sent.json'))
        require(intent==dict(operation=pin(folder/'link-complete.json'),sha256=sha(data).hex(),opened_ns=intent['opened_ns'],deadline_ns=deadline)
                and sent==dict(intent=pin(intent_path),completed_ns=sent['completed_ns'])
                and intent['opened_ns']<=sent['completed_ns']<deadline and bytes_for(folder,name,len(data))==data,'M3 send record mismatch')
    _,_,_,dev,inode,exe,_=post_wire.FORMAT.unpack_from(post,136)
    usb=ipaddress.IPv4Interface(manifest['network']['host_ip']+'/'+manifest['network']['netmask'])
    plan=dict(manifest['lan_plan'],host=str(usb),interface=endpoint['interface'],ifindex=endpoint['ifindex'])
    for k in ('known','client'):
        require(str(verify(manifest['lan_files'][k],maximum=16<<20))==plan[k],'M3 SSH key mismatch')
    bound=dict(manifest,lan_plan=plan)
    events=[];oks=[]
    for i in range(4):
        frame=incoming('m3-event-'+str(i),100,gate(450000))
        check_frame(frame,b'G0QM3EV1',chain,key,identity,51);chain=chained(chain,frame)
        phase,status,origin,when,cutoff,count,offered=struct.unpack_from('<7I',frame,40)
        require(status<len(STATUS) and offered==i and handoff['post_uptime_ms']<=when<450000 and
                (not events or events[-1]['when']<=when) and
                (not events or events[0]['origin']==origin),'M3 event order or owner')
        events.append(dict(phase=phase,status=status,origin=origin,when=when,cutoff=cutoff,count=count))
        if not installed:
            require(i==0 and phase==4 and STATUS[status]=='ADMISSION' and origin==count==offered==0,
                    'M3 service work after failed installed-root admission')
        if phase==4:
            require(cutoff==450000,'M3 final cutoff');break
        require(phase==i+1<=3 and status==0 and 0<origin<=180000 and count==2+12*i and
                origin+i*12000+1000<=when<cutoff==origin+(i+1)*12000,'M3 phase bounds')
        facts=dict(boot=str(uuid.UUID(bytes=boot_witness.boot_id)),device=dev,inode=inode,exe=exe,listening=True,
                   station=manifest['network']['device_ip'],gateway=manifest['network']['host_ip'],
                   challenge=sha(b'S22PLUS-M3-SSH'+bytes([phase])+sha(frame)).hex())
        name='m3-'+NAMES[i];path=folder/name
        deadline=gate(cutoff-3500);receipt_limit=gate(cutoff-500);link=folder/'link-complete.json'
        if live:
            m2_host.collect_bound(folder,name,facts,bound,lan.direct_route,deadline,receipt_limit,guard)
        ok,attempt,finished=m2_host.slot_outcome(path,facts,bound,lan.direct_route,link,deadline,receipt_limit)
        receipt=pin(path/'disposition.json');record=read(verify(receipt))
        require(record==dict(slot=name,status=2 if ok else 1,challenge=facts['challenge'],attempt=pin(attempt),
                             peer_case=None,sealed_ns=record['sealed_ns']) and finished<=record['sealed_ns']<receipt_limit,
                'M3 disposition or time differs')
        body=b'G0QM3AK1'+chain+struct.pack('<I',int(ok))+bytes.fromhex(receipt['sha256'])
        ack=signed(key,identity,52,body);send_once('m3-ack-'+str(i),ack,gate(cutoff));chain=chained(chain,ack);oks.append(ok)
    require(events[-1]['phase']==4,'no M3 terminal event')
    if live and before_finish:before_finish()
    finish=signed(key,identity,53,b'G0QM3FN1'+chain);send_once('m3-finish',finish,gate(450000));chain=chained(chain,finish)
    final=incoming('m3-final',FINAL+32,gate(450000))
    outcome=facts_from_final(final,chain,key,identity,events,oks)
    return outcome,smp_wire.return_digest(chained(chain,final),cpu_proof)
