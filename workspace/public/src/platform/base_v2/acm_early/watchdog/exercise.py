"""One locked H0 matrix with no attached disks or physical interfaces."""
import os
from pathlib import Path
import socket
import subprocess
import sys

from early_build import ARMED_FINISH, IMAGE, OUT, only, read, require, sha
import station_soak_vm as lab
import bv21

CASES = ("before","between","observer","stop","miss","normal")


def run(src, dest, mode):
    dest.mkdir(mode=0o700)
    vm = lab.sta.vm
    vm.QROOT = Path("/qemu")
    vm.QEMU = vm.QROOT/"usr/bin/qemu-system-aarch64"
    lab.build.PERF_KERNEL, lab.build.PERF_SHA = src/"Image", IMAGE
    program = (src/"station_lab.py").read_text()
    program = only(program, "vm.command(src, 2,", "vm.command(src, 8,")
    program = only(program, '    cmd += ["-object",', '''    cmd += ["-append", mode, "-trace", "enable=arm_psci_call,file="+str(output/"psci.log")]
    cmd += ["-object",''')
    # The miss case must still complete STA1 and receive the actual permit.
    # Stop observation after that exchange and wait for the guardian.
    if mode=="miss":
        program=only(program,'            result=Virtual(folder,key,ports,watch,info["duration"],1).observe()', '''            peer=Virtual(folder,key,ports,watch,info["duration"],1)
            peer.wait_until(0,b"VM_USB_READY")
            peer.exchange("A",0)
            require(p.wait(timeout=75)==0,"no guardian return")
            return''')
    if ARMED_FINISH:
        from finish_vm import harness
        program=harness(program)
    source=dest/"station_lab.py"
    source.write_text(program)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp:
        scope=dict(vars(lab), __file__=str(source), udp=udp, bv21=bv21, mode=mode, output=dest,
                   raw_frame=lambda d:bytes.fromhex(read(d/"vm-frame.json")["raw"]))
        exec(compile(program,str(source),"exec"),scope)
        scope["HOME"]=dest
        if ARMED_FINISH or mode in ("miss","normal"):
            udp.bind(("127.0.0.1",lab.sta.station.LAN_PORT))
            scope["run"](src)
        else:
            cmd,_,_=scope["command"](src,dest/"lan.pcap",[lab.listen_port() for _ in range(4)])
            with (dest/"console.log").open("xb") as log:
                subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                               env=dict(LD_LIBRARY_PATH="/qemu/usr/lib/x86_64-linux-gnu",LANG="C"),
                               timeout=200 if mode=="before" else 65)
    log,=dest.rglob("console.log")
    print(mode,log,flush=True)


if __name__=="__main__":
    src, dest = [OUT/n for n in sys.argv[1:3]]
    require(os.environ["OUTER_NET"]!=os.readlink("/proc/self/ns/net") and
            {n for _,n in socket.if_nameindex()}=={"lo"}, "isolated loopback only")
    info=read(src/"build-sk02.json")
    if ARMED_FINISH:
        from finish_vm import CASES
        require(info.get("armed_finish") is True and info["duration"] in (60,300), "armed VM")
        CASES = CASES[:1] if info["duration"]==300 else CASES[1:]
    else:
        require(not info.get("armed_finish") and info["duration"]==300,"disarm VM")
    require(info["vm"] and info["credentials"]=="PUBLIC_VM"
            and sha(src/"init.cpio.gz")==info["archive"] and sha(src/"Image")==info["kernel"]==IMAGE
            and sha(src/"station_lab.py")==info["sources"][-1]["sha256"], "VM fixture changed")
    for case in sys.argv[3:] or CASES:
        require(case in CASES,"unknown trial")
        run(src,dest/case,case)
