"""Reboot the same long VM in an isolated namespace with a copied spent receipt.

No live journal, grant, listener or physical transport is modified. The
simulated host permits a fresh timing window so expiration alone cannot
account for refusal. The only response allowed by this fixture is DENY.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import uuid

if __package__:
    from . import replay
else:
    import replay
import vm
from s22plus_native_records_v3 import read, publish, pin, verify
from mainline.s22plus_wdt_h0 import watchdog_owner as wd

require=replay.require
ROOT=replay.build.ROOT/"full3"


class DenyOnly:
    """A faulty grant verdict must not start a second VM service."""
    def __init__(self,udp,key,packet):
        from mainline.s22plus_root_handoff_h0 import apt_wire
        self.expected=apt_wire.reply(key,packet,b"D")
        self.udp=udp
        self.sent=False

    def sendto(self,body,destination):
        require(not self.sent and body==self.expected,"unexpected second boot permission")
        n=self.udp.sendto(body,destination)
        require(n==len(body),"short reply")
        self.sent=True
        return n


def evaluate(serial, request_ms):
    replies=re.findall(r"W12_SWITCH_ATTEMPT n=1 err=0 reply=D guest_ms=(\d+)\r?\n",serial)
    require(serial.count("W12_SWITCH_ATTEMPT ")==len(replies)==1 and
            32000<=int(replies[0])==request_ms<105000 and
            serial.index("W12_SWITCH_ATTEMPT ")<serial.find("W12_SWITCH_PERMISSION_DENIED"),
            "logged denial differs from authenticated request")
    stamps=re.findall(r"VM_GUARD intercepted ms=(\d+)\r?\n",serial)
    require(serial.count("W12_SWITCH_PERMISSION_DENIED")==1 and len(stamps)==1 and
            serial.index("W12_SWITCH_PERMISSION_DENIED")<serial.index("VM_GUARD intercepted") and
            request_ms<=int(stamps[0])<105000 and not any(marker in serial for marker in
                ("W12_SWITCH_PERMISSION_ACCEPTED","BASE_READY","BASE_CHECK stage=","BASE_SERVICE ",
                 "S12 timers switched","VM_GAUGE","VM_RELEASE ","BASE_WINDOW ","METER_")),
            "re-entry was not an early refusal")
    return int(stamps[0])


def run():
    require(__debug__ and os.environ["OLD_NET"]!=os.readlink("/proc/self/ns/net") and
            os.environ["OLD_USER"]!=os.readlink("/proc/self/ns/user") and os.geteuid()==0,
            "isolated namespace required")
    vm.isolated_network()
    folder=ROOT/"refusal"
    guest=ROOT/"vm"
    prior=ROOT/"late-stop"
    proof=replay.verify_case(ROOT,"late-stop")
    info=read(guest/"build.json")
    require(proof["profile"]=="full" and proof["done"] is False and proof["steps"]==162 and
            proof["image"]==info["initramfs"],"wrong predecessor")
    kernel=vm.session_kernel(info)
    vm.checked(kernel,replay.build.KERNEL_SHA)
    vm.checked(guest/"init.cpio.gz",info["initramfs"])
    key=(guest/"keys/wifi.key").read_bytes()
    folder.mkdir(mode=0o700)
    copies={}
    for name in ("switch-consumed.json","consumed.json"):
        original=read(prior/name)
        copies[name]=publish(folder/name,original)
        require(read(verify(copies[name]))==original and
                pin(prior/name)["sha256"]==copies[name]["sha256"],"copy of consumed receipt differs")
    old=read(prior/"switch-consumed.json")
    meta=dict(variant="SESSION",host_boot=wd.host_boot(),last_permit_ns=wd.clock()+110*wd.SECOND,
              task=old["task"],image=proof["image"],wifi=dict(network="192.168.73.0/24",local="192.168.73.1"))
    log=folder/"serial.log"
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp, log.open("xb") as output:
        udp.bind((meta["wifi"]["local"],48479))
        udp.settimeout(65)
        proc=subprocess.Popen(vm.command(guest,8,kernel),env=dict(
                LD_LIBRARY_PATH=str(vm.QROOT/"usr/lib/x86_64-linux-gnu"),LANG="C"),
                stdout=output,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        try:
            packet,(ip,port)=udp.recvfrom(2048)
            reason,request=wd._screen(folder,meta,key,packet,ip,port)
            require(reason is None and ip=="192.168.73.51","wrong VM station")
            boot,nonce,ms=request
            require(str(uuid.UUID(bytes=boot))!=old["boot"] and nonce.hex()!=old["nonce"] and
                    wd._switch_time(meta,ms) and 32000<=ms<105000,"same boot or expired switch")
            sink=DenyOnly(udp,key,packet)
            decision=wd.switch_request(folder,meta,key,packet,ip,port,sink)
            require(decision=="deny" and sink.sent and not (folder/"stop.json").exists() and
                    wd.clock()<meta["last_permit_ns"] and meta["host_boot"]==wd.host_boot(),
                    "refusal confounded by timeout, host change or other stop")
            require(proc.wait(timeout=15)==0,"no early VM exit")
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=5)
    for name,receipt in copies.items():
        require(verify(receipt)==folder/name and receipt["sha256"]==pin(prior/name)["sha256"],
                "consumed receipt changed")
    denied=read(folder/f"switch-{nonce.hex()}-denied.json")
    request_record=verify(denied["received"])
    require(request_record==folder/f"switch-{nonce.hex()}-received.json" and
            read(request_record)["packet"]==packet.hex() and denied["boot"]==str(uuid.UUID(bytes=boot)) and
            not list(folder.glob("step-*.json")) and not (folder/"done.json").exists(),"invalid refusal")
    result=dict(stage="H0_VM",authority=False,device_actions=0,physical=False,
                image=proof["image"],new_boot=True,denied=True,second_permit=False,
                request_ms=ms,guard_ms=evaluate(log.read_text(),ms),serial=hashlib.sha256(log.read_bytes()).hexdigest())
    publish(folder/"result.json",result)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1:]==["--child"]:
        run()
    elif len(sys.argv)==1:
        env=dict(os.environ,OLD_NET=os.readlink("/proc/self/ns/net"),OLD_USER=os.readlink("/proc/self/ns/user"),
                 HOST_NETWORK=os.readlink("/proc/self/ns/net"))
        subprocess.run(["unshare","--user","--map-root-user","--net","--mount","--pid","--fork",
                        "--mount-proc",sys.executable,Path(__file__).resolve(),"--child"],
                       env=env,check=True,timeout=110,stdin=subprocess.DEVNULL)
    else:
        raise SystemExit("No inputs accepted")
