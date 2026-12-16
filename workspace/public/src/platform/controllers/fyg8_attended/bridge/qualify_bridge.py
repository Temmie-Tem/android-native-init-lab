"""Re-derive the USB-first service, its previous closure and the two-tap VM tests."""
import hashlib
import tempfile
import stat
import re
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'observed'),str(HERE.parent),str(HERE.parent/"loss")]
from build_bridge import build,ram_changes
from build_observed import PILOT, PILOT_RAM, VM_RAM, MEMBERS, unpack
from bridge_vm import credentials,PRE
from qualify_observed import observe
from s22plus_v2_service_start import rederive
from cryptography import x509
from baseline import ROOT, OUT, sha
PREVIOUS=OUT/"s22plus-v2-station-attended-h0-20261216-2/task-1"
CLOSED="4af9085009ca05487cd961b351b913818aca3bac6c95999e56344bc91fd8ec76"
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
    require(ref["sha256"]==CLOSED, "wrong station closure")
    closed=read(verify(ref))
    task=read(verify(closed["task"]))
    end=read(verify(closed["current_android_terminal"]))
    h=read(verify(read(verify(end["terminal_result"]))["health"]))
    require(closed["task"]==pin(PREVIOUS/"task.json") and end["research_closed"] is True and
            closed["terminal_state"]==end["terminal_state"]=="ANDROID_CLOSED_HEALTHY" and
            closed["original_A_transfers_total"]==closed["original_N_transfers_total"]==1 and
            end["mainline"]["original_a_return_proved"] and not end["mainline"]["replay_authorized"] and
            h==health_projection(h["captures"],task["target"],task["A"]) and h["rooted_android_health"]
            and end["mainline"]["station_send_accepted"] is True and end["mainline"]["station_host_received"] is True
            and len(end["mainline"]["observation"]["proof"]["events"])==27 and
            closed["scientific_status"]=="AUTHENTICATED_STATION_TRACE",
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
        station_start="USB1",kernel=pilot["kernel"],**{k:last[k] for k in ("port","control_port","network")})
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
    ram_changes(expected,virtual)
    require(unpack(data)==expected,'unexpected member change')
    with tempfile.TemporaryDirectory(dir=d.parent) as temp:
        copy=Path(temp)/d.name
        build(copy,virtual)
        for name in ('init','transport','debian/service.c','owner.c','transport.go','roles.go','phase_peer.h','board.inc'):
            require(sha(copy/name)==sha(d/name),'independent rebuild differs')
    return expected


LIMITS={'deny':27,'no-receipt':27,'no-observer':0,'trace-loss':6,'short-lease':21}
assert set(LIMITS)==PRE

def audit_start(folder,case,serial,keys):
    from s22plus_v2_service_start import event
    cert=x509.load_pem_x509_certificate((keys/'server.crt').read_bytes())
    if case not in PRE:
        proof=rederive(folder,cert,read(folder/'consumed.json'))
        return len(proof['events'])
    require('BASE_READY' not in serial and 'BASE_CHECK stage=3 ' not in serial and 'BASE_SERVICE' not in serial
            and not (folder/'consumed.json').exists() and not (folder/'switch-consumed.json').exists()
            and 'BASE_STOP no active watchdog' in serial,'service escaped failed admission')
    permit=read(folder/'start-permit.json')
    hello=read(verify(permit['hello']))
    wire=bytes.fromhex(hello['hello'])
    require(wire[:40]==b'W12HEL01'+(keys/'binding').read_bytes() and
            wire[104:140].decode()==permit['boot'],'wrong incomplete VM boot')
    chain=hashlib.sha256(wire).digest()
    names=sorted(folder.glob('start-[0-9]*.json'))
    require(len(names)==LIMITS[case],'incorrect final stage')
    last=permit['at']
    ms=0
    for i,path in enumerate(names):
        r=read(path)
        chain,ms=event(cert,chain,i,ms,bytes.fromhex(r['raw']),bytes.fromhex(r['signature']))
        require(last<=r['at'] and path.name==f'start-{i:02d}.json' and ms==r['ms'],'wrong prefix')
        last=r['at']
    return len(names)


def unit(q,case):
    guests=read(q/'build/vm/build.json')
    cases=dict(prior.CASES,early=('completed',1),**{
        k:('completed',1) for k in ('under-load','meter-edge','first-byte','observe-loss')})
    cases.update({c:('denied',0) for c in PRE})
    folder=q/'build'/('controlled' if case in ('early','meter-edge') else 'diagnosis')/case
    ref=pin(folder/'result.json')
    row=read(verify(ref))
    serial=prior.checked(folder/'serial.log',row['serial_sha256']).decode(errors='replace')
    complete=cases[case][0]=='completed'
    require((row['tls'],row['permit_count'])==cases[case] and row['case']==('normal' if complete else 'deny' if case in PRE else case)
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
    result['start_events']=audit_start(folder,case,serial,q/'build/vm/keys')
    return ref,result


def seal(q):
    records={};results={}
    check_build(q/'build/vm',True)
    for case in sorted([*prior.CASES,*PRE.difference(prior.CASES),'early','under-load','meter-edge','first-byte','observe-loss']):
        records[case],results[case]=unit(q,case)
    delivery,tests=board(q)
    require(sha(q/'build/vm/transport')==sha(q/'build/board/transport'),'transport mismatch')
    inputs=[pin(HERE/n) for n in ('build_bridge.py','bridge_vm.py','start.inc','vm_start.inc','qualify_bridge.py')]
    for directory,names in [('observed',['build_observed.py','observe.inc','roles.go','qualify_observed.py','capture.py']),
                            ('early',['build_station.py','early.inc','relay.inc','tool.sh','setup.sh','status.sh','iw.sh'])]:
        inputs.extend(pin(HERE.parent/directory/n) for n in names)
    import s22plus_v2_service_start as bridge
    proof=dict(schema='USB1',start_source=pin(Path(bridge.__file__).resolve()),status='H0_ONLY',predecessor=delivery['predecessor'],ap=delivery['ap'],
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
