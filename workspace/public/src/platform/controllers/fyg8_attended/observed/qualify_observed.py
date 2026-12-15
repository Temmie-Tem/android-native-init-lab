"""Re-derive the registered attended baseline, its previous closure and the two-tap VM tests."""
import hashlib
import tempfile
import stat
import re
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parent/"loss")]
from build_observed import build, PILOT, PILOT_RAM, VM_RAM, MEMBERS, unpack
from service_vm import credentials
from baseline import ROOT, OUT, sha
PREVIOUS=OUT/"s22plus-v2-lan-attended-h0-20261216-1/task-1"
CLOSED="2dcebb12991b91789964d6afb648b4bdb5a0c013611bfa1f7c82d82f42d91020"
import s22plus_observed_usb as usb
from assessment import classify
import verify as prior
from qualify import tls_test, member_receipt, health_projection
from s22plus_native_records_v3 import require, read, verify, pin, publish
from s22plus_autonomous_inspect_v1 import unpack_boot
from s22plus_wifi_odin_preflight_v1 import verify_evidence
from mainline.s22plus_wdt_h0 import watchdog_owner as owner
from mainline.s22plus_wdt_h0.session import sustain


def predecessor():
    ref=pin(PREVIOUS/"closed.json")
    require(ref["sha256"]==CLOSED, "wrong LAN closure")
    closed=read(verify(ref))
    task=read(verify(closed["task"]))
    end=read(verify(closed["current_android_terminal"]))
    h=read(verify(read(verify(end["terminal_result"]))["health"]))
    require(closed["task"]==pin(PREVIOUS/"task.json") and end["research_closed"] is True and
            closed["terminal_state"]==end["terminal_state"]=="ANDROID_CLOSED_HEALTHY" and
            closed["original_A_transfers_total"]==closed["original_N_transfers_total"]==1 and
            end["mainline"]["original_a_return_proved"] and not end["mainline"]["replay_authorized"] and
            h==health_projection(h["captures"],task["target"],task["A"]) and h["rooted_android_health"]
            and end["mainline"]["observation"]["proof"]["session_end"]=="DISARMED" and
            closed["scientific_status"]=="AUTHENTICATED_SESSION_CANDIDATE",
            "unhealthy or unmeasured predecessor")
    return ref,read(verify(task["N"]["qualification"]))


def board(q):
    ref,last=predecessor()
    _,pilot=prior.previous()
    b=q/"build/board"
    image=read(b/"image.json")
    ap=verify(image["ap"],maximum=128<<20)
    require(ap==b/"AP.tar.md5" and image["physical"] is image["authority"] is False and
            image["ap"]["sha256"] not in (pilot["ap"]["sha256"],last["ap"]["sha256"]) and
            all(sha(q/"pack-scratch/package"/x/"odin4/AP.tar.md5")==sha(ap) for x in ("pack-a","pack-b")),
            "not a fresh reproducible package")
    odin=read(q/"odin/result.json")
    verify_evidence(ROOT,image["ap"],odin)
    require(odin["device_actions"]==0 and odin["status"]=="ODIN_ACCEPTED_AP_NO_DEVICE","parse")
    sources=dict(image["runtime"],**{k:image[k] for k in ("dtb","kernel","initramfs")})
    require(sources.keys()==pilot["runtime_sources"].keys() and
            {k for k,v in sources.items() if pilot["runtime_sources"][k]["sha256"]!=v["sha256"]}=={"initramfs","init","transport"},
            "unexpected executable delta")
    for r in sources.values():
        verify(r,maximum=128<<20)
    actual=check_build(b,False)
    for name in ("init","transport","initramfs"):
        filename=name if name!="initramfs" else "init.cpio.gz"
        require(sources[name]["sha256"]==sha(b/filename),"source binding")
    keys=b/"keys"
    for k,name in MEMBERS.items():
        require(actual[k][0]==(keys/name).read_bytes(),"wrong rekey")
    creds={k:pin(keys/k) for k in ("client.crt","server.crt","client.key")}
    require(all(creds[k]["sha256"]!=last["credentials"][k]["sha256"] for k in creds)
            and all(pin(keys/k)["sha256"]!=last[k.replace(".","_")]["sha256"] for k in ("binding","wifi.key")),
            "reused LAN identities")
    tls_test(keys,creds)
    data=prior.cycle.Cycle().inspect(dict(_ap=ap,ap_sha256=sha(ap),
        **{"_"+key:Path(sources[key]["path"]) for key in ("init","kernel","dtb","initramfs")}))
    require(not data["payload"] and not data["binding"] and data["facts"]["boot_ramdisk"]=="RETAINED_BASE_RAMDISK"
            and len(data["entries"])==len(actual) and all((item["data"],item["mode"])==actual[item["name"]][:2]
            for item in data["entries"]) and {item["name"] for item in data["entries"]}==set(actual),"AP ramdisk")
    flashed=hashlib.sha256(unpack_boot(ap.read_bytes())["kernel"]).hexdigest()
    tests=[]
    for name,status,n in (("entry-tests","PASS_H0_QEMU_ACTUAL_EXCEPTION_LEVELS",3),
                          ("loader-tests","PASS_H0_ACTUAL_ARM64_LOADER",20)):
        r=pin(b/name/"result.json")
        v=read(verify(r))
        require(v["status"]==status and v["device_actions"]==0 and len(v["cases"])==n and
                v["loader_sha256"]==flashed==read(q/"pack-scratch/loader/result.json")["loader"]["sha256"],
                "wrong loader tests")
        tests.append(r)
    link=pin(b/"lan_plan.json")
    plan=read(verify(link))["plan"]
    require(last["lan_plan"]==dict(plan,ifindex=last["lan_plan"]["ifindex"]),"LAN plan changed")
    owner.require_wifi_interface(plan)
    delivery=dict(schema=pilot["schema"],variant="SESSION",steps=None,ap=image["ap"],member=member_receipt(image["ap"]),
        odin=pin(q/"odin/result.json"),image=pin(b/"image.json"),runtime_sources=sources,credentials=creds,
        wifi_key=pin(keys/"wifi.key"),binding=pin(keys/"binding"),predecessor=ref,
        idle_mode="deep",lan_identity=link,lan_plan=plan,performance="current",lan_seconds=180,lan_diagnostics="stages-1",device_actions=0,authority=False,
        **{k:last[k] for k in ("port","control_port","network","kernel")})
    delivery.update(service_observer="SVO1", observed_keys=credentials(b))
    owner.keys(delivery)
    return delivery,tests


def check_build(d,virtual):
    old=unpack(prior.checked(PILOT/d.name/'init.cpio.gz', VM_RAM if virtual else PILOT_RAM))
    data=(d/'init.cpio.gz').read_bytes()
    info=read(d/'build.json')
    require(info['vm'] is virtual and not info['device_actions'] and not info['sealed'] and
            info['initramfs']==hashlib.sha256(data).hexdigest(),'wrong candidate type')
    expected=dict(old)
    keys=d/'keys'
    for member,name in MEMBERS.items():
        raw=(keys/name).read_bytes()
        require(raw!=old[member][0],'credential reuse')
        expected[member]=(raw,*old[member][1:])
    role_keys=credentials(d)
    usb.contexts(role_keys)
    for role,uid in [('cancel',65532),('observe',65533)]:
        tls_test(keys/role,role_keys[role])
        for name in ('server.crt','server.key','client.crt'):
            expected['identity/'+role+'-'+name]=((keys/role/name).read_bytes(),stat.S_IFREG|0o400,uid,0,0)
    for name in ('init','transport'):
        expected[name]=((d/name).read_bytes(),*old[name][1:])
        require(sha(d/name)==info['components'][name],'component drift')
    require(unpack(data)==expected,'unexpected member change')
    with tempfile.TemporaryDirectory(dir=d.parent) as temp:
        copy=Path(temp)/d.name
        build(copy,virtual)
        for name in ('init','transport','debian/service.c','owner.c','transport.go','roles.go'):
            require(sha(copy/name)==sha(d/name),'independent rebuild differs')
    return expected


def observe(folder,case,serial,row):
    sw=read(folder/'switch-consumed.json')
    p=read(folder/'consumed.json')
    limit=sw['at']+780*10**9
    require(sw['boot']==p['boot'] and sw['image']==p['image']==row['initramfs'] and
            p['task']==sw['task'] and row['read_only_seal'] and row['disabled_verified'] and
            row['ssh_http_verified'],'foreign observation')
    ack=prior.vm.check_decisions(folder,row,serial,True,p['at'],limit)
    meta=dict(end_ns=limit,panel_r4=True,idle_mode='deep',lan_seconds=180,service_observer='SVO1')
    facts=owner._session_proof(folder,meta,p,sw,[],p['route'])
    kind=facts['service_observer']['kind']
    require(facts['session_end']=='DISARMED' and len(facts['progress_acknowledgements'])==ack and
            facts['idle_report']==pin(folder/'idle.json'),'unproved disarm')
    if case=='observe-loss':
        require(not (folder/'observer.bin').exists() and 'observed-observe.json' not in facts['service_observer']['records'],
                'unexpected monitor')
        measurements={}
    else:
        measurements=usb.reduce_stream(folder,p,facts)
        require(measurements['actor_samples'] and measurements['wlan_samples'] and
                measurements['battery_samples'] and measurements['kernel_errors'] is not None
                and measurements['tcp_samples'],'missing telemetry')
    if case in ('normal','observe-loss'):
        baseline=prior.service(folder,row,serial,True)
        require(kind=='L1' and baseline['lan_s']==170 and baseline['meters']==4 and
                not (folder/'cancel-sent.json').exists(),'expected full run')
        if case=='normal':
            require(measurements['temperature_samples'] and measurements['battery_samples']==4,'sensors')
        return dict(kind=kind,seconds=170,progress=ack,sensors=measurements)
    events=('BASE_SERVICE ','BASE_WINDOW complete_ms=','VM_RELEASE B 0 0',
            'BASE_CHECK stage=15 step=0 ok=1','BASE_DISARMED release=1','BASE_SEALED disarm_received=1','VM_GUARD intercepted ')
    require(all(serial.count(k)==1 for k in events) and
            [serial.index(k) for k in events]==sorted(serial.index(k) for k in events) and
            'METER_PARK' not in serial and 'BASE_STOP' not in serial,'early return order')
    result=read(folder/'lan-result.json')
    sample=(folder/'lan-samples.bin').read_bytes()
    req=read(folder/'lan-intent.json')
    rows=list(sustain.WIRE.iter_unpack(sample))
    expected=hashlib.sha256(p['boot'].encode()+b'\n'+b'Z'*(sustain.SIZE-37)).digest()
    require(req['expected']==expected.hex() and req['response_bytes']==sustain.SIZE and
            len(rows)==result['count'] and result['completed_sha256']==hashlib.sha256(sample).hexdigest() and
            all(a<b<c<a+2*10**9 and 0<port<=65535 and digest==expected for a,b,c,port,digest in rows),
            'wrong completed responses')
    v=bytes.fromhex(read(folder/'idle.json')['raw']).decode().split()
    elapsed=row['service_window_ms']
    require(kind=='EARLY_DISARMED' and 0<elapsed<212000 and (
                result['failure']['phase']=='first-byte' and result['failure']['body_bytes']==0
                and result['failure']['wire_bytes']==0 if case=='first-byte'
                else result['failure']['phase']=='body' and 0<result['failure']['body_bytes']<sustain.SIZE) and
            int(v[4])==serial.count('VM_GAUGE n=') and serial.count('METER_ORDER')==serial.count('METER_RETURN')
            and (len(rows)==7 if case in ('early','first-byte') else int(v[5])>0 and int(v[6])>0),'wrong partial terminal')
    require(measurements['fault_flow']!='UNAVAILABLE','no matching fault observation')
    sent=read(folder/'cancel-sent.json')
    if case=='meter-edge':
        # The host increments i before receiving the perf marker. Its
        # perf step is the first battery read. Slot 1 is 12 steps later.
        perf=read(folder/'perf-start.json')
        edge=read(folder/f"step-{perf['step']+12:02x}.json")['at']
        require(0<edge-sent['at']<3*10**9 and edge<=facts['disarm_verified_at']
                and 'IDLE_SAMPLE n=2' in serial and 'METER_ORDER' not in serial and int(v[4])==1,
                'second conversion was not suppressed at the meter edge')
    return dict(kind=kind,seconds=None,sensors=measurements,progress=ack,completed=len(rows),checks=int(v[5]),
                service_ms=elapsed,rx=result['failure']['body_bytes'],
                send_ms=round((sent['sent']-sent['at'])/1e6,3),
                terminal_ms=round((facts['disarm_verified_at']-sent['at'])/1e6,3))


def unit(q,case):
    guests=read(q/'build/vm/build.json')
    cases=dict(prior.CASES,early=('completed',1),**{
        k:('completed',1) for k in ('under-load','meter-edge','first-byte','observe-loss')})
    folder=q/'build/diagnosis'/case
    ref=pin(folder/'result.json')
    row=read(verify(ref))
    serial=prior.checked(folder/'serial.log',row['serial_sha256']).decode(errors='replace')
    complete=cases[case][0]=='completed'
    require((row['tls'],row['permit_count'])==cases[case] and row['case']==('normal' if complete else case)
            and row['vm'] is True and row['physical'] is False and row['kernel']==sha(prior.vm.model.KERNEL)
            and row['initramfs']==guests['initramfs'] and row['steps']==len(list(folder.glob('step-*.json')))
            and row['done'] is complete and (folder/'done.json').exists()==complete and
            serial.count('VM_GUARD intercepted ')==1,'wrong virtual case '+case)
    if complete:
        result=observe(folder,case,serial,row)
    elif case=='service-stop':
        result=prior.service(folder,row,serial,False)
    else:
        result=dict(outcome=row['tls'])
    return ref,result


def seal(q):
    records={};results={}
    check_build(q/'build/vm',True)
    for case in sorted([*prior.CASES,'early','under-load','meter-edge','first-byte','observe-loss']):
        records[case],results[case]=unit(q,case)
    delivery,tests=board(q)
    require(sha(q/'build/vm/transport')==sha(q/'build/board/transport'),'transport mismatch')
    inputs=[pin(HERE/n) for n in ('build_observed.py','observe.inc','roles.go','qualify_observed.py','capture.py','service_vm.py')]
    proof=dict(schema='SVO1',status='H0_ONLY',predecessor=delivery['predecessor'],ap=delivery['ap'],
        loader=tests,records=records,results=results,authority=False,device_actions=0,input_sources=inputs,
        lan_identity=delivery['lan_identity'],owner_source=pin(Path(owner.__file__).resolve()),
        observer_source=pin(Path(usb.__file__).resolve()))
    receipt=publish(q/'qualification.json',proof)
    final=publish(q/'delivery.json',dict(delivery,qualification=receipt,qemu=list(records.values())))
    print('sealed',final['sha256'])


if __name__=='__main__':
    os.umask(0o077)
    mode,path,*cases=sys.argv[1:]
    q=Path(path).absolute()
    require(__debug__ and q.resolve()==q and q.is_relative_to(OUT),'private H0 output')
    if mode=='unit':
        for case in cases:
            print(case,unit(q,case)[1])
    elif mode=='board':
        print(board(q)[0]['ap']['sha256'])
    elif mode=='seal':
        seal(q)
    else:
        raise ValueError('unit, board or seal')
