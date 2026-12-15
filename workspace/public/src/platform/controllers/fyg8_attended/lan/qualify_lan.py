"""Re-derive the registered attended baseline, its previous closure and the two-tap VM tests."""
import hashlib
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parent/"loss")]
from baseline import ROOT, PREVIOUS, CLOSED, PILOT, PILOT_RAM, PILOT_INIT, VM_RAM, MEMBERS, OUT, unpack, sha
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
    require(ref["sha256"]==CLOSED, "wrong loss closure")
    closed=read(verify(ref))
    task=read(verify(closed["task"]))
    end=read(verify(closed["current_android_terminal"]))
    h=read(verify(read(verify(end["terminal_result"]))["health"]))
    require(closed["task"]==pin(PREVIOUS/"task.json") and end["research_closed"] is True and
            closed["terminal_state"]==end["terminal_state"]=="ANDROID_CLOSED_HEALTHY" and
            closed["original_A_transfers_total"]==closed["original_N_transfers_total"]==1 and
            end["mainline"]["original_a_return_proved"] and not end["mainline"]["replay_authorized"] and
            h==health_projection(h["captures"],task["target"],task["A"]) and h["rooted_android_health"]
            and end["mainline"]["observation"]["proof"]["session_end"]=="DISARMED",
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
            {k for k,v in sources.items() if pilot["runtime_sources"][k]["sha256"]!=v["sha256"]}=={"initramfs"}
            and sources["init"]["sha256"]==PILOT_INIT,"executable drift")
    for r in sources.values():
        verify(r,maximum=128<<20)
    require(sha(PILOT/"board/init.cpio.gz")==PILOT_RAM,"pilot changed")
    base=unpack((PILOT/"board/init.cpio.gz").read_bytes())
    actual=unpack(verify(sources["initramfs"],maximum=128<<20).read_bytes())
    require(len(actual)==80 and base.keys()==actual.keys() and
            all(actual[k][1:]==base[k][1:] for k in base) and
            {k for k in actual if actual[k]!=base[k]}==set(MEMBERS),"wrong member delta")
    keys=b/"keys"
    for k,name in MEMBERS.items():
        require(actual[k][0]==(keys/name).read_bytes(),"wrong rekey")
    creds={k:pin(keys/k) for k in ("client.crt","server.crt","client.key")}
    require(all(creds[k]["sha256"]!=last["credentials"][k]["sha256"] for k in creds)
            and all(pin(keys/k)["sha256"]!=last[k.replace(".","_")]["sha256"] for k in ("binding","wifi.key")),
            "reused loss identities")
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
    owner.keys(delivery)
    return delivery,tests


def service(folder,obs,serial,cut):
    if not cut:
        result=prior.service(folder,obs,serial,True)
    sw=read(folder/"switch-consumed.json")
    p=read(folder/"consumed.json")
    require(sw["boot"]==p["boot"] and sw["task"]==p["task"] and p["image"]==sw["image"]==VM_RAM and
            obs["ssh_http_verified"] is obs["read_only_seal"] is True and obs["service_window_ms"]>=212000,
            "incorrect VM owner")
    end=sw["at"]+780*10**9
    ack=prior.vm.check_decisions(folder,obs,serial,True,p["at"],end)
    proof=owner._session_proof(folder,dict(end_ns=end,panel_r4=True,idle_mode="deep",lan_seconds=180),p,sw,[],p["route"])
    require(proof["session_end"]=="DISARMED" and len(proof["progress_acknowledgements"])==ack,"USB proof")
    cpu=sustain.measurement(bytes.fromhex(read(verify(proof["idle_report"]))["raw"]),"lan180",ack)
    lan=classify(folder,cpu,proof["lan_observations"])
    if not cut:
        require(lan["status"]=="MEASURED" and lan["seconds"]==170,"normal overlap")
        return result
    res=read(folder/"lan-result.json")
    probes=[read(f) for f in sorted(folder.glob("perf-ssh-*/result.json"))]
    require((folder/"established-timeout").read_text()=="existing LAN stream timed out\n" and
            lan==dict(status="INCOMPLETE",phase="connect",error="TimeoutError",mbps=None,completed=7,partial="verified")
            and res["failure"]["sequence"]==8 and len(probes)==5 and probes[0]["status"]=="VERIFIED" and
            all(r["status"]=="UNAVAILABLE" and "connected" not in r and r["error"]=="TimeoutError"
                for r in probes[1:]) and proof["progress_acknowledgements"][-1]>res["ended"],
            "wrong outage or incomplete endpoint separation")
    return dict(acks=ack,after=sum(t>res["ended"] for t in proof["progress_acknowledgements"]),
                cpu=cpu["elapsed_s"],lan=lan,established="timeout",status=proof["session_end"])


def virtual(q):
    require(sha(PILOT/"vm/init.cpio.gz")==VM_RAM,"wrong VM image")
    records={};results={}
    for case,(tls,permits) in dict(prior.CASES,**{"lan-cut":("completed",1)}).items():
        folder=q/"build/diagnosis"/case
        records[case]=pin(folder/"result.json")
        row=read(verify(records[case]))
        serial=prior.checked(folder/"serial.log",row["serial_sha256"]).decode(errors="replace")
        complete=case in ("normal","lan-cut")
        require((row["case"],row["tls"],row["permit_count"])==("normal" if complete else case,tls,permits)
                and row["done"] is complete and row["vm"] is True and row["physical"] is False
                and row["initramfs"]==VM_RAM and row["kernel"]==sha(prior.vm.model.KERNEL)
                and row["steps"]==len(list(folder.glob("step-*.json"))) and serial.count("VM_GUARD intercepted ")==1
                and "LOSS_" not in serial and (folder/"done.json").exists()==complete,"case "+case)
        if complete:
            prior.trace(serial,False)
            results[case]=service(folder,row,serial,case=="lan-cut")
        elif case=="service-stop":
            results[case]=prior.service(folder,row,serial,False)
    return records,results


if __name__=="__main__":
    os.umask(0o077)
    mode,path=sys.argv[1:]
    q=Path(path).absolute()
    require(__debug__ and q.is_relative_to(OUT) and q.resolve()==q,"H0 output only")
    if mode=="board":
        print(board(q)[0]["ap"]["sha256"])
    elif mode=="vm":
        print(virtual(q)[1])
    elif mode=="seal":
        records,results=virtual(q)
        delivery,tests=board(q)
        proof=dict(schema="fyg8-attended-lan180-1",status="H0_ONLY",predecessor=delivery["predecessor"],
                   ap=delivery["ap"],loader=tests,records=records,virtual=results,authority=False,device_actions=0,
                   input_sources=[pin(HERE/n) for n in ("baseline.py","diagnostic_vm.py","assessment.py","qualify_lan.py","freeze_link.py")],
                   lan_identity=delivery["lan_identity"],owner_source=pin(Path(owner.__file__).resolve()))
        receipt=publish(q/"qualification.json",proof)
        sealed=publish(q/"delivery.json",dict(delivery,qualification=receipt,qemu=list(records.values())))
        print("sealed",sealed["sha256"])
    else:
        raise SystemExit("board|vm|seal DIR")
