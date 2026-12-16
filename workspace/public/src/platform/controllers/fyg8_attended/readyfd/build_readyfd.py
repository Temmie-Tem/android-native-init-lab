"""Offline STA1 derivative. Only PID 1's socket lifetime changes."""
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"early"))
import build_station as base
from s22plus_native_records_v3 import require

REFERENCE = base.OUT/"s22plus-v2-control-qualification-20261216/01/build"
INIT = {False:"fdfc83ba6f7273097d87dad761970ca72de35ac24d36bca4af52e890c4a9e480",
        True:"1a3dbc4bf1885350e4adbfcb066433a11e6666c5c4d079a13e900f809b2e1e63"}
SOURCE = {False:"1b04790ef3091c214a00c788ba9e85ddca03daef2ef0422917da586b67f3f9b7",
          True:"651411ab671628d8fdec8d6bf60f8502d4f601d87622ef0d5e95c09065bd8b42"}
RELAY = "c2cec71131523612834329f9a14878245c1803c3bd7a5ba3294405667d199a92"
FORK = """    pid_t child_pid=fork();
    if(!child_pid)_exit(observe());"""
PAIR = """    int ready[2];
    pid_t child_pid=-1;
    if(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,ready)){
        child_pid=fork();
        if(!child_pid){
            close(ready[0]);
            _exit(observe());
        }
        close(ready[1]);
        if(child_pid<0)close(ready[0]);
    }"""
WAIT_END = """        usleep(50000);
    }
#ifdef STATION_VM"""
CLOSE = """        usleep(50000);
    }
    if(child_pid>0)close(ready[0]);
#ifdef STATION_VM"""


def render(source):
    return base.only(base.only(source, FORK, PAIR), WAIT_END, CLOSE)


def generate(folder, virtual):
    donor = REFERENCE/("vm" if virtual else "board")
    base.generate(folder, virtual)
    require(base.sha(folder/"init")==base.sha(donor/"init")==INIT[virtual]
            and base.sha(folder/"init.c")==base.sha(donor/"init.c")==SOURCE[virtual]
            and base.sha(folder/"transport")==base.sha(donor/"transport")==RELAY,
            "not the verified STA1 baseline")
    for name in ("board.inc","transport.go","phase_peer.h","peer_constants.h"):
        require((folder/name).read_bytes()==(donor/name).read_bytes(), "STA1 input drift")
    src = folder/"init.c"
    src.write_text(render(src.read_text()))
    args = ["aarch64-linux-gnu-gcc","-std=gnu11","-O2","-static","-s","-ffunction-sections",
            "-fdata-sections","-Wl,--gc-sections","-Wall","-Werror","-Wno-unused-function",
            "-Wno-misleading-indentation","-I",base.SRC/"native-init",src]
    args += ["-DSTATION_VM","-DBACKUP_VM","-DCANARY_H0_VM"] if virtual else [base.GUARD]
    subprocess.run([*args,"-o",folder/"init"],check=True)
    require(b"ARM aarch64" in subprocess.check_output(["file",folder/"init"])
            and base.sha(folder/"init")!=INIT[virtual], "unchanged or wrong guest")


def create(folder):
    require(__debug__ and folder.resolve()==folder and folder.is_relative_to(base.OUT)
            and folder.name in ("vm","board"), "new H0 build only")
    virtual = folder.name=="vm"
    folder.mkdir(mode=0o700)
    base.build.credentials(folder/"keys")
    generate(folder, virtual)
    data=base.archive(folder,virtual)
    (folder/"init.cpio.gz").write_bytes(data)
    info=dict(vm=virtual,device_actions=0,authority=False,kernel=base.build.PERF_SHA,
              initramfs=base.sha(folder/"init.cpio.gz"),
              components={n:base.sha(folder/n) for n in ("init","transport")})
    (folder/"build.json").write_text(json.dumps(info,sort_keys=True)+"\n")
    print(folder.name,info["initramfs"])


if __name__=="__main__":
    os.umask(0o077)
    create(Path(sys.argv[1]).absolute())
