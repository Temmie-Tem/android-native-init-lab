"""Bounded SM8250 memory/CPU experiments on the long-off base."""
from pathlib import Path
import os
import shutil
import sys

HERE = Path(__file__).resolve().parent
LADDER = HERE.parent/"memladder"
sys.path.insert(0, str(LADDER))
import build_ladder as prior
from build_ladder import b, builder, prev, app, paths, read, run, local_adapter, TOOLS

read(LADDER/"build_ladder.py", "661413410c1dcb8acf03a65349e23c5b4850ffef067fd922ab1d6b96cb1d6fcc")
read(LADDER/"ladder.patch", "707de79cb21777adf3a303f55c5c3095e01da3e18bd006cd3f2ce4798242e3b0")
HF = read(HERE.parent/"memsettle/hold-hf.patch", "68d36571e72f5aae3ad0b023a6d77d1b502ae1d91dbc186fbdd3fe3c68228540")
D = prior.D.with_name("s20plus-y2q-usb-ssh-memstep-20261223")
prior.D = app.D = builder.D = prev.prev.D = prev.D = b.D = D
PINS = prior.PINS.copy()
prior.PINS = builder.PINS = prev.PINS = prev.prev.PINS = b.PINS = PINS
for k, pin in PINS.items():
    builder.ref.PINS[k] = (builder.ref.PINS[k][0], *pin)


def step_source(src):
    prior.ladder_source(src)
    mode = "model" if src.name == "model-src" else "board"
    original = paths(builder.ref.BASE, mode)[0]
    # Remove the diagnostic probe, sync, power domain and clk.c hooks.
    for f in ("init/main.c", "drivers/base/dd.c", "drivers/base/core.c",
              "drivers/clk/clk.c", "drivers/pmdomain/core.c", "drivers/clk/qcom/gcc-sm8250.c",
              "drivers/interconnect/qcom/bcm-voter.c", "drivers/interconnect/qcom/icc-rpmh.c"):
        shutil.copyfile(original/f,src/f)
    shutil.copyfile(HERE/"period.c", src/"init/ladder.c")
    shutil.copyfile(HERE/"bcm.inc", src/"drivers/interconnect/qcom/bcm.inc")
    shutil.copyfile(HERE/"window.h", src/"init/lease.h")
    for name in ("step.h","worker.inc"):
        shutil.copyfile(HERE/name,src/"init"/name)
    for delta in (HF, (HERE/"step.patch").read_bytes()):
        run("patch", "--batch", "--fuzz=0", "--no-backup-if-mismatch", "-p1", cwd=src, input=delta)


def add_tool(path, pin, changes, bindings):
    if path.name == "build_base.py":
        changes = [*changes, ('file /bin/bench {c}/ramfs/bench',
            'file /bin/memrun {tool} 0755 0 0\\nfile /bin/memlat {c}/ramfs/memlat 0755 0 0\\nfile /bin/bench {c}/ramfs/bench')]
        bindings = dict(bindings, tool=HERE/"memrun")
        if any("len(entries)" in x for x,_ in changes):
            changes.extend([("len(entries) == 51","len(entries) == 53"),
                            ('"bin/status",','"bin/memrun", "bin/memlat", "bin/status",')])
    return local_adapter(path,pin,changes,bindings)


builder.reduced = step_source
builder.local_adapter = add_tool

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
