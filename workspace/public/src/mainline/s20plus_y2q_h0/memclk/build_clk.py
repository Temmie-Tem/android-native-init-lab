"""Same two pinned memladder kernels with a per-clock experiment."""
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
LADDER = HERE.parent/"memladder"
sys.path.insert(0, str(LADDER))
import build_ladder as prior
from build_ladder import b, builder, prev, app, paths, read, run, local_adapter, TOOLS

read(LADDER/"build_ladder.py", "661413410c1dcb8acf03a65349e23c5b4850ffef067fd922ab1d6b96cb1d6fcc")
D = prior.D.with_name("s20plus-y2q-usb-ssh-memclk-20261223")
prior.D = app.D = builder.D = prev.prev.D = prev.D = b.D = D
PINS = prior.PINS.copy()
prior.PINS = builder.PINS = prev.PINS = prev.prev.PINS = b.PINS = PINS
for k, pin in PINS.items():
    builder.ref.PINS[k] = (builder.ref.PINS[k][0], *pin)


def clock_source(src):
    read(LADDER/"ladder.c", "35d2394cd17732fefdff0199120f0864e569c458a78004ccd0b079a441d9269b")
    read(LADDER/"ladder.h", "e01e835584ba0772dd7250d66a29458b9ddf21c77d057c45c35aad1a970e1e0d")
    read(LADDER/"ladder.patch", "707de79cb21777adf3a303f55c5c3095e01da3e18bd006cd3f2ce4798242e3b0")
    prior.ladder_source(src)
    shutil.copyfile(HERE/"gates.inc", src/"drivers/clk/gates.inc")
    shutil.copyfile(HERE/"quick.inc", src/"init/quick.inc")
    run("patch", "--batch", "--fuzz=0", "--no-backup-if-mismatch", "-p1",
        cwd=src, input=(HERE/"clock.patch").read_bytes())


builder.reduced = clock_source

if __name__=="__main__":
    assert __debug__ and D == D.resolve()
    os.umask(0o077)
    os.environ["TMPDIR"] = str(D/"tmp")
    step, = sys.argv[1:]
    if step == "setup":
        builder.ref.setup(D)
        for mode in PINS:
            src,obj = paths(D, mode)
            run(src/"scripts/config","--file",obj/".config","-e","INTERCONNECT_QCOM_OSM_L3","-e","QCOM_LLCC")
            run("bash",builder.BASE/"configure.sh",D,mode,"olddefconfig")
            read(obj/".config",PINS[mode][0])
    elif step == "build":
        builder.build(10)
    elif step in ("package","audit"):
        if step == "package":
            read(TOOLS/"memlat.c","21086bf53eaff70bb3240ba2f163061fe3393ab99e5eb0cad83138cb2b563a69")
            out = D/"candidate/ramfs/memlat"
            run("aarch64-linux-gnu-gcc", "-O3", "-static", "-s", "-Wall", "-Wextra", "-Werror",
                TOOLS/"memlat.c", "-o", out)
            run("file", out)
        getattr(builder,step)()
    else:
        raise ValueError(step)
