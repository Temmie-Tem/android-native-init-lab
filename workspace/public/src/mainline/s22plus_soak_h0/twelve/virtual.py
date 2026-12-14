"""Local, disk-read-only QEMU lab. No device transport, external LAN or enrollment."""
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading

if __package__:
    from . import build_long as build, plan, wire, receiver
else:
    import build_long as build
    import plan
    import wire
    import receiver

import vm
from mainline.s22plus_wdt_h0.session.idle_report import calibration
from mainline.s22plus_wdt_h0 import watchdog_owner as w
from s22plus_native_records_v3 import pin, publish, read, verify
require=wire.require


def web(folder,meta,ctx,first,limit,valid,cancel,heartbeat,failed):
    """One paced GET at a time. A gap, receipt failure or expired owner ends the trial."""
    path=folder/"lan-samples.bin"
    count=0
    result=dict(status="INCOMPLETE",step=first,context=ctx.hex())
    try:
        permit=read(folder/"consumed.json")
        grant=read(folder/"switch-consumed.json")
        peer=read(verify(grant["received"]))["station"]
        ssh=read(folder/f"perf-ssh-{first:02d}/result.json")
        wifi=meta["wifi"]
        require(ssh["status"]=="VERIFIED" and ssh["context"]==permit["context"]==ctx.hex()
                and ssh["step"]==first and permit["boot"]==grant["boot"] and
                permit["task"]==grant["task"]==meta["task"] and
                permit["image"]==grant["image"]==meta["image"] and
                wifi["interface"]=="aptlan0" and w._station_ok(meta,peer),"VM service identity")
        budget=plan.Plan(meta["profile"]).counts()
        require(budget["access_log_budget"]+plan.LOG_RESERVE<=plan.LOG_BYTES,"access log exposure")
        start=read(folder/f"step-{first:08x}.json")["at"]
        expected=hashlib.sha256(permit["boot"].encode()+b"\n"+b"Z"*(65536-37)).digest()
        deadline=min(start+(meta["lan_seconds"]+18)*plan.NS,limit-25*plan.NS)

        def guard():
            require(not failed.is_set() and not cancel.is_set() and valid(deadline) and
                    0<=w.clock()-heartbeat[0]<8*plan.NS,"lost LAN owner")

        guard()
        publish(folder/"lan-intent.json",dict(context=ctx.hex(),step=first,image=permit["image"],
                seconds=meta["lan_seconds"],interval_ns=plan.GET_NS,expected=expected.hex(),deadline=deadline,
                interface=wifi["interface"],ifindex=wifi["ifindex"],local=wifi["local"],peer=[peer,8080]))
        earliest=prior=0
        with path.open("xb",buffering=0) as stream:
            synced=w.clock()
            while w._web_slot(earliest,deadline,cancel,guard):
                require(count<budget["raw_get_ceiling"],"HTTP capacity")
                guard()
                require(not prior or w.clock()<prior+plan.NS,"HTTP start gap")
                raw=w._fixed_web(peer,wifi["local"],"aptlan0",wifi["ifindex"],expected,guard,prefix=True)
                require(stream.write(raw)==len(raw),"evidence write")
                begin,_,end,_,_=w.LAN_ROW.unpack(raw)
                count+=1
                require(begin>=earliest and (not prior or prior<=begin<prior+plan.NS),"HTTP interruption")
                earliest,prior=begin+plan.GET_NS,end
                if w.clock()-synced>=5*plan.NS:
                    os.fsync(stream.fileno())
                    synced=w.clock()
            os.fsync(stream.fileno())
        guard()
        result.update(status="ENDED",samples=pin(path,maximum=plan.LAN_LIMIT*w.LAN_ROW.size))
    except Exception as exc:
        failed.set()
        cancel.set()
        result["error"]=type(exc).__name__
    try:
        publish(folder/"lan-result.json",dict(result,count=count,ended=w.clock()))
    except Exception:
        failed.set()
        cancel.set()
        raise


def terminal(tls,folder,sequence,healthy,arrived):
    path=folder/"terminal.bin"
    with path.open("xb",buffering=0) as stream:
        prefix=wire.PAGE
        def take(n):
            nonlocal prefix
            payload=prefix+w._exact(tls,n-len(prefix))
            prefix=b""
            require(stream.write(payload)==len(payload),"short receipt")
            return payload
        record=sequence.finish(take,w.clock,healthy,calibration(),arrived)
        os.fsync(stream.fileno())
    require(healthy() and path.stat().st_size==wire.TOTAL,"late completion")
    publish(folder/"idle.json",dict(record,frame=pin(path)))
    sequence.acknowledge(tls.sendall,w.clock,healthy)
    publish(folder/"done.json",dict(at=w.clock(),steps=sequence.count))


def progress(tls,folder,meta,ctx,valid,event):
    require(meta.get("vm_only") is True and os.environ["OLD_NET"]!=os.readlink("/proc/self/ns/net"),
            "isolated guest required")
    p=plan.Plan(meta["profile"])
    end=min(meta["end_ns"],w.service_end(folder)+p.delta*plan.NS)
    permit=read(folder/"consumed.json")
    require(permit["context"]==ctx.hex() and permit["image"]==meta["image"] and
            permit["task"]==meta["task"],"wrong owner or context")
    sequence=receiver.Sequence(ctx,p,permit["at"],end)
    cancel=threading.Event()
    failed=threading.Event()
    heartbeat=[0]
    worker=None
    first=None
    i=0

    def healthy():
        return not failed.is_set() and not cancel.is_set() and valid(end)

    def save(step,at,choice):
        publish(folder/f"step-{step:08x}.json",dict(step=step,at=at,decision=choice,context=ctx.hex()))

    try:
        while i<plan.MAX_STEPS:
            head=w._exact(tls,8)
            if head==wire.PERF:
                sequence.marker(w._exact(tls,32))
                first=i
                publish(folder/"perf-start.json",dict(step=i,context=ctx.hex(),at=w.clock()))
                head=w._exact(tls,8)
            arrived=w.clock()
            if head==wire.PAGE:
                require(worker and not worker.is_alive() and not failed.is_set() and
                        read(folder/"lan-result.json")["status"]=="ENDED","no finished LAN proof")
                terminal(tls,folder,sequence,healthy,arrived)
                return "completed"
            sequence.request(head,w._exact(tls,36),arrived)
            # The active-stop fixture delays the operator STOP until after the short alarm.
            if not meta.get("late_stop") or i>=161:
                event("step",i)
            with w._lock(folder):
                if failed.is_set() and not (folder/"stop.json").exists():
                    publish(folder/"stop.json",dict(at=w.clock(),reason="LAN failure"))
                go=sequence.decision(w.clock(),healthy(),save,tls.sendall,w.clock,healthy)
            if not go:
                return "stopped"
            heartbeat[0]=w.clock()
            if first is not None and i-first in (0,2,4,6,8) and not failed.is_set():
                def probe_valid(bound):
                    return not failed.is_set() and not cancel.is_set() and valid(bound)
                w._service_probe(folder,meta,ctx,i,end,probe_valid)
                if read(folder/f"perf-ssh-{i:02d}/result.json")["status"]!="VERIFIED":
                    failed.set()
                    cancel.set()
                if i==first and not failed.is_set():
                    worker=threading.Thread(target=web,daemon=True,
                        args=(folder,meta,ctx,first,end,valid,cancel,heartbeat,failed))
                    worker.start()
            i=sequence.count
            if i==1:
                w._panel_read(tls,folder,ctx,end,valid)
                require(w._panel_completed(folder),"panel observation incomplete")
        raise ValueError("Progress capacity exhausted")
    except (OSError,EOFError) as error:
        publish(folder/"session-lost.json",dict(at=w.clock(),steps=i,reason=type(error).__name__))
        return "session-lost"
    finally:
        cancel.set()
        if worker:
            worker.join(3)


def late_vm(root,info,*,interrupt=None):
    """A stop after CPU admission keeps the watchdog armed until guest return.
    Use a dedicated oracle. The pre-admission stop still requires DISABLED.
    """
    from concurrent.futures import ThreadPoolExecutor
    loss=interrupt is not None
    case="silent" if loss else "late-stop"
    p=plan.Plan("check" if loss else "full")
    require(info["profile"]==p.name and info["vm"] is True and not info["physical"] and
            not info["authority"] and not info["sealed"] and not info["device_actions"] and
            (not loss or info.get("dhcp_test") is True),"wrong interruption profile")
    vm.isolated_network()
    start=w.clock()
    x,d=root/"vm",root/case
    d.mkdir(mode=0o700)
    vm.checked(x/"init.cpio.gz",info["initramfs"])
    kernel=vm.session_kernel(info)
    vm.checked(kernel,build.KERNEL_SHA)
    key=(x/"keys/wifi.key").read_bytes()
    meta=dict(variant="SESSION",task=(x/"keys/binding").read_bytes().hex(),image=info["initramfs"],
              wifi=dict(network="192.168.73.0/24",local="192.168.73.1",interface="aptlan0",
                        ifindex=socket.if_nametoindex("aptlan0")),host_boot=w.host_boot(),
              last_permit_ns=start+110*plan.NS,end_ns=start+p.limits()["host"]*plan.NS,
              profile=p.name,vm_only=True,lan_seconds=p.seconds,panel_r4=True,idle_mode="deep",performance="current")
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp,(d/"serial.log").open("xb") as log:
        udp.bind(("192.168.73.1",48479))
        udp.settimeout(65)
        proc=subprocess.Popen(vm.command(x,8,kernel),env=dict(
            LD_LIBRARY_PATH=str(vm.QROOT/"usr/lib/x86_64-linux-gnu"),LANG="C"),
            stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        try:
            packet,(ip,port)=udp.recvfrom(2048)
            require(ip=="192.168.73.51" and w.switch_request(d,meta,key,packet,ip,port,udp)=="grant",
                    "wrong station")
            with ThreadPoolExecutor(max_workers=1) as pool:
                test=(pool.submit(interrupt,proc,d) if loss else pool.submit(vm.probe,proc,d,"service-stop"))
                status=vm.tls(x,d,meta,"normal" if loss else "service-stop")
                require(test.result() and status=="stopped","late stop control")
            require(proc.wait(timeout=22)==0,"guest shutdown failed")
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=5)
    serial=(d/"serial.log").read_text(errors="replace")
    require("METER_PARK quiet=1 pending=0 fault=0" in serial and
            "BASE_DISARMED" not in serial and "BASE_CHECK stage=15 " not in serial and
            "BASE_SEALED disarm_received=0" in serial and "VM_RELEASE B 0 0" in serial and
            "VM_GUARD intercepted ms=" in serial and not (d/"done.json").exists() and
            (d/"service-verified").is_file() and (d/"stop.json").is_file(),"unsafe or unsealed stop")
    result=dict(case=case,vm=True,physical=False,watchdog="modeled",tls=status,
                kernel=info["kernel"],initramfs=info["initramfs"],done=False,
                active_checks=serial.count("BASE_CHECK stage=12 "),disabled_verified=False,
                permit_count=int((d/"consumed.json").is_file()),steps=len(list(d.glob("step-*.json"))),
                read_only_seal=True,ssh_http_verified=True,serial_sha256=build.old.digest(d/"serial.log"))
    n=result["active_checks"]
    require((20<=n<29 if loss else n==161) and result["steps"]==n+1,"wrong stop point")
    publish(d/"result.json",result)
    print("Protected late stop observed, require receipt replay")


def inside(root,case):
    require(os.environ["OLD_NET"]!=os.readlink("/proc/self/ns/net") and
            os.environ["OLD_USER"]!=os.readlink("/proc/self/ns/user") and
            os.geteuid()==0 and len(socket.if_nameindex())==1,"VM namespace required")
    info=read(root/"vm/build.json")
    p=plan.Plan(info["profile"])
    require(info["vm"] and not info["physical"] and not info["authority"] and not info["sealed"]
            and info["wire"]=="S12-v2" and info["cpu"]=="soak12-"+p.name and
            info["kernel"]==build.KERNEL_SHA and info["seconds"]==p.seconds,"wrong VM")
    # Only the child process in the isolated network sees these handler bindings.
    vm.LONG={info["cpu"]:p.seconds}
    if case=="late-stop":
        require(p.name=="full","late stop needs long limits")
    oracle="service-stop" if case=="late-stop" else case
    original=vm.tls
    started=w.clock()
    def guest_tls(x,folder,meta,which):
        require(meta["image"]==info["initramfs"] and meta["lan_seconds"]==p.seconds and
                meta["wifi"]["interface"]=="aptlan0" and which==oracle,"wrong VM session")
        meta.update(vm_only=True,profile=p.name,late_stop=case=="late-stop",end_ns=started+(p.limits()["host"]+30)*plan.NS)
        return original(x,folder,meta,which)
    vm.tls=guest_tls
    w._session_steps=progress
    if case=="late-stop":
        return late_vm(root,info)
    vm.run(root/"vm",root/case,oracle)


def run(root,case):
    root=root.resolve()
    require(__debug__ and root.is_relative_to(build.ROOT.resolve()) and
            case in ("normal","service-stop","late-stop","loss","disconnect","deny","drop","stop","few")
            and not (root/case).exists(),"need unused private VM case")
    if sys.argv[1]=="--child":
        inside(root,case)
        return
    os.umask(0o077)
    p=plan.Plan(read(root/"vm/build.json")["profile"])
    env=dict(os.environ,OLD_NET=os.readlink("/proc/self/ns/net"),OLD_USER=os.readlink("/proc/self/ns/user"),
             HOST_NETWORK=os.readlink("/proc/self/ns/net"))
    subprocess.run(["unshare","--user","--map-root-user","--net","--mount","--pid","--fork",
                    "--mount-proc",sys.executable,"-u",Path(__file__).resolve(),"--child",root,case],
                    env=env,check=True,timeout=p.seconds+230,stdin=subprocess.DEVNULL)


if __name__=="__main__":
    if len(sys.argv)!=3 and not (len(sys.argv)==4 and sys.argv[1]=="--child"):
        raise SystemExit("Expected H0 bundle and case")
    run(Path(sys.argv[-2]),sys.argv[-1])
