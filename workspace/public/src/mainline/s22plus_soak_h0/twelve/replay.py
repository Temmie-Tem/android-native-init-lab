"""Read-only receipt replay for the isolated QEMU harness. No hardware proof."""
import hashlib
import json
from pathlib import Path
import re
import uuid
import sys

if __package__:
    from . import build_long as build, evidence, wire, plan
else:
    import build_long as build
    import evidence
    import wire
    import plan
from s22plus_native_records_v3 import read, verify
from mainline.s22plus_wdt_h0 import watchdog_owner as wd
from mainline.s22plus_wdt_h0.session.idle_report import calibration
from mainline.s22plus_native_data_backup_h0.receive_tls import verify_route_signature
from cryptography import x509
from cryptography.hazmat.primitives import hashes
import device_action_raw_capture_v1 as raw
import s22plus_autonomous_inspect_v1 as inspect

require=wire.require


# Pre-log-budget VM images, never valid for a full trial.
EARLIER=frozenset((
    "e25568bef2a529cdddaecba97b8e27e5e38baae077b603b3853860d7d6d8df78",
    "af50f88b523891c3645a4f27a2236ab234987ff34e100d793b5ba1278cf9ae07",
    "0df9ede9fa1aef2c79082c04655700a76ae87a007c350a196e3f75dfc8edf479",
    "4f43dc1bc431d2d6ab9f6cef37f093ce50d5cde6e7238aaa1ee0ca0be82252c0",
    "aa9881d546b80ba6052f5e1c4d233251d80b56b907fedb4a5d06bfe9e969e89d",
    "68ab5f1bf9e8b5d6e510aae050bfa2090b416f15a7b03da0256e9d101eecb108",
    "92611fd1fad081343e9b50e521d4c478d7b669c7e4b32122a848dba51f95378a",
))


def receipt_spacing(profile,image,intent):
    if image in EARLIER:
        require(profile.name in ("check","edge") and "interval_ns" not in intent,"wrong earlier receipt")
        return plan.LEGACY_NS
    require(type(intent.get("interval_ns")) is int and intent["interval_ns"]==plan.GET_NS,
            "missing or incorrect pacing")
    return plan.GET_NS


def auth(root,d,info,members):
    from mainline.s22plus_root_handoff_h0 import apt_wire
    permit=read(d/"consumed.json")
    grant=read(d/"switch-consumed.json")
    require(permit["boot"]==grant["boot"] and permit["task"]==grant["task"]==
            (root/"vm/keys/binding").read_bytes().hex() and
            permit["image"]==grant["image"]==info["initramfs"],"wrong binding")
    for name,path in (("identity/binding","binding"),("identity/server.crt","server.crt"),
                      ("wifi.key","wifi.key")):
        require(members[name]==(root/"vm/keys"/path).read_bytes(),"archive credential mismatch")
    ticket=verify(grant["received"])
    request=read(ticket)
    verb,boot,nonce,task,body=apt_wire.request(members["wifi.key"],bytes.fromhex(request["packet"]))
    stage,ms,purpose=apt_wire.PROGRESS_BODY.unpack(body)
    require(ticket==d/f"switch-{nonce.hex()}-received.json" and verb==apt_wire.PROGRESS and
            nonce.hex()==grant["nonce"] and task.hex()==grant["task"] and
            str(uuid.UUID(bytes=boot))==grant["boot"] and request["at"]<=grant["at"] and
            stage==1 and purpose==wd.PURPOSE and 32000<=ms==grant["guest_ms"]<105000 and
            request["station"]=="192.168.73.51" and 0<request["port"]<65536,"switch receipt")
    receipt=verify(permit["hello"])
    hello=read(receipt)
    b=bytes.fromhex(hello["hello"])
    route=permit["route"]
    cert=x509.load_pem_x509_certificate((root/"vm/keys/server.crt").read_bytes())
    require(len(b)>973 and len(b)==973+b[972] and b[:8]==b"W12HEL01" and
            b[8:40].hex()==permit["task"] and b[40:72].hex()==route["nonce"] and any(b[72:104]) and
            b[104:140].decode()==route["boot_id"]==permit["boot"] and
            b[140:972].hex()==route["raw"] and b[973:].hex()==route["signature"] and
            cert.fingerprint(hashes.SHA256()).hex()==route["peer"] and
            hashlib.sha256(b).hexdigest()==permit["context"] and receipt==d/("hello-"+route["nonce"]+".json") and
            grant["at"]<=hello["at"]<=permit["at"],"wrong TLS evidence")
    verify_route_signature(cert,route)
    return permit,grant


def actions(d,serial,row,permit,end,case):
    normal=case=="normal"
    active=re.findall(r"BASE_CHECK stage=12 step=(\d+) ok=1 errno=0 ms=(\d+) value=0 (\d+) (\d+) 0\r?\n",serial)
    disabled=re.findall(r"BASE_CHECK stage=15 step=0 ok=1 errno=0 ms=(\d+) value=0 0 0 0\r?\n",serial)
    n=len(active)
    parked=case in ("late-stop","silent")
    require(1<n<plan.MAX_STEPS and row["active_checks"]==n==serial.count("BASE_CHECK stage=12 ")
            and len(disabled)==serial.count("BASE_CHECK stage=15 ")==int(not parked) and
            row["disabled_verified"] is (not parked),
            "watchdog state")
    for i,(k,t,f,age) in enumerate(active):
        require(int(k)==i and int(f) in (1,0x80000001) and int(age)<1000 and
                (4000<=int(t)-int(active[i-1][1])<15000 if i else 32000<=int(t)<140000),
                "invalid ping")
    if parked:
        require(serial.count("METER_PARK ")==1 and "METER_PARK quiet=1 pending=0 fault=0" in serial
                and "BASE_DISARMED" not in serial and
                serial.rindex("BASE_CHECK stage=12 ")<serial.index("METER_PARK "),"missing protective park")
    else:
        require("METER_PARK" not in serial and int(disabled[0])>=int(active[-1][1]) and
                serial.rindex("BASE_CHECK stage=12 ")<serial.index("BASE_CHECK stage=15 ")<
                serial.index("BASE_DISARMED release="),"disarm ordering")
    require(not (d/"session-lost.json").exists() and
            (d/"done.json").exists()==normal and (d/"stop.json").exists()!=normal and
            row["done"] is normal and row["tls"]==("completed" if normal else "stopped"),
            "conflicting terminal records")
    count=n+int(not normal)
    paths=sorted(d.glob("step-*.json"))
    require(count==row["steps"] and paths==[d/f"step-{i:08x}.json" for i in range(count)],
            "decision holes")
    stop=end
    if not normal:
        event=read(d/"stop.json")
        stop=event["at"]
        require(event["reason"]==("LAN failure" if case=="silent" else "VM stop") and permit["at"]<=stop<end,"wrong stop")
    last=permit["at"]
    steps=[]
    for i,path in enumerate(paths):
        item=read(path)
        at=item["at"]
        require(type(at) is int and type(item["step"]) is int and item["step"]==i and
                item["context"]==permit["context"] and (at<stop)==(i<n) and
                item["decision"]==("CONT" if i<n else "STOP") and last<=at<end and
                at-last<15*plan.NS,"bad control timing or response")
        steps.append(item)
        last=at
    wd._panel_receipt(d,permit,steps,end)
    require(wd._panel_completed(d),"panel response")
    if case=="late-stop":
        require(n==161 and int(active[-1][1])>825000,"did not exceed fallback")
    return steps


def shutdown(serial,case,p,row):
    normal=case=="normal"
    items=["BASE_SERVICE ","VM_RELEASE B 0 0","BASE_DISARMED release="+str(int(normal)),
           "BASE_SEALED disarm_received="+str(int(normal)),"VM_GUARD intercepted ms="]
    if case in ("late-stop","silent"):
        items[1:3]=["METER_PARK quiet=1 pending=0 fault=0","VM_RELEASE B 0 0"]
    elif not normal:
        items[1],items[2]=items[2],items[1]
    require(all(serial.count(s)==1 for s in items) and all(serial.index(a)<serial.index(b)
            for a,b in zip(items,items[1:])) and not any(s in serial for s in
            ("BASE_STOP ","BASE_ABORT ")),"release order")
    guard=int(re.search(r"VM_GUARD intercepted ms=(\d+)\r?\n",serial)[1])
    limits=p.limits()
    marks=[int(t) for t in re.findall(r"BASE_CHECK stage=(?:12|15) step=\d+ ok=1 errno=0 ms=(\d+) ",serial)]
    require(marks and 60000<=guard<1000*limits["fallback"] and max(marks)<=guard and
            serial.count("VM_GUARD ")==serial.count("BASE_SEALED ")==serial.count("VM_RELEASE ")==1 and
            serial.count("BASE_DISARMED ")==int(case not in ("late-stop","silent")),"guardian time or duplicate receipt")
    window=re.findall(r"BASE_WINDOW complete_ms=(\d+)\r?\n",serial)
    require(len(window)==serial.count("BASE_WINDOW ")==int(normal),"unexpected window marker")
    if normal:
        require(int(window[0])==row["service_window_ms"] and
                serial.index("BASE_SERVICE ")<serial.index("BASE_WINDOW ")<serial.index("VM_RELEASE "),
                "service window discrepancy")
    else:
        require(row.get("service_window_ms") is None,"spurious window")
    transitions=re.findall(r"S12 timers switched ms=(\d+) limit=(\d+)",serial)
    gauges=re.findall(r"VM_GAUGE n=1 ms=(\d+)\r?\n",serial)
    require(serial.count("S12 timers switched")==len(transitions),"duplicate timer transition")
    if case!="service-stop":
        require(len(gauges)==serial.count("VM_GAUGE ")==len(transitions)==1 and
                60000<=int(gauges[0])<=int(transitions[0][0])<min(120000,guard) and
                int(transitions[0][1])==1000*limits["fallback"] and
                serial.index("VM_GAUGE n=1 ")<serial.index("S12 timers switched")<
                serial.index("VM_RELEASE B 0 0"),"timer switch")
    else:
        require(not transitions and guard<165000,"unexpected extension before stop")
    if not normal:
        require("BASE_WINDOW complete_ms=" not in serial,"stop reported completed")
    return guard


def ssh_proof(d,first,permit,steps):
    fixture=build.base.R4/"service-input.json"
    expected=json.loads(build.checked(fixture.resolve(strict=True),"23e4ef50b8a82e4d63d90baad19a00c826c596ddb30391097c5aae5a7764143b"))["token"]
    found=sorted(d.glob("perf-ssh-*/result.json"))
    require(found==[d/f"perf-ssh-{i:02d}/result.json" for i in range(first,first+10,2)],"missing ssh probes")
    for j,path in enumerate(found):
        record=read(path)
        i=first+2*j
        require(record["status"]=="VERIFIED" and record["step"]==i and
                record["context"]==permit["context"] and
                steps[i]["at"]<=record["started"]<=record["finished"]<steps[i+1]["at"],"SSH timing")
        receipt=verify(record["capture"])
        require(receipt.is_relative_to(path.parent),"SSH capture location")
        handle=raw.load_handle(receipt)
        raw.require_success(handle)
        require(raw.read_stdout(handle,maximum=2048)==
                ("1000\n1000\n"+permit["boot"]+"\n"+expected+"\n").encode(),"SSH binding")
    return read(found[0])["finished"]


def check_clock(origin,steps,serial,load,lan,p):
    """VM-only corroboration of the host interval with the guest boot clock.

    Allow one second for handshakes, scheduling and rounding, the same
    margin used at both HTTP boundaries. Neither a shifted final report
    nor a temporary drift may be repaired by fitting a fresh time offset.
    """
    timestamps=[int(x) for x in re.findall(
        r"BASE_CHECK stage=12 step=\d+ ok=1 errno=0 ms=(\d+) ",serial)]
    require(len(timestamps)==len(steps)>1 and type(origin) is int and origin>0,"missing clock samples")
    offsets=[s["at"]-ms*1_000_000 for s,ms in zip(steps,timestamps,strict=True)]
    high=max(origin,max(offsets))
    low=min(origin,min(offsets))
    require(high-low<plan.NS,"inconsistent host and guest elapsed time")
    # Reconstruct the precise central interval reduced by http_summary.
    first=load["first"]+1
    offset=load["meters"][0][0]
    lower=max(lan["first_request"],steps[first+1]["at"]+(load["start"]-offset)*1_000_000+plan.NS)
    upper=min(lan["last_end"],steps[first]["at"]+(load["end"]-offset)*1_000_000-plan.NS)
    width=p.overlap*plan.NS
    start=lower+(upper-lower-width)//2
    require(upper-lower>=width and high+load["start"]*1_000_000+plan.NS<=start and
            start+width<=low+load["end"]*1_000_000-plan.NS,"central interval outside observed CPU bounds")
    return dict(pairs=len(steps),offset_span_ns=high-low,
                start_margin_ns=start-(high+load["start"]*1_000_000),
                end_margin_ns=low+load["end"]*1_000_000-start-width)


def verify_case(root,case):
    root=root.resolve()
    require(root.is_relative_to(build.ROOT.resolve()) and case in ("service-stop","late-stop","normal"),
            "VM case only")
    info=read(root/"vm/build.json")
    p=plan.Plan(info["profile"])
    d=root/case
    row=read(d/"result.json")
    require(info["vm"] and not info["physical"] and info["wire"]=="S12-v2" and
            not info["sealed"] and not info["device_actions"] and not info["authority"] and
            row["vm"] and not row["physical"] and row["watchdog"]=="modeled" and
            info["kernel"]==row["kernel"]==build.KERNEL_SHA and row["initramfs"]==info["initramfs"] and
            row["case"]==case and row["permit_count"]==1
            and row["ssh_http_verified"] and row["read_only_seal"],"VM result mismatch")
    archive=build.checked(root/"vm/init.cpio.gz",info["initramfs"])
    entries,_=inspect.initramfs_entries(archive)
    members={e["name"]:e["data"] for e in entries}
    require(len(members)==len(entries) and "g0q_ml030.ko" not in members and
            "fixture.ko" in members and "disk.ko" in members,"VM archive layout")
    for name,sha in info["components"].items():
        require(hashlib.sha256(members[name]).hexdigest()==sha,"VM component")
    serial=build.checked(d/"serial.log",row["serial_sha256"]).decode(errors="replace")
    permit,grant=auth(root,d,info,members)
    limit=wd.service_end(d)+p.delta*plan.NS
    steps=actions(d,serial,row,permit,limit,case)
    guard=shutdown(serial,case,p,row)
    result=dict(stage="H0_VM",hardware=False,device_actions=0,authority=False,
                profile=p.name,case=case,init=info["components"]["init"],image=info["initramfs"],
                serial=row["serial_sha256"],guard_ms=guard,steps=len(steps),done=case=="normal")
    if case!="normal":
        require(not any((d/name).exists() for name in ("idle.json","terminal.bin")),
                "unexpected output on stop")
        return result
    done=read(d/"done.json")
    frame=read(d/"idle.json")
    require(done["steps"]==frame["steps"]==len(steps) and steps[-1]["at"]<=done["at"]<limit
            and frame["context"]==permit["context"] and verify(frame["frame"])==d/"terminal.bin",
            "invalid final report")
    body=wire.replay((d/"terminal.bin").read_bytes(),bytes.fromhex(permit["context"]),len(steps))
    require(hashlib.sha256(body).hexdigest()==frame["raw_sha256"],"payload mismatch")
    load=evidence.trace(body,p,len(steps),calibration())
    conversion=int(re.search(r"VM_GAUGE n=1 ms=(\d+)",serial)[1])
    switched=int(re.search(r"S12 timers switched ms=(\d+)",serial)[1])
    require(load["meters"][0][1]<=conversion<=switched<=load["start"] and
            load["end"]<=load["start"]-16000+row["service_window_ms"]+500 and
            load["end"]<=load["window"]+row["service_window_ms"]<=guard and
            load["window"]+row["service_window_ms"]<p.limits()["service"]*1000,
            "inconsistent service or timer chronology")
    mark=read(d/"perf-start.json")
    first=mark["step"]
    require(first==load["first"]+1 and mark["context"]==permit["context"] and
            steps[first-1]["at"]<=mark["at"]<=steps[first]["at"] and
            load["meters"][-1][1]<=guard<load["meters"][-1][1]+90000 and
            row["service_window_ms"]>=(p.seconds+32)*1000,"load timing")
    sent=ssh_proof(d,first,permit,steps)
    intent,summary=read(d/"lan-intent.json"),read(d/"lan-result.json")
    spacing=receipt_spacing(p,info["initramfs"],intent)
    path=verify(summary["samples"],maximum=plan.LAN_LIMIT*evidence.LAN.size)
    require(path==d/"lan-samples.bin" and summary["status"]=="ENDED" and
            intent["step"]==summary["step"]==first and intent["seconds"]==p.seconds and
            intent["context"]==summary["context"]==permit["context"] and
            intent["image"]==permit["image"] and intent["interface"]=="aptlan0" and
            intent["peer"]==[read(verify(grant["received"]))["station"],8080] and
            intent["expected"]==hashlib.sha256(permit["boot"].encode()+b"\n"+b"Z"*(65536-37)).hexdigest(),
            "LAN binding")
    ack=steps[first]["at"]
    following=steps[first+1]["at"]
    offset=load["meters"][0][0]
    lan=evidence.http_summary(path.read_bytes(),permit["boot"],p,
        following+(load["start"]-offset)*10**6+plan.NS,ack+(load["end"]-offset)*10**6-plan.NS,
        spacing=spacing)
    require(lan["raw_count"]==summary["count"] and ack<=sent<=lan["first_request"] and
            lan["last_end"]<=summary["ended"]<intent["deadline"]<=ack+(p.seconds+18)*plan.NS and
            summary["ended"]<done["at"] and 0<following-ack<8*plan.NS,"LAN period")
    origin=read(verify(grant["received"]))["at"]-grant["guest_ms"]*1_000_000
    clocks=check_clock(origin,steps,serial,load,lan,p)
    result.update(cpu=load,lan=lan,pages=plan.PAGES,interval_ns=spacing,clocks=clocks)
    return result


if __name__=="__main__":
    print(json.dumps(verify_case(Path(sys.argv[1]),sys.argv[2]),indent=2))
