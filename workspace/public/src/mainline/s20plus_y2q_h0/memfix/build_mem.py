"""Build the staged y2q memory comparison on the final long-off sources."""
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
OFF = HERE.parent/"long-off"
sys.path.insert(0, str(OFF))
import build_off as prev
from build_off import LONG, Z, b, local_adapter, paths, read, run
read(OFF/"build_off.py", "c9118f36214e5fe743c76e159672a6ed026f293b2f0c3b592279eee50b5e6185")
builder = prev.builder
D = prev.D.with_name("s20plus-y2q-usb-ssh-memfix-20261223")
builder.D = prev.prev.D = b.D = D
PINS = builder.PINS
for key, (digest, size) in PINS.items():
    builder.ref.PINS[key] = (builder.ref.PINS[key][0], digest, size)
pins = {
    "drivers/interconnect/qcom/bcm-voter.c": "f482cad4f35ff5c144ce802baf9f8d9591770830a860feb79be9fc6a1c80aa83",
    "drivers/interconnect/qcom/icc-rpmh.c": "64a784641f651e7bc2d0b214d4d85e3c0990eee51e4d9a99286e83c8e52e4719",
    "drivers/soc/qcom/rpmh-rsc.c": "2639a01d14f7f0b6b77826d86cf5d1e579e51865187f21f343b2f3c7f7be6f59",
    "drivers/pmdomain/qcom/rpmhpd.c": "893235332504640132593179aadb8821003ae2426b1bcb1e6ac0421729ae40d5",
}


def prepare(src):
    prev.reduced(src)
    mode = "model" if src.name == "model-src" else "board"
    original = paths(builder.ref.BASE, mode)[0]
    for path, pin in pins.items():
        if mode == "model" and path.endswith("rpmh-rsc.c"):
            pin = "799ca0b1a14b09aac92a529200c4cdfdd9ddd7556e8e4d553eea062699b79512"
        (src/path).write_bytes(read(original/path, pin))
    read(src/"init/bandwidth.h", "7d6399f90550223bd432f9d000e0340d367db36ba3f69ff0be3c4dcb579c2817")
    for name, target in (("mempath.h","include/linux"), ("steps.h","init"),
                         ("voter.inc","drivers/interconnect/qcom"), ("rsc.inc","drivers/soc/qcom")):
        shutil.copyfile(HERE/name, src/target/name)
    run("patch", "--batch", "--fuzz=0", "--no-backup-if-mismatch", "-p1",
        cwd=src, input=(HERE/"memory.patch").read_bytes())


def extend(path, pin, changes, bindings):
    if path.name == "build_base.py":
        changes = [*changes, ('file /bin/bench {c}/ramfs/bench',
                    'file /bin/memlat {c}/ramfs/memlat 0755 0 0\\nfile /bin/bench {c}/ramfs/bench')]
        if any("len(entries)" in a for a,_ in changes):
            changes.extend([("len(entries) == 51","len(entries) == 52"),
                            ('"bin/status",','"bin/memlat", "bin/status",')])
    return local_adapter(path, pin, changes, bindings)


builder.reduced = prepare
builder.local_adapter = extend

if __name__ == "__main__":
    assert __debug__ and D == D.resolve()
    os.umask(0o077)
    os.environ["TMPDIR"] = str(D/"tmp")
    step, = sys.argv[1:]
    if step == "build":
        builder.build(10)
    elif step in ("setup","package","audit"):
        if step == "package":
            out = D/"candidate/ramfs/memlat"
            run("aarch64-linux-gnu-gcc", "-O3", "-static", "-s", "-Wall", "-Wextra", "-Werror",
                HERE/"memlat.c", "-o", out)
            run("file", out)
        getattr(builder,step)()
    else:
        raise ValueError(step)
