"""H0 only. Add a passive local listener to the verified mountns-02 child."""
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"mountns"))
import build_mountns as parent
from build_mountns import base, require, RELAY

REFERENCE = base.OUT/"s22plus-v2-mountns-qualification-20261216/02/build"
INIT = {False:"9e4e60a953bd092b89829fe2672b952494dc26541fd689ab0f3c09b9b19d6822",
        True:"124fad1a6c9070d195d5f8efef597edf0a7f9bbe68aba207560ed7ecfe7185ce"}
SOURCE = {False:"5ab5433127562fe209eb89d8d723a8479655c866cc7ae823bcc647eb7d76ab9f",
          True:"15b8079384f9f4011c67332ce258f03e49b6cd5dd8ae168f9bceb692b217e151"}
LISTENER = """    static const struct sockaddr_un rendezvous = {.sun_family=AF_UNIX,.sun_path="/control/session-release"};
    int release_socket=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
    if(release_socket<0 ||
       bind(release_socket,(const struct sockaddr *)&rendezvous,sizeof rendezvous) ||
       listen(release_socket,1))return 21;
"""


def render(source):
    # The observer retains this descriptor until exit. No accept or signal.
    source = base.only(source, "#include <sys/socket.h>", "#include <sys/socket.h>\n#include <sys/un.h>")
    return base.only(source, parent.ISOLATE, parent.ISOLATE + LISTENER)


def generate(folder, virtual):
    donor = REFERENCE/("vm" if virtual else "board")
    parent.generate(folder, virtual)
    require(base.sha(folder/"init")==base.sha(donor/"init")==INIT[virtual]
            and base.sha(folder/"init.c")==base.sha(donor/"init.c")==SOURCE[virtual]
            and base.sha(folder/"transport")==base.sha(donor/"transport")==RELAY,
            "not the verified mountns-02 baseline")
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
