"""H0 only. Rebuild the successful STA1 ready pair, isolate the child mounts."""
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"readyfd"))
import build_readyfd as pair
from build_readyfd import base, require, RELAY

REFERENCE = base.OUT/"s22plus-v2-reread-qualification-20261216/01/build"
INIT = {False:"78126bd0fa338e8d961b63c511d928fdcc2b15bd84a1c901d05d4a30190601c5",
        True:"4631e0e0b8591e7801399f1f5baf9ab6d1b704e06253043aa1399a78c09af4af"}
SOURCE = {False:"0d3768d1605a6f17c7613b2bfcc081b3def00dd2f5d050593320b311f1b3b7d3",
          True:"4d7e10302ae234fd3ab316e1215051226d06d48a731b8070377869171d48600a"}
START = "static int observe(void)\n{\n"
ISOLATE = '    if(unshare(CLONE_NEWNS) || mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL))return 20;\n'


def render(source, virtual):
    # The kernel opens firmware files via init_task's root. Only after the
    # authenticated permit, select the same bytes behind the private bind.
    if not virtual:
        source = base.only(source,
            'syswrite("/sys/module/firmware_class/parameters/path","/run/net/fw");',
            'syswrite("/sys/module/firmware_class/parameters/path","/network/fw");')
    else:
        require("firmware_class/parameters/path" not in source, "unexpected virtual firmware")

    source = base.only(source, "#include <signal.h>", "#include <signal.h>\n#include <sched.h>")
    return base.only(source, START, START + ISOLATE)


def generate(folder, virtual):
    donor = REFERENCE/("vm" if virtual else "board")
    pair.generate(folder, virtual)
    require(base.sha(folder/"init")==base.sha(donor/"init")==INIT[virtual]
            and base.sha(folder/"init.c")==base.sha(donor/"init.c")==SOURCE[virtual]
            and base.sha(folder/"transport")==base.sha(donor/"transport")==RELAY,
            "not the verified REREAD baseline")
    for name in ("board.inc","transport.go","phase_peer.h","peer_constants.h"):
        require((folder/name).read_bytes()==(donor/name).read_bytes(), "STA1 input drift")
    src = folder/"init.c"
    src.write_text(render(src.read_text(), virtual))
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
