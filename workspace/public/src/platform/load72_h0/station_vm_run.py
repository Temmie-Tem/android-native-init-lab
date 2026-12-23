"""Early-ACM signed station in the isolated network namespace of run_vm.sh."""
import concurrent.futures
import hmac
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import uuid
from unittest.mock import patch

import lab_pc
import accelerated
import s22plus_early_station_v1 as sta
from images import HOME, INPUT, ROOT, read, require, sha, publish
import station_soak_vm as lab
import classify
import bv21
import probe
from s22plus_native_records_v3 import verify, pin

NS = 10**9


def cut(path, console):
    """Unplug only the WLAN side 20 s after the service starts, during step 1."""
    while b"BV2 load ms=" not in console.read_bytes():
        time.sleep(.2)
    time.sleep(20)
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(str(path))
        with s.makefile("rwb") as f:
            for command in (None, dict(execute="qmp_capabilities"),
                            dict(execute="set_link", arguments=dict(name="lan", up=False))):
                if command:
                    f.write(json.dumps(command).encode()+b"\n")
                    f.flush()
                require(b"error" not in f.readline(), "QMP")


def survive(observer, p, folder, console, seconds):
    """After a WLAN loss the phone must finish the full time with USB service."""
    trace = [json.loads(s) for s in observer.trace.read_bytes().splitlines()]
    start = next(e["epoch"] for e in trace if "epoch" in e)
    replies, rows = [], len(observer.ring.rows)
    due = rows*30  # the observer's last pull already took these
    while p.poll() is None and probe.clock() < start+(seconds+60)*NS:
        at = (probe.clock()-start)//NS
        # A pull needs a new 30 s row and must stay inside its signed minute.
        if at >= due and at%30 >= 5 and at < seconds:
            if observer.exchange("U", at//60*60):
                replies.append(at)
            due = (at//30+1)*30
        time.sleep(1)
    p.wait(timeout=10)
    lines = console.read_text(errors="replace")
    publish(folder/"loss.json", dict(usb_replies=replies, rows=[rows, len(observer.ring.rows)],
                                     return_s=(probe.clock()-start)/NS))
    require(len(replies) >= seconds//30-4 and max(replies) > seconds-30 and
            len(observer.ring.rows) >= seconds//30, "USB did not outlive the WLAN loss")
    require("BV2 wifi lost=" in lines and "step=16 workers=0" in lines and
            "SOAK return active=1 armed=1" in lines, "run ended early")
    print("survived", replies[-1], len(observer.ring.rows), flush=True)


def run(src, folder, loss=False):
    info = read(src/"build.json")
    seconds = info["duration"]
    model = seconds == 259200
    require(info["vm"] and info["archive"] == sha(src/"init.cpio.gz") and
            sha(INPUT/"kernel") == info["kernel"], "VM donor")
    vm = lab.sta.vm
    vm.QROOT = ROOT/"workspace/private/tools/qemu-arm64-10.2.1/root"
    vm.QEMU = vm.QROOT/"usr/bin/qemu-system-aarch64"
    lab.build.PERF_KERNEL = INPUT/"kernel"
    ports = [lab.listen_port() for _ in range(4)]
    cmd, net, ip = lab.command(src, folder/"unused", ports)
    del cmd[cmd.index("-object"):]  # Never capture bulk packets.
    idx, = [j for j, arg in enumerate(cmd) if str(arg).startswith("user,id=lan,")]
    cmd[idx] = cmd[idx].replace("restrict=on", "restrict=off")
    if loss:
        cmd += ["-qmp", f"unix:{folder/'qmp'},server=on,wait=off"]
    value = dict(lab.sta.config(src), lan_plan=net, variant="BV21", study=info["study"], duration=seconds)
    ctx, cert = sta.tls_context(value)
    loop = socket.gethostbyname("localhost")
    now = probe.clock()
    bound = dict(from_ns=now, end_ns=now+240*NS, fixture=info["archive"], network=net)
    publish(folder/"owner.json", bound)
    console = folder/"console.log"
    def guard():
        require(probe.clock() < bound["end_ns"], "startup expired")

    def witness(s, value, boot, expected, guard, folder):
        s.settimeout(3)
        packet, _ = s.recvfrom(165)
        sta.check_packet(value, boot, packet, ip, expected)
        publish(folder/"vm-frame.json", dict(expected=expected.hex(), raw=packet.hex()))

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp, console.open("xb",buffering=0) as out, \
            lab_pc.listener(dict(interface="lo",host=loop)) as aux:
        udp.bind((loop,sta.LAN_PORT))
        p = subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
            env=dict(LD_LIBRARY_PATH=str(vm.QROOT/"usr/lib/x86_64-linux-gnu"), LANG="C"))
        pool = concurrent.futures.ThreadPoolExecutor(2)
        try:
            def watch():
                require(p.poll() is None and console.stat().st_size < 2<<20 and
                        probe.clock()-now < (seconds+200)*NS, "VM budget or exit")
                return console.read_bytes()
            route_boot = sta.consume_route(udp,value,folder,guard,bound,virtual=True)
            while b"SOAK VM listening" not in watch():
                guard()
                time.sleep(.05)
            with socket.create_connection((loop,ports[3]),timeout=6) as conn, ctx.wrap_socket(conn) as tls, \
                    patch.object(sta,"listen",witness):
                sta.exchange(tls,udp,cert,value,folder,guard,bound,virtual=True)
            station = sta.decode(folder,value,bound,virtual=True)
            require(station["send_accepted"] and len(station["events"]) == 27 and
                    route_boot == station["boot"] and station["early_mux"]["decision"]=="write", "STA1")
            boot = uuid.UUID(station["boot"]).bytes
            wifi = (src/"keys/wifi.key").read_bytes()
            key = hmac.digest(wifi,b"SK02"+boot,"sha256")
            route = bytes.fromhex(read(folder/"route-consumed.json")["raw"])
            study = lab_pc.session(wifi,verify(value["binding"]).read_bytes(),route)
            pc = pool.submit(lab_pc.collect,aux,loop,folder,*study,seconds)
            class Virtual(probe.Probe):
                permit_seconds = 100
                station_slots = True
                protocol = bv21.Service
                def wait_until(self,end,marker=None):
                    if marker==b"VM_USB_READY":
                        return super().wait_until(now+103*NS,b"SOAK wire ready")
                    if marker==b"VM_STATION_READY":
                        require(self.ring.boot == boot, "different STA1 boot")
                        return
                    return super().wait_until(end,marker)
            observer = Virtual(folder,key,ports,watch,seconds,1)
            if loss:
                cutter = pool.submit(cut, folder/"qmp", console)
                observer.observe()
                cutter.result(timeout=1)
                return survive(observer, p, folder, console, seconds)
            try:
                result = accelerated.observe(observer,seconds,console) if model else observer.observe()
            except Exception:
                if pc.done():
                    pc.result()
                raise
            require(p.wait(timeout=28)==0, "VM did not return")
            rows = pc.result(timeout=10)
            publish(folder/"study.json",rows)
            udp.settimeout(2)
            note,peer = udp.recvfrom(109)
            publish(folder/"shutdown.json",dict(raw=note.hex(),source=peer[0],at=probe.clock()))
        finally:
            if p.poll() is None:
                p.kill()
                p.wait(timeout=10)
            try:
                aux.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            pool.shutdown(wait=False, cancel_futures=True)
    lines = console.read_text(errors="replace")
    require(lines.count("SOAK long ")==1 and "SOAK return active=1 armed=0" in lines and
            "SOAK stopped reason=0 disarm=0" in lines, "incomplete return")
    trace = folder/"trace.jsonl"
    events = accelerated.timeline(trace) if model else [json.loads(s) for s in trace.read_bytes().splitlines()]
    replay = classify.Replay(events,1,
                             permit_seconds=100,key=key)
    replay.protocol = bv21.Service
    report = replay.assess(seconds)
    bv21.validate(replay.ring.rows)
    shutdown = (accelerated.shutdown(sta,value,folder,bound,station) if model else
                sta.verify_shutdown(value,folder,bound,station,virtual=True))
    if model:
        for point, sample in zip(rows,replay.ring.rows[::120],strict=True):
            require((point["seq"],point["boot_ms"],point["slab_kib"]) ==
                    (sample["seq"],sample["boot"],sample["slab"]), "slab/health mismatch")
    require(report["samples"]==result["samples"]==1+seconds//30 and report["end"]==seconds and
            shutdown["kicks"]>=report["kicks"] and 0<=shutdown["ms"]-report["boot_ms"]<20000,
            "schedule or shutdown")
    publish(folder/"verified.json",dict(vm=True,model=model,authority=False,device_actions=0,source=pin(src/"build.json"),
        console=pin(console),trace=pin(trace,maximum=32<<20),report=report,shutdown=shutdown,
        station=station,elapsed=(probe.clock()-now)/NS))
    print("verified",report["samples"],report["elapsed_s"],flush=True)


if __name__ == "__main__":
    require(os.environ["OUTER_NET"] != os.readlink("/proc/self/ns/net") and
            {n for _,n in socket.if_nameindex()} == {"lo"} and
            Path(sta.__file__).parent == HOME/"lean", "private lean copy, isolated loopback only")
    loss = sys.argv[3:] == ["loss"]
    require(loss or not sys.argv[3:], "unknown option")
    src, folder = [HOME/s for s in sys.argv[1:3]]
    require(src.parent == folder.parent == HOME and src.resolve()==src and folder.resolve()==folder,
            "private folders")
    folder.mkdir(mode=0o700)
    run(src,folder,loss)
