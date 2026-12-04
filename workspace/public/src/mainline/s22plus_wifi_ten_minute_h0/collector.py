"""Ten-minute service evidence on the original peer and independently bound SSH routes."""
import hashlib
import ipaddress
import struct
import uuid

import device_action_raw_capture_v1 as raw
from mainline.s22plus_service_reconnect_h0 import m2_host
from mainline.s22plus_m3_short_h0.m3_host import check_frame,chained,signed
from mainline.s22plus_canary_h0 import smp_wire
from mainline.s22plus_installed_network_h0 import lan
from mainline.s22plus_root_handoff_h0 import post_wire,single_mount_intake
from mainline.s22plus_ufs_link_h0 import link_wire as wire
from s22plus_native_records_v3 import clock,pin,publish,read,require,verify

MINUTES=(0,0,1,2,3,4,5,5,6,7,8,9,10,10)
USB=(1,7,13)
STATUS=('OK','ADMISSION','SENSOR','THERMAL','TIMING','STATION','SSH','PEER','CLEANUP')
EVENTS=('','armed','associated','bound','renew','sealed','disconnected','link-lost','address-lost','route-lost','monitor-lost','lease-changed','overflow','mlme-connected')
SETS=775
ROW=300
SLOTS=14
FINAL=128+28*SLOTS+128*8+SETS*ROW+104

def cutoff(k,first,last):
    if k==0:return 150000
    return last+10000 if k in USB else first+60000*MINUTES[k]+8000

def decode_final(data,chain,key,identity,offers,oks,installed,*,warm=False):
    require(len(data)==FINAL+32,'short Wi-Fi final')
    check_frame(data,b'G0QLWZ02' if warm else b'G0QLWZ01',chain,key,identity,64)
    (when,status,count,n,offered,acks,completed,stopped,done,exited,left,owner_wait,service,monitor,survivors,
     orphans,associations,first,last,workers,gate_errno,reserved)=struct.unpack_from('<22I',data,40)
    require(status<len(STATUS) and count<=SETS and n<=128 and offered==acks==len(oks)<=SLOTS
            and completed<=offered and not reserved and gate_errno<=4095 and offers[-1]['when']<=when<780000
            and status==offers[-1]['status'] and count==offers[-1]['count']
            and (first,last)==(offers[-1]['first'],offers[-1]['last']),'invalid final metadata')
    writes,*gate_data=struct.unpack_from('<26I',data,FINAL-104)
    require(not gate_errno or not any([writes,*gate_data]),'failed gate with data')
    gate=wire.gate_snapshot(gate_data) if not gate_errno else None
    require(not writes or gate and writes<=gate['scsi_allowed'],'impossible write count')
    slots=[list(struct.unpack_from('<7I',data,128+28*i)) for i in range(SLOTS)]
    offset=128+28*SLOTS
    events=[struct.unpack_from('<2I',data,offset+8*i) for i in range(n)]
    require(not any(data[offset+8*n:offset+8*128]),'unexpected journal tail')
    require(all(0<k<len(EVENTS) and 0<t<=when for t,k in events)
            and all(a[0]<=b[0] for a,b in zip(events,events[1:])),'invalid station journal')
    offset+=8*128
    valid=True;ref=None;peak=None;max_rise=None;times=[]
    for i in range(count):
        start=offset+i*ROW
        ms,end=struct.unpack_from('<2I',data,start)
        require(ms<=end<=when and (not times or times[-1][1]<=ms),'invalid sample order')
        diag=smp_wire.diagnostics(data[start+8:start+ROW])
        freqs=diag['cpufreq'].values()
        complete=all(p['related_cpus']['value']==mask and p['driver']['value']=='qcom-cpufreq-hw' and
                     p['current_khz']['value'] is not None for p,mask in zip(freqs,(15,112,128)))
        temps=[v['value'] for v in diag['tsens_millidegrees'].values()]
        complete=complete and all(t is not None and 0<=t<(100001 if warm else 40000) for t in temps)
        if complete:
            peak=max(max(temps),peak or 0)
            if warm:complete=all(t<50000 for t in temps)
            if i<2:complete=complete and all(t<=(45000 if warm else 38000) for t in temps)
            if i==1:ref=temps
            if i>1 and ref is not None:
                rise=max(t-baseline for t,baseline in zip(temps,ref))
                max_rise=max(rise,max_rise if max_rise is not None else rise)
                complete=complete and (warm or rise<3000)
        valid=valid and complete and end-ms<=500 and (not times or (end-times[-1][1]<=1500 and
                         times[0][0]+1000*i-10<=ms<=times[0][0]+1000*i+499))
        times.append((ms,end))
    require(not any(data[offset+ROW*count:offset+ROW*SETS]),'unexpected sample tail')
    slot_ok=True
    for k in range(completed):
        opened,eligible,wrong,wait,surv,start,end=slots[k]
        e=offers[k]
        slot_ok=slot_ok and opened==eligible==1 and not wrong and not surv and wait in (0,255<<8)
        slot_ok=slot_ok and e['when']<=start<=end<=e['limit'] and e['first']==(slots[0][6] if k else 0)
        slot_ok=slot_ok and e['last']==(slots[k-1][6] if k else 0) and (not k or start>=slots[k-1][6])
        if k and k not in USB:
            due=first+60000*MINUTES[k];slot_ok=slot_ok and due<=start<=due+2000
    clean=stopped==done==exited==1 and not any((left,owner_wait,service,monitor,survivors,orphans,workers))
    kinds=[k for _,k in events]
    continuity=(len(kinds)>=5 and kinds[0]==1 and sorted(kinds[1:3])==[2,13] and kinds[3]==3 and kinds[-1]==5 and all(k==4 for k in kinds[4:-1])
                and associations==1 and len(times)>=2 and times[1][1]<=events[0][0]
                and events[3][0]<=slots[0][5] and last<=events[-1][0] and events[-1][0]<=775000)
    sampled=bool(times) and times[-1][1]>=last and times[-1][1]<=775000
    positive=(status==0 and installed and valid and sampled and completed==SLOTS and all(oks) and slot_ok
              and continuity and clean and first==slots[0][6] and last==slots[-1][6] and gate is not None and not writes)
    verdict='SAFETY_FAILURE_ADMITTED_WRITES' if writes else 'PASS_INSTALLED_WIFI_TEN_MINUTES' if positive else 'NO_PROOF'
    return dict(verdict=verdict,status=STATUS[status],writes=writes,gate=gate,gate_errno=gate_errno,
                cleanup=clean,completed=completed,slots=slots[:offered],authenticated=list(oks),samples=count,
                max_temperature_mc=peak,max_zone_rise_mc=max_rise,events=[[t,EVENTS[k]] for t,k in events],
                final_ms=when,first_close_ms=first,last_close_ms=last,span_ms=slots[12][5]-first if completed==14 else None)

def exchange(client,folder,module,post,witness,key,identity,boot,manifest,endpoint,dispatch,late_ms,owner_deadline,cpu,
             guard=None,*,before_finish=None):
    from s22plus_mainline_ufs_access_v1 import bytes_for,capture_frame
    live=client is not None
    gate=lambda guest_ms:min(owner_deadline,dispatch+(guest_ms-late_ms)*1_000_000)
    proof=single_mount_intake.derive(module,post,witness,key,identity,boot)
    installed=proof['installed_pid1'] and proof['load_errno']==proof['read_errno']==0
    require(cpu['stable_eight'] and cpu['late_ms']==late_ms,'both original CPU witnesses required')
    chain=proof['control_nonce'];link=folder/'link-complete.json'
    def receive(label,size,until):
        if live:
            guard();capture_frame(client,folder,label,size,until)
        buf=bytes_for(folder,label,size)
        require(len(buf)==size,'incomplete WLAN frame')
        return buf
    def send(label,buf,until):
        path=folder/(label+'-intent.json');stop=folder/(label+'-sent.json')
        if live:
            guard();now=clock();require(now<until,'send expired')
            intent=publish(path,dict(link=pin(link),sha256=hashlib.sha256(buf).hexdigest(),opened_ns=now,deadline_ns=until))
            raw.publish_captured_bytes(folder,label,stdout=buf,stderr=b'')
            guard();remaining=(until-clock())/1e9;require(remaining>0,'send expired')
            client.settimeout(min(1,remaining));client.sendall(buf)
            publish(stop,dict(intent=intent,completed_ns=clock()))
        i,s=read(path),read(stop)
        require(i==dict(link=pin(link),sha256=hashlib.sha256(buf).hexdigest(),opened_ns=i['opened_ns'],deadline_ns=until)
                and s==dict(intent=pin(path),completed_ns=s['completed_ns'])
                and i['opened_ns']<=s['completed_ns']<until and bytes_for(folder,label,len(buf))==buf,'WLAN send mismatch')
    _,_,_,dev,inode,exe,_=post_wire.FORMAT.unpack_from(post,136)
    net=manifest['network'];usb=ipaddress.IPv4Interface(net['host_ip']+'/'+net['netmask'])
    plan=manifest['lan_plan'];wlan=ipaddress.IPv4Interface(plan['host'])
    require(plan['usb_network']==str(usb.network) and not wlan.network.overlaps(usb.network) and
            plan['interface']!=endpoint['interface'] and plan['ifindex']!=endpoint['ifindex'],'overlapping link identities')
    for k in ('client','known'):
        require(str(verify(manifest['lan_files'][k],maximum=16<<20))==plan[k],'unbound SSH keys')
    offers=[];oks=[];address=None
    for k in range(SLOTS+1):
        f=receive('lw-offer-'+str(k),112,gate(780000))
        check_frame(f,b'G0QLWE01',chain,key,identity,61);chain=chained(chain,f)
        phase,status,when,end,first,last,count=struct.unpack_from('<7I',f,40)
        require(status<len(STATUS) and when>=proof['post_uptime_ms'] and (not offers or when>=offers[-1]['when'])
                and count<=SETS,'WLAN event timeline')
        offers.append(dict(when=when,limit=end,first=first,last=last,status=status,count=count))
        if phase==SLOTS:
            require(end==780000 and when<end,'invalid terminal cutoff')
            break
        require(installed and phase==k<SLOTS and status==0 and count>=2 and when<end==cutoff(k,first,last)
                and (k!=0 or first==last==0) and (not k or 0<first<=150000 and first<=last<=when),
                'inadmissible WLAN slot')
        addr,gateway,mask=[str(ipaddress.IPv4Address(f[j:j+4])) for j in (68,72,76)]
        require(lan.lease_network(*(ipaddress.IPv4Address(v) for v in (addr,gateway,mask)))==wlan.network,'unexpected Wi-Fi lease')
        if address is None:address=(addr,gateway,mask)
        require(address==(addr,gateway,mask),'lease changed')
        wired=k in USB
        bound=manifest if not wired else dict(manifest,lan_plan=dict(plan,host=str(usb),interface=endpoint['interface'],ifindex=endpoint['ifindex']))
        facts=dict(boot=str(uuid.UUID(bytes=boot.boot_id)),device=dev,inode=inode,exe=exe,listening=True,
                   station=net['device_ip'] if wired else addr,gateway=net['host_ip'] if wired else gateway,
                   challenge=hashlib.sha256(b'S22PLUS-WIFI-TEN'+bytes([k])+hashlib.sha256(f).digest()).hexdigest())
        # Reserve time after a possibly expired SSH for the single signed negative disposition.
        deadline=gate(min(when+6000,end-2200)); receipt_limit=gate(min(when+7600,end-500))
        label=f'lw-{k:02d}-'+('usb' if wired else 'lan')
        route=lan.direct_route if wired else lan.direct
        if live:m2_host.collect_bound(folder,label,facts,bound,route,deadline,receipt_limit,guard)
        ok,attempt,finished=m2_host.slot_outcome(folder/label,facts,bound,route,link,deadline,receipt_limit)
        receipt=pin(folder/label/'disposition.json');r=read(verify(receipt))
        require(r==dict(slot=label,status=2 if ok else 1,challenge=facts['challenge'],attempt=pin(attempt),peer_case=None,
                        sealed_ns=r['sealed_ns']) and finished<=r['sealed_ns']<receipt_limit,'unbound SSH disposition')
        ack=signed(key,identity,62,b'G0QLWA01'+chain+struct.pack('<I',ok)+bytes.fromhex(receipt['sha256']))
        send('lw-ack-'+str(k),ack,gate(end));chain=chained(chain,ack);oks.append(ok)
    require(len(offers)==len(oks)+1,'missing terminal offer')
    if live and before_finish:before_finish()
    finish=signed(key,identity,63,b'G0QLWF01'+chain)
    send('lw-finish',finish,gate(780000));chain=chained(chain,finish)
    final=receive('lw-final',FINAL+32,gate(780000))
    facts=decode_final(final,chain,key,identity,offers,oks,installed,
                       warm=manifest.get('schema')=='s22plus-wifi-ten-minute-guest-h0-v2')
    return facts,smp_wire.return_digest(chained(chain,final),cpu)

def recovery_arm(raw_frame,key,identity,first,nonce,boot,*,late=False):
    import hmac
    require(len(first)==len(nonce)==32 and len(boot)==16 and all(map(any,(first,nonce,boot)))
            and (first!=nonce if late else first==nonce),'Wi-Fi timer witness identity')
    body=wire.HEADER.pack(b'G040LIV1' if late else b'G040ARM1',identity,first,nonce,boot,825000,840000)
    require(hmac.compare_digest(raw_frame,signed(key,identity,22 if late else 21,body)),'ten-minute recovery arm mismatch')
    return dict(mode='S22PLUS_WIFI_TEN_MINUTE_CHILD',trigger_ms=825000,latest_syscall_ms=840000,
                child_reply_observed=True,reboot_completion_proved=False)
