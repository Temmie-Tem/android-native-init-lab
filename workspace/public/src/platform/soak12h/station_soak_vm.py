"""Isolated full-system comparison with the actual station relay and SK02 owner."""
import contextlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_board import HOME, HERE, IN, CTRL, build, pin, publish, read, require, sha
import station_vm as sta
import probe
import classify

SECOND = 10**9


def listen_port():
    with socket.socket() as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


def command(src, log, ports):
    # Reuse STA1's exact NIC identities and kernel. No disk or routed NIC.
    vm = sta.vm
    cmd = vm.command(src, 2, build.PERF_KERNEL)
    del cmd[cmd.index("-drive"):cmd.index("-netdev")]
    header = (src/"board.inc").read_text()
    def ip(name):
        return ipaddress.IPv4Address(re.search(name+r'\[\]="([^"]+)"', header)[1])
    gateway = ipaddress.IPv4Address(re.search(r'APT_HOST_IP "([^"]+)"',
                                            (src/"peer_constants.h").read_text())[1])
    server = ip("canary_host_ip")
    device = ip("canary_device_ip")
    loop = socket.gethostbyname("localhost")
    for name, host, address, rules in [
        ("lan", gateway, gateway+50, [(ports[1],8080),(ports[2],2222)]),
        ("usb", server, device, [(ports[0],8080),(ports[3],sta.station.PORT)]),
    ]:
        network = ipaddress.ip_network((host,24), strict=False)
        dhcp = address if name=="lan" else network[15]
        spec = f"user,id={name},restrict=on,net={network},host={host},ipv6=off,dhcpstart={dhcp}"
        for port, dest in rules:
            spec += f",hostfwd=tcp:{loop}:{port}-{address}:{dest}"
        idx, = [j for j,t in enumerate(cmd) if str(t).startswith("tap,id="+name+",")]
        cmd[idx] = spec
    cmd += ["-object",f"filter-dump,id=wlantrace,netdev=lan,file={log}"]
    return cmd, dict(host=str(gateway)+"/24",interface="slirp",ifindex=0), str(gateway+50)


def run(src):
    info = read(src/"build-sk02.json")
    require(info["vm"] and sha(src/"init.cpio.gz")==info["archive"] and
            sha(build.PERF_KERNEL)==info["kernel"]==build.PERF_SHA, "not the fixed VM")
    folder = Path(tempfile.mkdtemp(dir=HOME,prefix="trial-"))
    print(folder.name,flush=True)
    trace=folder/"lan.pcap"
    ports = [listen_port() for _ in range(4)]
    cmd,net,ip=command(src,trace,ports)
    value=dict(sta.config(src),lan_plan=net)
    ctx,cert=sta.station.tls_context(value)
    now=probe.clock()
    bound=dict(from_ns=now,end_ns=now+145*SECOND,fixture=info["archive"],network=net)
    publish(folder/"owner.json",bound)
    def capture(_, value, boot, expected, guard, folder):
        # slirp restrict discards the frame after the emulated NIC.
        for _ in range(30):
            guard()
            raw=trace.read_bytes()
            k=raw.find(b"S22APTQ1")
            if k>=0 and len(raw)>=k+164:
                packet=raw[k:k+164]
                sta.station.check_packet(value,boot,packet,ip,expected)
                publish(folder/"vm-frame.json",dict(expected=expected.hex(),raw=packet.hex()))
                return
            time.sleep(.05)
        raise ValueError("VM station packet missing")
    console=folder/"console.log"
    with console.open("xb",buffering=0) as out:
        p=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
            env=dict(LD_LIBRARY_PATH=str(sta.vm.QROOT/"usr/lib/x86_64-linux-gnu"),LANG="C"))
        try:
            def watch():
                require(p.poll() is None and console.stat().st_size<262144 and
                        (not trace.exists() or trace.stat().st_size<16<<20) and
                        probe.clock()-now<(info["duration"]+170)*SECOND,"VM budget")
                return console.read_bytes()
            def guard():
                require(probe.clock()<bound["end_ns"],"startup expired")
            while b"SOAK VM listening" not in watch():
                guard()
                time.sleep(.05)
            while True:
                guard()
                if p.poll() is not None: raise ValueError("early VM exit")
                try:
                    c=socket.create_connection(("localhost",ports[3]),timeout=6)
                    tls=ctx.wrap_socket(c)
                    break
                except OSError:
                    time.sleep(.15)
            with tls,patch.object(sta.station,"listen",capture):
                sta.station.exchange(tls,None,cert,value,folder,guard,bound,virtual=True)
            station=sta.station.decode(folder,value,bound,virtual=True)
            require(station["send_accepted"] and len(station["events"])==27,"STA1")
            boot=uuid.UUID(station["boot"]).bytes
            key=hmac.digest((src/"keys/wifi.key").read_bytes(),b"SK02"+boot,"sha256")
            class Virtual(probe.Probe):
                permit_seconds=100
                station_slots=True
                def wait_until(self, end, marker=None):
                    if marker==b"VM_USB_READY":
                        return super().wait_until(now+103*SECOND,b"SOAK wire ready")
                    if marker==b"VM_STATION_READY":
                        require(self.ring.boot==boot,"different STA1 boot")
                        return
                    return super().wait_until(end,marker)
            result=Virtual(folder,key,ports,watch,info["duration"],1).observe()
            require(p.wait(timeout=28)==0,"VM did not return")
        finally:
            if p.poll() is None:
                p.kill()
                p.wait(timeout=10)
    lines=console.read_text(errors="replace")
    require(lines.count("SOAK long ")==1 and "SOAK return active=1 armed=0" in lines and
            "SOAK stopped reason=0 disarm=0" in lines,"incomplete return")
    trace=folder/"trace.jsonl"
    replay=classify.Replay([json.loads(line) for line in trace.read_bytes().splitlines()],1,
                           permit_seconds=100)
    report=replay.assess(info["duration"])
    require(report["samples"]==result["samples"]==1+info["duration"]//30,"samples")
    publish(folder/"verified.json",dict(vm=True,authority=False,device_actions=0,source=pin(src/"build-sk02.json"),
        probe_sha256=sha(Path(probe.__file__)), classifier_sha256=sha(Path(classify.__file__)),
        observer=pin(Path(__file__).resolve()),console=pin(console),trace=pin(trace),report=report,
        station=station,elapsed=(probe.clock()-now)/SECOND))
    print("verified",report["samples"],report["elapsed_s"],flush=True)


if __name__=="__main__":
    os.umask(0o077)
    path=HOME/sys.argv[1]
    require(path.resolve()==path and path.parent==HOME,"direct run")
    run(path)
