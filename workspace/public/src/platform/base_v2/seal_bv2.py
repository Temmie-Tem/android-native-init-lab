"""Reconstruct the private BV21 delivery and emit an inert catalog proposal."""
import hmac
import ipaddress
import json
import os
import re
import sys
import uuid

from provision import EARLY, BOARD_SECONDS, DEST, HERE, LAB, SK, base, l1, pin, publish, read, require, sha, verify, configure
from external import MAIN, prior, registry
from carrier import WORK, pkg, runtime, copy_private
import bv21
import classify
import station_vm as sta
import qualify_ram
import panel_refusal
import s22plus_bv2_layout_v1 as layout
from l1_vm import check_time


def single(directory, pattern):
    path,=directory.glob(pattern)
    require(path.resolve(strict=True)==path,"indirect private evidence")
    return path


def repeat(source, rebuilt):
    original=read(verify(source))
    current=read(verify(rebuilt))
    # Permit changes to VM-only harness source after first compilation
    # only if the generated inputs AND both whole archives still match.
    for item in current["sources"]:
        verify(item)
    for key in ("vm","credentials","kernel","dtb","wire","scale","duration","generated",
                "files","init","archive","transport","donor","layout_donor"):
        require(current[key]==original[key],"different repeat "+key)
    for ref in (source,rebuilt):
        root=verify(ref).parent
        for name,digest in current["generated"].items():
            require(sha(root/name)==digest,"changed rendered input")
        require(sha(root/"init.cpio.gz")==current["archive"] and
                sha(root/"init")==current["init"],"changed archive or init")


def replay(name,repeat_dir,seconds,scale):
    trial=single(LAB/name,"trial-*")
    ref=pin(trial/"verified.json")
    data=read(verify(ref))
    src=verify(data["source"]).parent
    rebuilt=pin(LAB/repeat_dir/"build-sk02.json")
    repeat(data["source"],rebuilt)
    info=read(verify(rebuilt))
    require(info["vm"] and info["credentials"]=="PUBLIC_VM" and info["wire"]=="BV21"
            and info["scale"]==scale and info["duration"]==seconds and info["kernel"]==sha(l1.IMAGE)
            and data["elapsed"]>=seconds/scale and data["probe_sha256"]==sha(SK/"probe.py")
            and data["classifier_sha256"]==sha(SK/"classify.py") and data["vm"]
            and not data["authority"] and not data["device_actions"],"VM inputs")
    verify(data["observer"])
    owner=read(trial/"owner.json")
    config=dict(sta.config(src),lan_plan=owner["network"],variant="BV21",study=registry.BV2_ID)
    station=sta.station.decode(trial,config,owner,virtual=True)
    require(station==data["station"] and len(station["events"])==27 and station["send_accepted"]
            and owner["fixture"]==info["archive"],"station trace")
    frame=read(trial/"vm-frame.json")
    expected=bytes.fromhex(read(verify(station["events"][-1]["ref"]))["body"])[10:]
    raw=bytes.fromhex(frame["raw"])
    addr=str(ipaddress.IPv4Interface(owner["network"]["host"]).ip+50)
    sta.station.check_packet(config,station["boot"],raw,addr,expected)
    require(raw in (trial/"lan.pcap").read_bytes() and frame["expected"]==expected.hex(),"LAN frame")
    boot=uuid.UUID(station["boot"]).bytes
    key=hmac.digest(verify(config["wifi_key"]).read_bytes(),b"SK02"+boot,"sha256")
    events=[json.loads(line) for line in verify(data["trace"]).read_bytes().splitlines()]
    decoder=classify.Replay(events,scale,permit_seconds=100,key=key)
    decoder.protocol=bv21.Service
    report=decoder.assess(seconds)
    note=sta.station.verify_shutdown(config,trial,owner,station,virtual=True)
    require(report==data["report"] and report["end"]==seconds and decoder.ring.boot==boot
            and report["verdict"]==("HEALTHY_12H" if seconds==43200 else None)
            and report["samples"]==seconds//30+1 and report["elapsed_s"]>=seconds/scale
            and report["counts"]==dict(A=1,H=seconds//60+1,S=seconds//60+1,U=seconds//300+1,W=0)
            and data["shutdown"]==note and note["kicks"]>=report["kicks"]
            # Both the shutdown datagram and ring BOOTTIME are sampled
            # from the kernel, outside the modeled supervisor clock.
            and 0<=(note["ms"]-report["boot_ms"])*scale<20000,
            "schedule or shutdown mismatch")
    rows=decoder.ring.rows
    if scale==1:
        bv21.validate(rows)
    else:
        require(all(25000<=(b["gauge_ms"]-a["gauge_ms"])*scale<=35000
                    for a,b in zip(rows,rows[1:])), "model acquisition cadence")
    log=verify(data["console"]).read_bytes()
    mux_trial(log.decode().replace("\r\n", "\n"), "open", station["early_mux"])
    stages=[b"VM COM_USB",b"L1 nft rc=0",b"BV21 route accepted",b"SOAK VM listening",b"SOAK wire ready",
            b"BASE_V2 panel DONE 4/4",b"SOAK long ",b"SOAK stopped reason=0 disarm=0",
            f"SOAK return active=1 armed=0 rows={len(rows)} ".encode()]
    require(all(log.count(k)==1 for k in stages) and
            [log.index(k) for k in stages]==sorted(log.index(k) for k in stages),"return order")
    start,=re.findall(rb"SOAK long (\d+)",log)
    end,=re.findall(rb"SOAK return active=1 armed=0 rows=\d+ ms=(\d+)",log)
    require((scale==40 or int(end)<1949000) and 60000<=int(start)<105000 and
            seconds*1000<=int(end)-int(start)<seconds*1000+20000,"supervisor clock")
    return ref,rebuilt


def ram(mode,board):
    ref=pin(single(LAB/("guard-"+mode),"*/qualification.json"))
    guard=read(verify(ref))
    root=verify(ref).parents[1]
    require(sha(root/"inputs/ram_guard.h")==sha(board/"ram_guard.h") and
            sha(root/"inputs/guard.h")==sha(qualify_ram.SOAK/"guard.h")
            and all(sha(base.ROOT/k)==v for k,v in guard["source"].items())
            and guard["mode"]==mode and guard["raw"]==sha(verify(ref).parent/"serial.log")
            and not guard["device_actions"] and not guard["device_authority"],"guard evidence")
    result=qualify_ram.verify((verify(ref).parent/"serial.log").read_bytes(),mode=="user")
    require(all(result[k]==guard[k] for k in result),"RAM outcomes")
    return ref


def mux_trial(console, initial, signed=None):
    """Compare the modeled bus attempts with the production BV21 decoder."""
    from s22plus_early_station_v1 import early_receipt
    from mainline.s22plus_canary_h0.max77705_route_record import OPEN, COM_USB
    state = {"open": OPEN, "usb": COM_USB}[initial]
    raw, = re.findall(r"^VM receipt ([0-9a-f]{1664})$", console, re.M)
    receipt = early_receipt(bytes.fromhex(raw))
    require(receipt["fsa_mask"]==7 and receipt["io_errors"]==3 and receipt["old_aggregate_veto"],
            "virtual FSA faults missing")
    if signed is not None:
        require(receipt==signed, "signed decision differs from early VM receipt")
    observed = {k:receipt[k] for k in ("initial","pre_read","writes")}
    require(observed == dict(initial=state, pre_read=state, writes=int(state==OPEN))
            and console.count("VM COM_USB") == observed["writes"]
            and console.index("VM receipt ") < console.index("L1 nft rc=0"),
            "wrong VM mux state, write count or ordering")
    if observed["writes"]:
        require(console.index("VM COM_USB") < console.index("VM receipt "), "late VM mux write")
    return observed


def refusals(real, spent_usb, spent_open, panel):
    trial = read(verify(real))
    source = trial["source"]
    original = pin(verify(real).parent/"route-consumed.json")
    permit = read(verify(original))
    require(permit["virtual"] and permit["boot"]==trial["station"]["boot"]
            and permit["owner"]["fixture"]==read(verify(source))["archive"], "wrong VM permit")
    boots = {permit["boot"]}
    mux = dict(first=mux_trial(verify(trial["console"]).read_text(), "open"))
    refs = {}
    for label,case in (("usb",spent_usb), ("open",spent_open), ("panel",panel)):
        ref=pin(LAB/case/"refusal.json")
        data=read(verify(ref))
        require(data["source"]==source and data["vm"] and not data["device_actions"]
                and not data["authority"] and verify(data["console"]).is_relative_to(LAB/case),
                "different refusal fixture")
        log=verify(data["console"])
        if label=="panel":
            panel_refusal.verify_stop(log.read_bytes())
        else:
            reentry = read(LAB/case/"reentry.json")
            require(reentry["initial"]==label and reentry["original"]==original
                    and reentry["spent"]==pin(LAB/case/"route-consumed.json")
                    and read(verify(reentry["spent"]))==permit and reentry["boot"] not in boots,
                    "different spent permission or duplicate boot")
            boots.add(reentry["boot"])
            lines=log.read_text()
            require(data["result"]=="SPENT_REFUSED" and "SOAK return active=0 armed=0 rows=0" in lines
                    and not any(k in lines for k in ("route accepted","SOAK VM listening","SOAK long ")),
                    "spent re-entry")
            mux[label]=mux_trial(lines,label)
        refs[label]=ref
    return refs,mux


def predecessor():
    parent=MAIN/registry.BV2_PRIOR_OWNER/"task-1"
    task=pin(parent/"task.json")
    closed=pin(parent/"closed.json")
    previous=read(verify(closed))
    require(closed["sha256"]==registry.BV2_PRIOR_CLOSED and previous["task"]==task
            and previous["terminal_state"]=="ANDROID_CLOSED_HEALTHY",
            "wrong rev169 closure")
    require(task["sha256"]==registry.BV2_PRIOR_TASK,"wrong BV21 task")
    image=read(verify(task))["N"]
    row=registry.bv2_prior(MAIN)
    require(image["schema"]==registry.BV2_PRIOR_SCHEMA and
            image["qualification"]["sha256"]==row["seal"]==registry.BV2_PRIOR_SEAL
            and image["ap"]["sha256"]==row["ap"],"wrong BV21 predecessor")
    old=read(verify(image["qualification"]))
    identity=prior()
    require(old["ap"]==image["ap"] and old["boot"]["sha256"]==row["boot"]
            and old["after"]==row["after"] and old["variant"]=="BV21"
            and all(old[k]==identity[k] for k in ("wifi_key","credentials","network")),
            "wrong SK02/BV21 ancestry")
    return old


def layout_evidence(carrier, vm, extra, cases, old):
    # Compare the actual archives used by the accepted trials to final AP
    # bytes, including all symlinks and libraries, not rendered source trees.
    report=layout.final_ap(carrier)
    def archive(value):
        return verify(value["runtime_sources"]["initramfs"],maximum=layout.LIMIT).read_bytes()
    # Re-encode the sole permitted member delta, including metadata/order.
    # This also rejects any other change that happens to pass the ELF walk.
    expected=base.sk.unpack(archive(old))
    init=verify(carrier["runtime_sources"]["init"])
    require(sha(init)=="004adcd67d18cb0dbbbaa78665feb4aec1b958b7b4a24320bd3424573b42a5bd"
            and carrier["runtime_sources"]["kernel"]["sha256"]==registry.ACM_KERNEL,
            "not the ACM overlay")
    expected["init"]=(init.read_bytes(),*expected["init"][1:])
    require(base.sk.archive(expected)==archive(carrier),"non-PID1 change to board archive")
    result=dict(board=report,checks={},prior=old["runtime_sources"]["initramfs"],
                sources=[pin(HERE/k) for k in ("qualification.py","refusals.py","layout_cases.py",
                         "layout_net_init.c","l1_vm_net.c","l1_vm.py","ram_cases.py")])
    sources={key:read(verify(pair[0]))["source"] for key,pair in vm.items()}
    sources["binding"]=extra["source"]
    for key,ref in sources.items():
        source=verify(ref)
        raw=(source.parent/"init.cpio.gz").read_bytes()
        result[key]=layout.match_vm(report,raw,read(source)["archive"])
    for mode,folder in zip(("network","missing","reject"),cases,strict=True):
        ref=pin(LAB/folder/"result.json")
        case=read(verify(ref))
        require(case["mode"]==mode and case["source"]==sources["realtime"]
                and case["authority"] is False and case["device_actions"]==0
                and case["kernel"]==carrier["runtime_sources"]["kernel"]["sha256"]
                and case["archive"]==sha(LAB/folder/"init.cpio.gz"),"layout case identity")
        log=verify(case["console"]).read_text()
        if mode=="network":
            require(case["rules"]==read(verify(carrier["build"]))["files"]["l1.nft"]
                    and "L1 network PASS\n" in log and case["result"]==check_time(log),"packet evidence")
        else:
            symptom="exec /l1-filter errno=2" if mode=="missing" else "L1 nft rc=-1"
            require(case["result"]=="UNARMED_RETURN" and symptom in log and
                    "SOAK return active=0 armed=0 rows=0 " in log and
                    not any(k in log for k in ("BV21 route accepted","SOAK VM listening","SOAK long ")),
                    "early refusal evidence")
        result["checks"][mode]=ref
    return result


def seal(real,model,spent_usb,spent_open,panel,board_again,real_again,model_again,binding_trial,network,missing,reject):
    require(EARLY and BOARD_SECONDS==registry.BV2_SECONDS,"select BV2_ACM=1 and BV2_EARLY=1")
    cases=(network,missing,reject)
    for name in (real,model,spent_usb,spent_open,panel,board_again,real_again,model_again,binding_trial,*cases):
        require(name and "/" not in name and name not in (".",".."), "expected private directory name")
    configure()
    original=pin(WORK/"carrier.json")
    carrier=read(verify(original))
    board=DEST/board_again
    repeat(carrier["build"],pin(board/"build-sk02.json"))
    expected=runtime(board)
    require({k:v["sha256"] for k,v in expected.items()}==
            {k:v["sha256"] for k,v in carrier["runtime_sources"].items()},"different carrier")
    for item in carrier["loader"]+[carrier["source"]]:
        verify(item)
    # An offline transport receipt must name the final execution path.
    # It is pinned separately in the reviewed catalog before preparation.
    require(carrier["odin"] is None and carrier["isolation"] is None, "foreign parse")
    require(pkg.member_receipt(carrier["ap"])==carrier["member"],"member drift")
    scan=pin(DEST/"review-inputs/mechanical.json")
    audit=read(verify(scan))
    require(audit["carrier"]==original and not audit["report"]["failed"] and
            audit["report"]["mechanical"]==["payload_only_boot","boot_binding","block_references","module_allowlist"] and
            len(audit["report"]["unknown_modules"])==2 and
            all(c["result"]=="PASS" for c in audit["report"]["classes"][:4]) and
            audit["report"]["ap_sha256"]==carrier["ap"]["sha256"],"denylist input")
    guards=[ram(mode,board) for mode in ("standalone","user")]
    vm=dict(realtime=replay(real,real_again,1800,1),model=replay(model,model_again,43200,40))
    rejected,mux=refusals(vm["realtime"][0],spent_usb,spent_open,panel)
    bound=pin(single(LAB/binding_trial,"trial-*/verified.json"))
    extra=read(verify(bound))
    require(extra["vm"] is True and not extra["authority"] and not extra["device_actions"]
            and extra["report"]["samples"]==11 and extra["report"]["end"]==300
            and extra["shutdown"]["disabled"] and extra["station"]["events"][1]["stage"]=="confirmed-rfkill-start",
            "missing post-route station confirmation")
    mux_trial(verify(extra["console"]).read_text(), "open", extra["station"]["early_mux"])
    row,_=registry.bv2_catalog(base.ROOT)
    old=predecessor()
    require(old["ap"]["sha256"]==row["after"] and row["state"]=="PENDING_DELIVERY"
            and not any(os.path.lexists(root/registry.BV2_OWNER) for root in (MAIN,base.ROOT)),
            "wrong predecessor or existing owner")
    common=dict(authority=False,device_actions=0,lan_identity=old["lan_identity"],ap=carrier["ap"])
    require(read(verify(common["lan_identity"]))["plan"]==old["lan_plan"] and
            old["network"]==carrier["network"],"station network changed")
    layouts=layout_evidence(carrier,vm,extra,cases,old)
    paths=(*registry.SOAK_SOURCES[1:],registry.SOAK_CATALOG,*registry.BV2_SOURCES[1:])
    # The runner consumes absolute paths in the execution checkout after
    # merge. Derive sizes and digests from the branch being reviewed.
    observer=[dict(pin(base.ROOT/k),path=str(MAIN/k)) for k in paths]
    out=DEST/"sealed"
    out.mkdir(mode=0o700)
    # Stage one self-contained execution bundle, without writing to MAIN.
    # Original evidence keeps its actual H0 paths. Only references to
    # the copies below name the prospective execution checkout.
    def staged(ref):
        path=verify(ref,maximum=layout.LIMIT)
        require(path.parent==out,"foreign staging path")
        return dict(ref,path=str(MAIN/registry.BV2_BASE/path.name))

    def copy(ref,name):
        return staged(copy_private(ref,out/name))

    def record(name,data):
        return staged(publish(out/name,data))

    common["ap"]=copy(carrier["ap"],"AP.tar.md5")
    shipped=dict(carrier,ap=common["ap"],boot=copy(carrier["boot"],"boot.img"),
                 runtime_sources={k:copy(v,k) for k,v in carrier["runtime_sources"].items()},
                 build=copy(pin(board/"build-sk02.json"),"board.json"),original=original)
    records={}
    for label,(ref,rebuilt) in vm.items():
        data=read(verify(ref))
        copies={k:copy(data[k],label+"-"+k) for k in ("trace","console")}
        copies["source"]=copy(rebuilt,label+"-source.json")
        records[label]=record(label+".json",dict(data,**copies,original=ref))
    neg={}
    for label,ref in rejected.items():
        data=read(verify(ref))
        console=copy(data["console"],label+"-console")
        if label!="panel":
            data["reentry"]=copy(pin(verify(ref).parent/"reentry.json"),label+"-reentry.json")
        neg[label]=record(label+".json",dict(data,console=console,original=ref))
    # Bind the reproducible build to the current generator, while retaining
    # the original package/parse provenance and exact delivered AP path.
    exact=record("carrier.json",shipped)
    proof=record("qualification.json",dict(common,schema="BV21",status="H0_ONLY",observer=observer,layout=layouts,
        records=records,refusals=neg,carrier=exact,mechanical=scan,station_check=bound,
        mux_reentry=mux,
        ram=[copy(r,f"ram-{i}.json") for i,r in enumerate(guards)],source=pin(HERE/"seal_bv2.py")))
    value=dict(common,schema="s22plus-ram-soak-v1",variant="BV21",study=registry.BV2_ID,
        station=row["station"],after=row["after"],reference=row["reference"],duration=BOARD_SECONDS,
        port=47649,control_port=48479,qualification=proof,qemu=list(records.values()),
        acm=True,previous_task=registry.BV2_PRIOR_TASK,binding=copy(pin(board/"binding"),"binding"),
        **{k:old[k] for k in ("wifi_key","credentials","lan_plan")},
        **{k:shipped[k] for k in ("boot","member","network","odin","runtime_sources")})
    result=publish(out/"delivery.json",value)
    proposed=publish(out/"catalog.proposed.json",dict(row,state="PENDING_CONTRACT",
        boot=carrier["boot"]["sha256"],ap=carrier["ap"]["sha256"],seal=result["sha256"]))
    print("seal",result["sha256"],"catalog",proposed["sha256"])


if __name__=="__main__":
    os.umask(0o077)
    seal(*sys.argv[1:])
