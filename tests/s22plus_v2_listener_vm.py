"""Offline-only, test copies of the sealed VM input. python3 -I -B tests/s22plus_v2_listener_vm.py"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve()
SRC = HERE.parents[1]/"workspace/public/src"
sys.path.insert(0, str(SRC/"platform/controllers/fyg8_attended/listener"))
from build_listener import base, REFERENCE, SOURCE, render
from station_vm import run, vm
from s22plus_native_records_v3 import pin, publish, read, require

ROOT = base.OUT/"s22plus-v2-listener-qualification-20261216"
CASES = {
    "socket": ["EMFILE"],
    "occupied": ["INUSE"],
    "stale": ["INUSE"],
    "file": ["INUSE"],
    "missing": ["ENOENT"],
    "listen": ["LISTEN_ERROR"],
    "instrumented": ["LISTEN","TLS","WORK"],
}


def boot(folder, case):
    require(__debug__ and case in CASES and folder.resolve()==folder and folder.parent==ROOT
            and folder.name.startswith("fdvm-") and os.geteuid()==0
            and os.readlink("/proc/self/ns/net")!=os.environ["HOST_NETWORK"]
            and os.readlink("/proc/self/ns/mnt")!=os.environ["HOST_MOUNT"], "isolated test only")
    root=folder/case
    root.mkdir(mode=0o700)
    (root/"tests").mkdir()
    src=root/"vm"
    donor=REFERENCE/"vm"
    current=ROOT/"01/build/vm"
    require(base.sha(donor/"init.c")==SOURCE[True] and
            render((donor/"init.c").read_text())==(current/"init.c").read_text(), "unexpected input")
    shutil.copytree(current,src)
    info=read(src/"build.json")
    require(info["vm"] is True and base.sha(src/"init")==info["components"]["init"]
            and info["initramfs"]==base.sha(src/"init.cpio.gz")
            and info["kernel"]==base.sha(base.build.PERF_KERNEL)==base.build.PERF_SHA, "wrong fixture")
    args=["aarch64-linux-gnu-gcc","-std=gnu11","-O2","-static","-s","-ffunction-sections",
          "-fdata-sections","-Wl,--gc-sections","-Wall","-Werror","-Wno-unused-function",
          "-Wno-misleading-indentation","-I",SRC/"native-init","-DSTATION_VM","-DBACKUP_VM",
          "-DCANARY_H0_VM",src/"init.c",HERE.with_suffix(".c")]
    if case=="socket":args.append("-DFAIL_SOCKET")
    if case in ("occupied","stale","file"):args.append("-DBUSY")
    if case=="stale":args.append("-DSTALE_SOCKET")
    if case=="file":args.append("-DREGULAR_FILE")
    if case=="missing":args.append("-DNO_DIRECTORY")
    if case=="listen":args.append("-DFAIL_LISTEN")
    for name in ("socketpair","fork","close","close_range","send","reboot","socket","bind","listen"):
        args.append("-Wl,--wrap="+name)
    subprocess.run([*args,"-o",src/"init"],check=True)
    entries=base.unpack((src/"init.cpio.gz").read_bytes())
    require(entries["control"][1:4]==(0o40700,0,0), "control is not private")
    if case=="missing":del entries["control"]
    entries["init"]=((src/"init").read_bytes(),*entries["init"][1:])
    entries["diag"]=(b"diag=sent\n",0o100400,0,0,0)
    (src/"init.cpio.gz").write_bytes(base.codec().archive(entries))
    info["initramfs"]=base.sha(src/"init.cpio.gz")
    info["components"]["init"]=base.sha(src/"init")
    (src/"build.json").unlink()
    publish(src/"build.json",info)
    sent=case=="instrumented"
    if sent:
        run(root,"sent")
        require(len(read(root/"tests/sent/result.json")["proof"]["events"])==27, "stage count")
        log=root/"tests/sent/serial.log"
    else:
        cmd=vm.command(src,2,base.build.PERF_KERNEL)
        cmd=cmd[:cmd.index("-drive")]+["-nic","none"]
        log=root/"serial.log"
        with log.open("xb") as out:
            subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,
                           env=dict(LD_LIBRARY_PATH=str(vm.QROOT/"usr/lib/x86_64-linux-gnu"),LANG="C"),
                           timeout=38,check=True)
    lines=log.read_bytes().splitlines()
    markers=sorted(s[3:].decode() for s in lines if s.startswith(b"FD_"))
    expected=CASES[case]+["PAIR","PARENT","OBSERVER","CLEAN"]
    returns=[s for s in lines if s.startswith(b"STATION_VM_RETURN")]
    require(returns==[b"STATION_VM_RETURN status="+(b"0" if sent else str(21<<8).encode())]
            and markers==sorted(expected), "unexpected FD lifetime or PID1 return")
    require(not any(b"FD_ERROR" in row for row in lines), "descriptor checks")
    publish(root/"check.json",dict(case=case,physical=False,markers=markers,serial=pin(log),
                                   status=returns[0].decode(),fixture=info["initramfs"]))


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)==1:
        out=tempfile.mkdtemp(prefix="fdvm-",dir=ROOT)
        print(Path(out).name,flush=True)
        env=dict(os.environ,HOST_NETWORK=os.readlink("/proc/self/ns/net"),HOST_MOUNT=os.readlink("/proc/self/ns/mnt"))
        for case in CASES:
            subprocess.run(["unshare","--user","--map-root-user","--net","--mount","--pid","--fork",
                            "--kill-child","--mount-proc",sys.executable,"-I","-B",HERE,out,case],env=env,check=True)
            print(case,"PASS",flush=True)
    else:
        boot(Path(sys.argv[1]),sys.argv[2])
