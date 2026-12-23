"""One kernel, guest identity and ramdisk. Only the loader argument changes."""
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
CLK = HERE.parent/"memclk"
sys.path.insert(0, str(CLK))
import build_clk as prior
from build_clk import b, builder, prev, app, paths, read, run, local_adapter, TOOLS, LADDER

read(CLK/"build_clk.py", "4b9e76c5871cbc8e30bb838e21866eb2eb175bbef38a5f0db0dcc31ded20466f")
read(CLK/"clock.patch", "171223bca6fc83105136e12ccc02e89febbb1d0560141643c2743679b1383f77")
read(LADDER/"variants.py", "a2406aaa9e40f56027a6efc1f3ca7404170ca2f4ac5a9e23f44b5e5c68a86e78")
FLAGS = {
    "a": "y2q_settle=40",
    "b": "y2q_keep=gcc_disp_hf_axi_clk",
    "c": "y2q_keep=*,!gcc_disp_hf_axi_clk,!gcc_disp_sf_axi_clk,!gcc_disp_xo_clk",
}
ROOTS = {k: prior.D.with_name(f"s20plus-y2q-usb-ssh-memsettle-{k}-20261223") for k in FLAGS}
D = ROOTS["a"]
prior.D = prior.prior.D = app.D = builder.D = prev.prev.D = prev.D = b.D = D
PINS = prior.PINS
import variants

assert variants.D == D


def source(src):
    prior.clock_source(src)
    parent = read(CLK/"gates.inc", "f51ad549100a2d7820d09995b8c9053fca2d0a8ff06c2f730bb026fe8eac7a9f")
    target = src/"drivers/clk"
    # The exact parent balance and two measurements remain from memclk.
    (target/"parent.inc").write_bytes(parent[parent.index(b"/* SDCC2"):])
    (target/"gates.inc").unlink()
    for name in ("settle.inc", "settle-model.inc"):
        shutil.copyfile(HERE/name, target/name)
    run("patch", "--batch", "--fuzz=0", "--no-backup-if-mismatch", "-p1",
        cwd=src, input=(HERE/"settle.patch").read_bytes())


builder.reduced = source


def first_adapter(path, pin, changes, bindings):
    assert path == builder.ref.CONTROL
    def insert(comp):
        token = '"rdinit=/init cpuidle.off=1"'
        text = comp.read_text()
        assert text.count(token) == 1
        comp.write_text(text.replace(token, token[:-1]+" "+FLAGS["a"]+'"'))
    old = "shutil.copyfile(prior/'compose.c',comp)"
    return local_adapter(path, pin, changes+[(old, old+";insert(comp)")], dict(bindings, insert=insert))


def check(key, boot):
    d, flag = ROOTS[key], FLAGS[key]
    if boot:
        handoff = local_adapter(b.SSH/"handoff.py",
            "c7985399673f836e43cd73c492d0b791aaa84cf36926bb5064dc7db0c48d26b5", [], {})
        handoff.run(d, "controls", [f"board-{i}" for i in range(6)])
    variants.verify(d, flag)
    for mode in PINS:
        read(paths(d, mode)[1]/".config", PINS[mode][0])
        raw = (paths(D, mode)[1]/"arch/arm64/boot/Image").read_bytes()
        assert (b"lab,settle-persistent" in raw) == (mode == "model")
        assert all(s in raw for s in [b"Y2Q_SWEEP", b"y2q_settle=", b"y2q_keep=", b"Y2Q_RESTORE"])
    for f in ["link.env", "candidate/ramfs/memlat", "candidate/ramfs/bench"]:
        assert (D/f).read_bytes() == (d/f).read_bytes()


if __name__ == "__main__":
    assert __debug__ and D.resolve() == D
    os.umask(0o077)
    step, *args = sys.argv[1:]
    key, = args or ["a"]
    d = ROOTS[key]
    os.environ["TMPDIR"] = str(d/"tmp")
    if step == "setup" and key == "a":
        builder.ref.setup(D)
        for mode in PINS:
            src, obj = paths(D, mode)
            run(src/"scripts/config","--file",obj/".config","-e","INTERCONNECT_QCOM_OSM_L3","-e","QCOM_LLCC")
            run("bash",builder.BASE/"configure.sh",D,mode,"olddefconfig")
            read(obj/".config",PINS[mode][0])
    elif step == "build" and key == "a":
        builder.build(10)
    elif step == "package":
        if key == "a":
            read(TOOLS/"memlat.c","21086bf53eaff70bb3240ba2f163061fe3393ab99e5eb0cad83138cb2b563a69")
            out = D/"candidate/ramfs/memlat"
            run("aarch64-linux-gnu-gcc", "-O3", "-static", "-s", "-Wall", "-Wextra", "-Werror",
                TOOLS/"memlat.c", "-o", out)
            run("file", out)
            builder.ref.local_adapter = first_adapter
            builder.package()
        else:
            variants.package(d, FLAGS[key])
        builder.ref.local_adapter = local_adapter
        builder.D = d
        builder.audit()
    elif step in ("check", "verify"):
        check(key, step == "check")
    else:
        raise ValueError(step)
