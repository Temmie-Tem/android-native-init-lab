"""Boot a spent VM and inject panel refusal. No simulated second grant."""
import json
import os
import socket
import subprocess
import sys
import time
from provision import LAB, base, read, pin, require, publish, verify, sha, l1, construct
from qualification import run
import panel_refusal


def spent(src,folder,old,initial):
    info=read(src/"build-sk02.json")
    require(info["vm"] and info["credentials"]=="PUBLIC_VM" and info["wire"]=="BV21"
            and info["archive"]==sha(src/"init.cpio.gz"), "public VM only")
    lab=l1.bind()
    sta=lab.sta.station
    original=read(old/"route-consumed.json")
    require(original["virtual"] and original["owner"]["fixture"]==info["archive"],"wrong spent owner")
    publish(folder/"route-consumed.json",original)
    cmd,net,_=lab.command(src,folder/"lan.pcap",[lab.listen_port() for _ in range(4)])
    cmd=[v.replace("restrict=on","restrict=off") if str(v).startswith("user,id=lan,") else v for v in cmd]
    require(initial in ("open","usb") and "-append" not in cmd, "unknown virtual mux state")
    if initial=="usb":
        cmd += ["-append","bv2.retained_usb=1"]
    value=dict(lab.sta.config(src),lan_plan=net)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp, (folder/"console.log").open("xb") as out:
        udp.bind(("127.0.0.1",sta.LAN_PORT))
        proc=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
            env=dict(LD_LIBRARY_PATH=str(lab.sta.vm.QROOT/"usr/lib/x86_64-linux-gnu"),LANG="C"))
        try:
            start=sta.clock()
            request=[]
            class NoReply:
                def settimeout(self,limit):
                    udp.settimeout(min(limit,45))
                def recvfrom(self,n):
                    data,src=udp.recvfrom(n)
                    request.append(sta.route_request(data,value))
                    return data,src
                def sendto(self,*args):
                    raise AssertionError("spent route answered")
            try:
                sta.consume_route(NoReply(),value,folder,lambda:None,
                                  dict(from_ns=start,end_ns=start+100*sta.NS),virtual=True)
            except FileExistsError:
                require(len(request)==1 and request[0]!=original["boot"],"no fresh boot")
            else:
                raise ValueError("spent route reused")
            require(proc.wait(timeout=20)==0,"no return")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
    console=(folder/"console.log").read_bytes()
    require(b"SOAK return active=0 armed=0 rows=0" in console and
            all(k not in console for k in (b"route accepted",b"SOAK VM listening",b"SESSION_PANEL",b"SOAK long"))
            and read(folder/"route-consumed.json")==original, "route re-entry")
    publish(folder/"reentry.json",dict(initial=initial,boot=request[0],
            original=pin(old/"route-consumed.json"),spent=pin(folder/"route-consumed.json")))
    return "SPENT_REFUSED",folder/"console.log"


def panel(src,folder):
    guest=folder/"vm"
    info=read(src/"build-sk02.json")
    require(info["vm"] and info["credentials"]=="PUBLIC_VM" and
            info["archive"]==sha(src/"init.cpio.gz"),"VM donor")
    raw=json.loads(base.build.checked(base.R4/"kernel-result.json",
        "27531551aa38307511f5f474ba88773f1389826eb2dfe145ce7dfc63a7305ee5"))["raw_lines"]["error-packet2"].encode()
    require(base.panel_off.decode(raw,1)["outcome"].startswith("ABORT"),"not negative")
    fault=read(verify(construct(guest,"realtime",panel_error=raw)))
    require(fault["files"]==dict(info["files"],init=fault["init"]) and
            fault["init"]!=info["init"],"panel refusal changed another member")
    try:
        run(guest,folder,"refusal")
    except ValueError:
        console,=folder.glob("trial-*/console.log")
        panel_refusal.verify_stop(console.read_bytes())
        return "UNPROMOTED_ARMED_RETURN",console
    raise ValueError("panel fault not refused")


if __name__=="__main__":
    os.umask(0o077)
    require(os.environ["OUTER_NET"]!=os.readlink("/proc/self/ns/net") and
            set(n for i,n in socket.if_nameindex())=={"lo"},"isolated loopback only")
    a,b,*rest=sys.argv[1:]
    src,folder=LAB/a,LAB/b
    require(all(p.parent==LAB and p.resolve()==p for p in (src,folder)),"direct VM directory")
    if rest:
        parent,initial=rest
        require((LAB/parent).parent==LAB and (LAB/parent).resolve()==LAB/parent,"direct original VM")
        old,=(LAB/parent).glob("trial-*")
        result,console=spent(src,folder,old,initial)
    else:
        result,console=panel(src,folder)
    print(result,publish(folder/"refusal.json",dict(result=result,source=pin(src/"build-sk02.json"),
            console=pin(console),vm=True,authority=False,device_actions=0))["sha256"])
