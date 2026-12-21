"""Diskless BV21 board rules and pre-route refusal probes. No host endpoints."""
from ipaddress import IPv4Network
import os
import re
import subprocess
import sys
from provision import (ACM, LAB, HERE, SRC, SK, sk, board_layout, donor, same_layout, pin, read,
                       l1, sha, require, publish, only)
from l1_vm import check_time


def exercise(src, dest, mode):
    info=read(src/"build-sk02.json")
    require(info["vm"] and info["credentials"]=="PUBLIC_VM" and
            info["archive"]==sha(src/"init.cpio.gz"),"public VM only")
    lab=l1.bind()
    board=board_layout()
    ram=sk.unpack((src/"init.cpio.gz").read_bytes())
    same_layout(board,ram)
    dest.mkdir(mode=0o700)
    for name in ("board.inc","peer_constants.h"):
        (dest/name).write_bytes((src/name).read_bytes())
    if mode=="network":
        # Use the actual private peer definitions in the isolated virtual LAN.
        # The two virtio NICs communicate only with one another inside QEMU.
        original=donor("board")[0]
        header=(original/"peer_constants.h").read_text()
        (dest/"peer_constants.h").write_text(header)
        host=re.search(r'APT_HOST_IP "([^"]+)"',header)[1]
        router=str(IPv4Network((host,24),strict=False)[1])
        setup=sk.unpack((donor("vm")[0]/"init.cpio.gz").read_bytes())["setup"][0]
        (dest/"vm_setup.h").write_text("static const unsigned char setup_bytes[]={"+
                                       ",".join(map(str,setup))+"};\n")
        l1.compile_arm(dest,"init",["-static",'-DL1_ROUTER="'+router+'"',HERE/"layout_net_init.c"])
        ram["init"]=((dest/"init").read_bytes(),*ram["init"][1:])
        for name in ("l1.nft","l1-time"):
            ram[name]=board[name]
        same_layout(board,ram)
    elif mode=="missing":
        ld="lib/ld-linux-aarch64.so.1"
        ram[ld]=(b"/run/net/lib/ld-linux-aarch64.so.1",*ram[ld][1:])
    elif mode=="reject":
        ram["l1.nft"]=(b"invalid table\n",*ram["l1.nft"][1:])
    else:
        raise ValueError("expected network, missing or reject")
    if mode!="network":
        # HUP may let the VM guardian power off before PID1's next waitpid.
        # Capture the exec result in the waiting observer before that race.
        require(info["generated"]["init.c"]==sha(src/"init.c"),"observer source drift")
        failure = 'acm_note("exec-errno",errno);' if ACM else ''
        code=only((src/"init.c").read_text(), "execl(bin,bin,arg,NULL);"+failure+"_exit(82);",
                  'execl(bin,bin,arg,NULL);dprintf(2,"exec %s errno=%d\\n",bin,errno);_exit(82);')
        code=only(code, "WEXITSTATUS(st))_exit(83);",
                  'WEXITSTATUS(st)){dprintf(2,"failure %s exit=%d\\n",bin,WEXITSTATUS(st));_exit(83);}')
        (dest/"init.c").write_text(only(code,"int st;if(p<0||waitpid(p,&st,0)",
                                        "int st=-1;if(p<0||waitpid(p,&st,0)"))
        l1.compile_arm(dest,"init",["-static","-ffunction-sections","-fdata-sections",
            "-Wl,--gc-sections","-Wno-unused-function","-Wno-misleading-indentation",
            "-I",src,"-I",SRC/"native-init","-I",SK,"-I",SRC/"mainline/s22plus_soak_h0",
            "-DSOAK_DURATION=1800","-DSTATION_VM","-DBACKUP_VM","-DCANARY_H0_VM",
            dest/"init.c",src/"meter.c"])
        ram["init"]=((dest/"init").read_bytes(),*ram["init"][1:])
    blob=sk.archive(ram)
    (dest/"init.cpio.gz").write_bytes(blob)
    cmd,_,_=lab.command(dest,dest/"lan.pcap",[0]*4)
    for net in ("lan","usb"):
        i,=[i for i,s in enumerate(cmd) if str(s).startswith("user,id="+net+",restrict=on,")]
        cmd[i]=f"hubport,id={net},hubid=0"
    require("-drive" not in cmd and not any(str(x).startswith(("tap,","user,")) for x in cmd),
            "non-isolated VM")
    console=dest/"console.log"
    with console.open("xb") as out:
        subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,
                       env=dict(LD_LIBRARY_PATH=str(lab.sta.vm.QROOT/"usr/lib/x86_64-linux-gnu"),LANG="C"),
                       check=True,timeout=280 if mode=="network" else 45)
    lines=console.read_text()
    if mode=="network":
        require("L1 network PASS\n" in lines and "L1 nft rc=0\n" in lines,"real board filter")
        result=check_time(lines)
    else:
        symptom=("exec /l1-filter errno=2\n" if mode=="missing" else "L1 nft rc=-1\n")
        code=82 if mode=="missing" else 1
        require(symptom in lines and f"failure /l1-filter exit={code}\n" in lines
                and "SOAK return active=0 armed=0 rows=0 " in lines
                and not any(tag in lines for tag in ("BV21 route accepted","SOAK VM listening","SOAK long "))
                and (("L1 nft rc=" in lines)==(mode=="reject")),"pre-route stop")
        result="UNARMED_RETURN"
    record=dict(mode=mode,source=pin(src/"build-sk02.json"),archive=sha(dest/"init.cpio.gz"),
                kernel=sha(l1.IMAGE),rules=l1.build.sha(ram["l1.nft"][0]),console=pin(console),
                result=result,authority=False,device_actions=0)
    print(mode,publish(dest/"result.json",record)["sha256"])


if __name__=="__main__":
    os.umask(0o077)
    case,src,out=sys.argv[1:]
    require(all((LAB/x).parent==LAB and (LAB/x).resolve()==LAB/x for x in (src,out)),"direct lab directory")
    exercise(LAB/src, LAB/out, case)
