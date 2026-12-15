"""S12 isolated ARM64 service test with automatic DHCP renewal or server loss.

No physical launch path. Use one new private directory for each virtual boot.
The station subprogram, 120 s server and simulated traffic live only here.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys

if __package__:
    from . import dhcp_lab, evidence, replay, virtual as v
else:
    import dhcp_lab
    import evidence
    import replay
    import virtual as v

b=v.build
require=v.require
CURRENT=v.plan.Plan("check")
CASES=("normal","silent")
IP="192.168.73.51"


def station():
    src=(b.base.HERE/"station.sh").read_text()
    return b.change(src,"$b ifconfig wlan0 192.168.73.51 netmask 255.255.255.0 up",
                    (b.HERE/"dhcp_station.inc").read_text()).encode()


def extras():
    files=dhcp_lab.archive("envelope1")
    return {"station-fixture":station(),"network/check_lease":files["check_lease"],
            "network/observe":(b.HERE/"dhcp_trial.sh").read_bytes(),"network/busybox":files["busybox"]}


def build(root, profile='check'):
    require(root.parent==b.ROOT and not root.exists(),"new private H0 VM only")
    b.checked(b.base.R4/"cpio_model.py","f8a902f9d0883a29dd56bf156bb8a3e1e20c16e6ee4e4c30bd2e85e3fc0cbb1a")
    sys.path.insert(0,str(b.base.R4))
    import cpio_model as cp
    known=extras()
    prior=cp.archive
    captured=[]

    def capture(rows):
        captured.append(dict(rows))
        return prior(rows)
    cp.archive=capture
    try:
        b.prepare(root,profile)
    finally:
        cp.archive=prior
    x=root/"vm"
    info=v.read(x/"build.json")
    rows=captured[-1]
    require(cp.archive(rows)==b.checked(x/"init.cpio.gz",info["initramfs"]) and info["vm"] and
            "station-fixture" in rows and "g0q_ml030.ko" not in rows and "disk.ko" in rows and
            rows["network/busybox"][0]==known.pop("network/busybox"),"unexpected VM base")
    for name,data in known.items():
        rows[name]=(data,stat.S_IFREG|0o555,0,0,0)
        info["components"][name]=b.base.sha(data)
    ram=cp.archive(rows)
    (x/"init.cpio.gz").write_bytes(ram)
    info.update(initramfs=b.base.sha(ram),dhcp_test=True)
    (x/"build.json").write_text(json.dumps(info,indent=2)+"\n")


def inspect_guest(root):
    info=v.read(root/"vm/build.json")
    profile=v.plan.Plan(info["profile"])
    require(root.parent==b.ROOT and info["vm"] is True and info.get("dhcp_test") is True and
            not any(info[k] for k in ("physical","authority","sealed","device_actions")) and
            info["kernel"]==b.KERNEL_SHA and info["seconds"]==profile.seconds
            and info["wire"]=="S12-v2" and info["cpu"]=="soak12-"+profile.name,"wrong model")
    image=b.checked(root/"vm/init.cpio.gz",info["initramfs"])
    entries,_=replay.inspect.initramfs_entries(image)
    files={e["name"]:e["data"] for e in entries}
    require(len(entries)==len(files) and {"disk.ko","fixture.ko"}<=files.keys() and
            "g0q_ml030.ko" not in files and all(files[k]==value for k,value in extras().items())
            and all(b.base.sha(files[k])==sha for k,sha in info["components"].items()),"guest inputs")
    return info,files


def inside(root,case):
    require(case in CASES and os.geteuid()==0 and os.environ["OLD_NET"]!=os.readlink("/proc/self/ns/net")
            and os.environ["OLD_USER"]!=os.readlink("/proc/self/ns/user") and
            len(socket.if_nameindex())==1,"new VM namespaces required")
    info,_=inspect_guest(root)
    require(case=="normal" or info["profile"]=="check","short fault model only")
    expected=os.environ.get("S22_H0_VM_TUPLE")
    if expected is not None or os.path.lexists(root/"owner.json"):
        from mainline.s22plus_soak_h0.twelve import registry
        row=registry.match(root.name)
        claim=v.read(root/"owner.json")
        require(row["kind"]=="vm" and row["case"]==case==claim["case"] and
                registry.sha(registry.canonical(row))==expected==claim["binding"] and
                root.name==claim["name"] and claim["host"]==v.w.host_boot() and
                v.w.clock()<claim["end_ns"] and not any(os.path.lexists(root/f) for f in
                ("cancel.json","outcome.json")),"wrong or expired VM claim")
    original=v.vm.isolated_network
    servers=[]

    def isolated():
        original()
        require(set(n for _,n in socket.if_nameindex())=={"lo","aptlan0","vmusb0"} and not servers,
                "unexpected private network")
        subprocess.run(["mount","-t","tmpfs","-o","mode=0700,nosuid,nodev","tmpfs","/run"],check=True)
        args=["dnsmasq","--conf-file=/dev/null","--user=root","--group=root","--no-hosts","--no-resolv",
              "--no-daemon","--port=0","--interface=aptlan0","--bind-interfaces",
              "--dhcp-range=192.168.73.51,192.168.73.51,255.255.255.0,120s","--dhcp-leasefile=/run/h0.leases",
              "--log-facility=-","--dhcp-broadcast","--dhcp-authoritative","--no-ping"]
        servers.append(subprocess.Popen(args,stdout=log,stderr=log,stdin=subprocess.DEVNULL))

    def interrupt(proc,d):
        require(v.vm.probe(proc,d,"normal"),"missing live service")
        require((root/"dhcp.log").read_bytes().count(b"DHCPACK(")==2 and servers[0].poll() is None,
                "expected one renewal")
        servers[0].terminate()
        servers[0].wait(timeout=3)
        v.publish(d/"silence.json",dict(at=v.w.clock(),acks=2))
        return True

    with (root/"dhcp.log").open("xb") as log:
        v.vm.isolated_network=isolated
        try:
            if case=="normal":
                v.inside(root,case)
            else:
                v.w._session_steps=v.progress
                v.late_vm(root,info,interrupt=interrupt)
        finally:
            v.vm.isolated_network=original
            for proc in servers:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=5)


def launch(root,case):
    require(case in CASES and not (root/"dhcp.log").exists() and
            not any((root/n).exists() for n in CASES),"one VM boot only")
    p=v.plan.Plan(v.read(root/"vm/build.json")["profile"])
    env=dict(os.environ,OLD_NET=os.readlink("/proc/self/ns/net"),OLD_USER=os.readlink("/proc/self/ns/user"),
             HOST_NETWORK=os.readlink("/proc/self/ns/net"))
    return (["unshare","--user","--map-root-user","--net","--mount","--pid","--fork",
                    "--kill-child","--mount-proc",sys.executable,"-u",Path(__file__).resolve(),
                    root,"--inside",case],env,p.seconds+230)


def start(root,case):
    argv,env,timeout=launch(root,case)
    subprocess.run(argv,check=True,env=env,stdin=subprocess.DEVNULL,timeout=timeout)


def events(serial,dhcp,case,returned_ms,profile=CURRENT):
    silent=case=="silent"
    leases=[tuple(map(int,row)) for row in re.findall(
        r"H0_DHCP generation=(\d+) start=(\d+) end=(\d+) now=(\d+)\r?\n",serial)]
    n=len(leases)
    require((profile==CURRENT and n==(2 if silent else 5)) or
            (profile!=CURRENT and not silent and profile.seconds*1000<returned_ms<profile.limits()["reset"]*1000
             and 1<n<=1+returned_ms//55000),"wrong lease window")
    ack=re.findall(r"DHCPACK\(aptlan0\) ([0-9.]+) ([0-9a-f:]+)",dhcp)
    require(case in CASES and serial.count("H0_DHCP ")==n+int(silent) and len(leases)==n and
            ack==[(IP,"52:54:00:22:07:01")]*n and dhcp.count("DHCPACK")==n,"lease count or address")
    last=0
    for i,(generation,start,end,now) in enumerate(leases,1):
        require(generation==i and end-start==120 and start<=now<=start+1 and
                (55<=start-last<=65 if i>1 else 0<=start<15),"missing or stale renewal")
        last=start
    outcome=dict(renewals=n-1,observed_seconds=[t[1] for t in leases],expires=leases[-1][2])
    if not silent:
        require(last*1000<=leases[-1][3]*1000<returned_ms<(leases[-1][2]-30)*1000 and
                "H0_DHCP revoked" not in serial,"short renewal coverage")
    else:
        terminated="exiting on receipt of SIGTERM"
        require(dhcp.count(terminated)==1 and dhcp.rindex("DHCPACK(")<dhcp.index(terminated),
                "missing server termination after renewal")
        revoked=re.findall(r"H0_DHCP revoked now=(\d+) expires=(\d+)\r?\n",serial)
        require(len(revoked)==1,"no confirmed address removal")
        when,expires=map(int,revoked[0])
        require(expires==last+120 and when==expires-30 and when*1000<=returned_ms<expires*1000 and
                serial.index("S12 timers switched")<serial.index("H0_DHCP revoked")<
                serial.index("METER_PARK "),"incorrect withdrawal or return")
        outcome.update(withdrawn=when,return_margin_ms=expires*1000-returned_ms)
    return outcome


def prior_responses(samples,expected,sent,ended):
    ns=v.plan.NS
    last=finished=0
    for start,connect,end,port,digest in evidence.LAN.iter_unpack(samples):
        require(sent<=start<connect<end<start+2*ns and port and digest==expected and end<=ended and
                (not last or (start>=last+v.plan.GET_NS and finished<=start<finished+ns)),
                "wrong prior HTTP evidence")
        last,finished=start,end
    require(finished and finished<=ended<finished+4*ns,"missing final successful sample")
    return finished


def withdrawal_order(origin_ns,withdrawn,expires,silenced,ended,stop,error):
    # Host and VM clocks are distinct. Allow 1 s for rounding the guest
    # stamp down and a further 1 s for host/guest alignment. This tests
    # chronology in this VM, not the cause of an arbitrary TCP failure.
    ns=v.plan.NS
    require(error=="TimeoutError" and origin_ns<silenced<origin_ns+(withdrawn-1)*ns and
            origin_ns+(withdrawn+2)*ns<=ended<=stop<origin_ns+(expires-1)*ns,
            "timeout outside the observed revocation window")


def verify(root,case):
    info,files=inspect_guest(root)
    d=root/case
    row=v.read(d/"result.json")
    serial=b.checked(d/"serial.log",row["serial_sha256"]).decode(errors="replace")
    server=(root/"dhcp.log").read_bytes()
    if case=="normal":
        proof=replay.verify_case(root,case)
        result=dict(guard_ms=proof["guard_ms"],steps=proof["steps"],done=proof["done"],
                    cpu_seconds=proof["cpu"]["elapsed_s"],lan_seconds=proof["lan"]["verified_seconds"],
                    requests=proof["lan"]["requests"],interval_ns=proof["interval_ns"])
    else:
        require(info["profile"]=="check" and case=="silent" and row["case"]==case and row["kernel"]==b.KERNEL_SHA and
                row["initramfs"]==info["initramfs"] and row["vm"] and not row["physical"] and
                row["watchdog"]=="modeled" and row["permit_count"]==1 and row["read_only_seal"]
                and row["ssh_http_verified"] and (d/"service-verified").read_bytes()==b"SSH + HTTP verified\n"
                and not any((d/f).exists() for f in ("terminal.bin","idle.json","done.json")),"wrong fault record")
        permit,grant=replay.auth(root,d,info,files)
        steps=replay.actions(d,serial,row,permit,v.w.service_end(d),case)
        guard=replay.shutdown(serial,case,CURRENT,row)
        first=v.read(d/"perf-start.json")
        require(first["context"]==permit["context"] and 2<=first["step"]<len(steps)-10 and
                steps[first["step"]-1]["at"]<=first["at"]<=steps[first["step"]]["at"],"service marker")
        sent=replay.ssh_proof(d,first["step"],permit,steps)
        silence=v.read(d/"silence.json")
        intent=v.read(d/"lan-intent.json")
        status=v.read(d/"lan-result.json")
        samples=(d/"lan-samples.bin").read_bytes()
        expected=hashlib.sha256(permit["boot"].encode()+b"\n"+b"Z"*(65536-37)).digest()
        require(status["status"]=="INCOMPLETE" and status.get("error") and
                intent["expected"]==expected.hex() and intent["context"]==status["context"]==permit["context"]
                and intent["interface"]=="aptlan0" and intent["peer"]==[IP,8080] and
                intent["image"]==permit["image"] and intent["step"]==status["step"]==first["step"] and
                intent["seconds"]==180 and intent["interval_ns"]==v.plan.GET_NS and
                len(samples)==status["count"]*evidence.LAN.size and 100<=status["count"]<=495,
                "unproved service loss")
        last=prior_responses(samples,expected,sent,status["ended"])
        stop=v.read(d/"stop.json")
        require(silence["acks"]==2 and permit["at"]<=silence["at"]<last<status["ended"]<=stop["at"]
                <=steps[-1]["at"]<intent["deadline"] and 20<=row["active_checks"]<29,"loss order")
        result=dict(guard_ms=guard,steps=len(steps),done=False,prior_responses=status["count"],
                    reason=stop["reason"],failure=status["error"],raw_sha256=hashlib.sha256(samples).hexdigest())
    timing=events(serial,server.decode(),case,result["guard_ms"],v.plan.Plan(info["profile"]))
    if case=="silent":
        origin=v.read(v.verify(grant["received"]))["at"]-grant["guest_ms"]*1_000_000
        pings=[int(x) for x in re.findall(r"BASE_CHECK stage=12 step=\d+ ok=1 errno=0 ms=(\d+) ",serial)]
        require(len(pings)==len(steps)-1 and all(
            abs(origin+ms*1_000_000-s["at"])<v.plan.NS for s,ms in zip(steps[:-1],pings,strict=True)),
            "guest clock alignment")
        withdrawal_order(origin,timing["withdrawn"],timing["expires"],silence["at"],
                         status["ended"],stop["at"],status["error"])
        timing["failure_estimate_ms"]=(status["ended"]-origin)//1_000_000
    return dict(stage="H0_DHCP_VM",authority=False,device_actions=0,physical=False,case=case,
                archive=info["initramfs"],serial=row["serial_sha256"],server=hashlib.sha256(server).hexdigest(),
                timing=timing,**result)


if __name__=="__main__":
    require(__debug__ and len(sys.argv)==4,"expected new private VM root, action and case")
    os.umask(0o077)
    root=Path(sys.argv[1]).resolve()
    action,case=sys.argv[2:]
    require(case in CASES and root.parent==b.ROOT,"not a DHCP fixture")
    if action=="run":
        build(root)
        start(root,case)
    elif action=="--inside":
        inside(root,case)
    elif action=="verify":
        print(json.dumps(verify(root,case),indent=2))
    else:
        raise ValueError("run or verify required")
