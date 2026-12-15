"""Offline validation and immutable delivery of one FYG8 guardian-loss build."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from loss_build import ROOT, SRC, SESSION, old, guardian, owner, vm, traced, checked, digest, require
sys.path.insert(0,str(HERE.parent))
from qualify import tls_test, health_projection, member_receipt
from s22plus_native_records_v3 import read, verify, pin, publish
from s22plus_wifi_odin_preflight_v1 import verify_evidence
from s22plus_autonomous_inspect_v1 import initramfs_entries, unpack_boot
from twelve import registry
from mainline.s22plus_wdt_h0 import watchdog_owner as watcher
from mainline.s22plus_wdt_h0.session import sustain
import s22plus_autonomous_cycle_v1 as cycle

OUT=vm.model.PRIOR/"s22plus-fyg8-v2-loss-20261216"
LAB=OUT/"a2"
B=LAB/"build"
PREV=vm.model.PRIOR/"s22plus-v2-pilot-attended-h0-20261216-1/task-1"
CLOSURE="83352ea68f40d4d6e148fd27a91bd0476b7119c02da7e7e7cc326da87fe528f5"
AP="fa616b3c6b20549f85f330a87c824052445b249748b58c7a74f0a7bcd6650b66"
INIT="420952b09b5c170013940ef0cf8d64d6b7b266a5d8f46b8eb26e67ad65b538d5"
CASES={"normal":("completed",1), "service-stop":("stopped",1), "few":("session-lost",1),
       "stop":("stopped",1),"disconnect":("session-lost",1),"loss":("stopped",1),
       "deny":("denied",0),"drop":("lost",1)}


def previous():
    ref=pin(PREV/"closed.json")
    require(ref["sha256"]==CLOSURE,"wrong previous closure")
    c=read(verify(ref))
    t=read(verify(c["task"]))
    end=read(verify(c["current_android_terminal"]))
    h=read(verify(read(verify(end["terminal_result"]))["health"]))
    require(c["task"]==pin(PREV/"task.json") and c["original_A_transfers_total"]==c["original_N_transfers_total"]==1
            and c["terminal_state"]==end["terminal_state"]=="ANDROID_CLOSED_HEALTHY"
            and end["research_closed"] is True and end["mainline"]["original_a_return_proved"] is True
            and h==health_projection(h["captures"],t["target"],t["A"]) and h["rooted_android_health"] is True
            and c["scientific_status"]=="AUTHENTICATED_SESSION_CANDIDATE"
            and end["mainline"]["observation"]["proof"]["session_end"]=="DISARMED", "not pilot 01")
    return ref,read(verify(t["N"]["qualification"]))


def ram(path):
    entries,_=initramfs_entries(path.read_bytes())
    table={e["name"]: e for e in entries}
    require(len(entries)==len(table),"duplicate ramdisk member")
    return table


def board_check():
    b=B/"board"
    ref,prior=previous()
    image=read(b/"image.json")
    ap=verify(image["ap"],maximum=128<<20)
    require(ap==b/"AP.tar.md5" and digest(ap)==AP and image["physical"] is False
            and image["authority"] is False,"carrier")
    require(all(digest(LAB/"pack-scratch/package"/p/"odin4/AP.tar.md5")==AP
                for p in ("pack-a","pack-b")),"repack")
    parse=read(LAB/"odin/result.json")
    verify_evidence(ROOT,image["ap"],parse)
    require(parse["device_actions"]==0 and parse["status"]=="ODIN_ACCEPTED_AP_NO_DEVICE","isolated parse")
    sources=dict(image["runtime"],**{k:image[k] for k in ("kernel","dtb","initramfs")})
    previous_sources=prior["runtime_sources"]
    require(previous_sources.keys()==sources.keys() and
            {k for k,v in sources.items() if v["sha256"]!=previous_sources[k]["sha256"]}=={"init","initramfs"}
            and sources["init"]["sha256"]==INIT,"unexpected runtime change")
    for r in sources.values():
        verify(r,maximum=128<<20)
    require(guardian()==(B/"io/io.c").read_text() and
            owner((old/"build/board/owner.c").read_text())==(b/"owner.c").read_text() and
            (old/"build/board/debian/service.c").read_bytes()==(b/"debian/service.c").read_bytes() and
            digest(B/"io/init1")==digest(B/"io/init2")==digest(b/"init")==INIT,"guest inputs")
    baseline={k:dict(v,origin="initramfs") for k,v in ram(old/"build/board/init.cpio.gz").items()}
    data=cycle.Cycle().inspect(dict(_ap=ap,ap_sha256=AP,
        **{"_"+key:Path(sources[key]["path"]) for key in ("init","kernel","dtb","initramfs")}))
    require(not data["payload"] and not data["binding"] and
            data["facts"]["boot_ramdisk"]=="RETAINED_BASE_RAMDISK","invalid AP layout")
    table={e["name"]:e for e in data["entries"]}
    require(len(table)==len(data["entries"])==80 and table.keys()==baseline.keys(),"ramdisk identity")
    secrets={"wifi.key":"wifi.key","identity/server.crt":"server.crt","identity/server.key":"server.key",
             "identity/client.crt":"client.crt","identity/binding":"binding"}
    require({name for name in table if baseline[name]!=table[name]}==set(secrets)|{"init"}
            and all(table[k]["mode"]==baseline[k]["mode"] for k in table), "unintended ramdisk delta")
    for name,item in image["runtime"].items():
        require(hashlib.sha256(table[name]["data"]).hexdigest()==item["sha256"],"runtime member")
    modules,roles,_=registry.members(data["entries"],"board")
    require(modules==registry.catalog()["pilot"]["modules"] and roles["init"]==INIT,
            "unexpected embedded modules")
    keys=b/"keys"
    for key,file in secrets.items():
        require(table[key]["data"]==(keys/file).read_bytes(),"key mismatch")
    creds={name:pin(keys/name) for name in ("client.crt","server.crt","client.key")}
    require(all(r["sha256"]!=prior["credentials"][k]["sha256"] for k,r in creds.items()),"old identities")
    tls_test(keys,creds)
    watcher.require_wifi_interface(prior["lan_plan"])
    flashed=hashlib.sha256(unpack_boot(ap.read_bytes())["kernel"]).hexdigest()
    tests=[]
    for folder,status in (("entry-tests","PASS_H0_QEMU_ACTUAL_EXCEPTION_LEVELS"),
                          ("loader-tests","PASS_H0_ACTUAL_ARM64_LOADER")):
        receipt=pin(b/folder/"result.json")
        test=read(verify(receipt))
        require(test["status"]==status and test["device_actions"]==0 and
                test["loader_sha256"]==flashed==read(LAB/"pack-scratch/loader/result.json")["loader"]["sha256"],"loader")
        tests.append(receipt)
    data=dict(schema=prior["schema"],variant="SESSION",steps=None,ap=image["ap"],member=member_receipt(image["ap"]),
              odin=pin(LAB/"odin/result.json"),image=pin(b/"image.json"),runtime_sources=sources,credentials=creds,
              wifi_key=pin(keys/"wifi.key"),binding=pin(keys/"binding"),predecessor=ref,
              idle_mode="deep",performance="current",lan_seconds=180,device_actions=0,authority=False,
              **{k:prior[k] for k in ("port","control_port","network","lan_plan","kernel")})
    watcher.keys(data)
    return data,tests


if __name__=="__main__" and sys.argv[1:]==["--board"]:
    print(board_check()[0]["ap"]["sha256"])


def trace(serial, loss):
    # Only the intercepted VM can establish the guardian's exact branch and poll time.
    returned=vm.check_trace(serial,True)
    if not loss:
        require("LOSS_" not in serial,"unexpected control injection")
        return dict(return_ms=returned)
    order=("VM_RELEASE B 0 0","BASE_DISARMED release=1","LOSS_COMMITTED ",
           "BASE_SEALED disarm_received=1","LOSS_TIMEOUT ","VM_GUARD intercepted ")
    require(all(serial.count(k)==1 for k in order) and
            [serial.index(k) for k in order]==sorted(serial.index(k) for k in order),"loss order")
    match=re.search(r"LOSS_COMMITTED ms=(\d+) checks=180 meters=4\r?\n",serial)
    interval=re.search(r"LOSS_TIMEOUT before=(\d+) after=(\d+)\r?\n",serial)
    disabled=re.search(r"BASE_CHECK stage=15 step=0 ok=1 errno=0 ms=(\d+) ",serial)
    require(match and interval and disabled, "loss receipt")
    start,end=map(int,interval.groups())
    at=int(match[1])
    require(165000<=int(disabled[1])<=start<=at<end<=returned<780000 and
            1000<=end-start<1500 and returned-end<500,"loss timing")
    return dict(confirmed_ms=at,poll_ms=end-start,after_poll_ms=returned-end,return_ms=returned)


def vm_identity(guest, *, late=False):
    import subprocess
    import tempfile
    old_vm=old/"build/vm"
    prior=checked(old_vm/"debian/service.c","b29a78b0eae340fc887a8940c5a0f5844885075a225f730472df8b11c9566ea7").decode()
    old_c=checked(old_vm/"owner.c","d441639924ca1a1dbc029835f130cac1709457a1ace0d19f811c702d5999b6dd").decode()
    def fragment(code):
        return code[code.index("#define RETURN_SOCKET "):code.index("static int open_bound,")]
    src=traced(vm.build.replace(prior,fragment(vm.build.guardian_source()),fragment(guardian())))
    if late:
        at="if(i==finish){cpu_join();TRACE.end=uptime_ms();cpu_irqs(1);}"
        fault='if(i==finish){cpu_stop(89);dprintf(2,"VM_FINAL_ERROR tick=%u\\n",i);}'
        require(src.count(at)==1, "missing end of interval")
        src=src.replace(at,at+"\n        "+fault)
    d=(OUT/"late/build" if late else B)/"vm"
    require(src==(d/"debian/service.c").read_text() and owner(old_c)==(d/"owner.c").read_text(),
            "only expected loss and VM trace changes are allowed")
    require(guest["mock_completion_guard"] is True and guest["vm"] is True and not guest["sealed"] and
            guest["device_actions"]==0 and guest["cpu"]=="lan180" and
            guest["kernel"]==digest(vm.model.KERNEL)==read(B/"board/build.json")["kernel"],"VM kernel or mode")
    members=ram(d/"init.cpio.gz")
    require("g0q_ml030.ko" not in members and
            members["fixture.ko"]["data"]==checked(B/"fixture/pc_service_power.ko",
                    "bbe3978f4aef6f4541e735b33bcf96f1ff572ebcac2cd4159d22ae10dfb21492") and
            all(hashlib.sha256(members[k]["data"]).hexdigest()==ref for k,ref in guest["components"].items()),
            "VM contents")
    with tempfile.TemporaryDirectory() as tmp:
        binary=Path(tmp)/"test"
        subprocess.run(["aarch64-linux-gnu-gcc","-std=gnu11","-O2","-static","-s","-ffunction-sections",
            "-fdata-sections","-Wl,--gc-sections","-Wall","-Werror","-Wno-unused-function",
            "-Wno-misleading-indentation","-I",vm.base.ROOT/"resident","-I",SRC/"native-init",
            d/"debian/service.c",d/"owner.c","-o",binary],check=True,timeout=90)
        require(binary.read_bytes()==members["init"]["data"],"actual VM init rebuild")


def service(folder,row,serial,complete):
    switch=read(folder/"switch-consumed.json")
    permit=read(folder/"consumed.json")
    end=switch["at"]+780*10**9
    require(row["initramfs"]==switch["image"]==permit["image"] and
            permit["task"]==switch["task"] and permit["boot"]==switch["boot"] and
            row["ssh_http_verified"] is row["read_only_seal"] is True,"service identity")
    stamp=vm.check_trace(serial,complete)
    active=vm.check_decisions(folder,row,serial,complete,permit["at"],end)
    if not complete:
        return dict(stop=True,active=active,guard_ms=stamp)
    meta=dict(end_ns=end,panel_r4=True,idle_mode="deep")
    facts=watcher._session_proof(folder,meta,permit,switch,[],permit["route"])
    require(facts["session_end"]=="DISARMED" and len(facts["progress_acknowledgements"])==active==row["steps"]
            and row["disabled_verified"] and row["service_window_ms"]>=212000 and
            facts["idle_report"]==pin(folder/"idle.json"),"step proof")
    payload=bytes.fromhex(read(folder/"idle.json")["raw"])
    cpu=sustain.measurement(payload,"lan180",active)
    require(cpu["status"]=="MEASURED" and 0<=stamp-cpu["battery"][-1]["end_ms"]<90000,"service inputs")
    lan=sustain.lan(folder,cpu)
    probes=list(folder.glob("perf-ssh-*/result.json"))
    require(lan["seconds"]==170 and len(probes)==5 and all(read(p)["status"]=="VERIFIED" for p in probes),
            "service evidence")
    return dict(acks=active,guard_ms=stamp,cpu_s=cpu["elapsed_s"],lan_s=lan["seconds"],
                meters=len(cpu["battery"]),scans=cpu["scans"],status=facts["session_end"])


def late_failure():
    build=OUT/"late/build"
    d=build/"late-error"
    guest=read(build/"vm/build.json")
    obs=read(d/"result.json")
    require(guest["initramfs"]==digest(build/"vm/init.cpio.gz")==obs["initramfs"]==
            "e934fdb230c01707d02530000acbad11924739b8bba27ed4f41fbfd622810799" and
            guest["components"]["init"]==digest(build/"vm/init")==
            "10082b1a0c70e843e87b7e6400408e63a4024cf01171c441560b83f1f2e7b84d","wrong late VM")
    vm_identity(guest,late=True)
    serial=checked(d/"serial.log",obs["serial_sha256"]).decode(errors="replace")
    order=("VM_FINAL_ERROR tick=196","VM_RELEASE B 0 0","BASE_DISARMED release=1",
           "BASE_SEALED disarm_received=0","VM_GUARD intercepted ")
    require(obs["vm"] is True and obs["physical"] is obs["authority"] is False and
            obs["device_actions"]==0 and obs["case"]=="late-error" and obs["tls"]=="session-lost" and
            all(serial.count(k)==1 for k in order) and
            [serial.index(k) for k in order]==sorted(serial.index(k) for k in order) and
            "LOSS_" not in serial and not any((d/p).exists() for p in ("idle.json","done.json")),
            "failed final sample must leave ordinary return intact without completion")
    return pin(d/"result.json")


def virtual():
    guest=read(B/"vm/build.json")
    require(guest["initramfs"]==digest(B/"vm/init.cpio.gz")==
            "9874ba76051b4ccb7f6282b0381416323eea5d85285a64ddaccc197eb1f1e7ba" and
            guest["components"]["init"]==digest(B/"vm/init")==
            "3f4d5a3930b82d2369a93625f3d9abd34723d54d27527c5537afcc4e0b026eb7","different VM")
    vm_identity(guest)
    normal={}
    rows={}
    for case,(tls,permits) in CASES.items():
        folder=B/case
        obs=read(folder/"result.json")
        raw=checked(folder/"serial.log",obs["serial_sha256"]).decode(errors="replace")
        require((obs["case"],obs["tls"],obs["permit_count"])==(case,tls,permits)
                and obs["done"] is (case=="normal") and obs["vm"] is True and obs["physical"] is False
                and obs["initramfs"]==guest["initramfs"] and obs["kernel"]==guest["kernel"] and
                obs["steps"]==len(list(folder.glob("step-*.json"))) and raw.count("VM_GUARD intercepted ")==1
                and (folder/"done.json").exists()==(case=="normal"), "case evidence: "+case)
        if case in ("normal","service-stop"):
            normal[case]=service(folder,obs,raw,case=="normal")
        if case!="normal":
            require("LOSS_" not in raw, "unexpected injection")
        else:
            normal["guard_loss"]=trace(raw,True)
        rows[case]=pin(folder/"result.json")
    d=OUT/"control/build/normal"
    ctrl=read(d/"result.json")
    require(ctrl["case"]=="normal" and ctrl["initramfs"]==digest(old/"build/vm/init.cpio.gz") and
            ctrl["done"] is ctrl["vm"] is ctrl["read_only_seal"] is ctrl["disabled_verified"] is True and
            ctrl["physical"] is False and ctrl["kernel"]==guest["kernel"],"control carrier")
    text=checked(d/"serial.log",ctrl["serial_sha256"]).decode(errors="replace")
    normal["control"]=dict(**trace(text,False),**service(d,ctrl,text,True))
    rows["control"]=pin(d/"result.json")
    probe=OUT/"probe1"
    result=read(probe/"result.json")
    require(set(result["artifacts"])=={"vm.log","owner.inc","probe.c","init"} and
            all(digest(probe/k)==v for k,v in result["artifacts"].items()) and
            (probe/"probe.c").read_bytes()==(HERE/"probe.c").read_bytes() and
            (probe/"owner.inc").read_text() in guardian() and 900<=result["without_D_ms"]<1700
            and (probe/"vm.log").read_text().splitlines()==[
                "boundaries passed","control returned","stale returned","malformed returned",
                "without D wait_ms="+str(result["without_D_ms"]),"unready refused","N9 end"],"isolated probe")
    rows["late_failure"]=late_failure()
    rows["independent"]=pin(probe/"result.json")
    return normal,rows


def seal():
    require(__debug__ and not (LAB/"delivery.json").exists() and not (LAB/"qualification.json").exists(),
            "new qualification only")
    normal,rows=virtual()
    data,tests=board_check()
    proof=dict(schema="fyg8-v2-loss-offline-qualification-1",predecessor=data["predecessor"],
               status="H0_ONLY",ap=data["ap"],virtual=normal,records=rows,loader=tests,
               sources=[pin(HERE/name) for name in ("loss_build.py","interruption.inc","complete.inc","probe.c","probe.py","verify.py")],
               changed=[pin(B/p) for p in ("board/owner.c","io/io.c")],
               tls="LOCAL_TLS13_MUTUAL",authority=False,device_actions=0)
    q=publish(LAB/"qualification.json",proof)
    ref=publish(LAB/"delivery.json",dict(data,qualification=q,qemu=list(rows.values())))
    print("H0 sealed",ref["sha256"])


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1:]==["--seal"]:
        seal()
    elif sys.argv[1:]==["--vm"]:
        print(virtual()[0]["guard_loss"])
    elif sys.argv[1:]!=["--board"]:
        raise SystemExit("expected --vm, --board or --seal")
