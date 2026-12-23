"""Optional loader-only controls. No kernel, init, board or key generation."""
import json
import os
import subprocess as sp
import sys
from build_ladder import D, builder, local_adapter, b

args = {"clk":"clk_ignore_unused", "pd":"pd_ignore_unused",
        "both":"clk_ignore_unused pd_ignore_unused"}


def package(d, flag):
    d.mkdir(mode=0o700)
    (d/"tmp").mkdir()
    os.environ["TMPDIR"] = str(d/"tmp")
    # These are one comparison set with identical guest identity.
    for name in ("candidate/board.dtb", "candidate/initrd.gz", "candidate/kernel-inputs.json",
                 "candidate/ramfs/init", "candidate/initramfs.list", "candidate/ramfs/bench",
                 "candidate/ramfs/memlat", "candidate/ramfs/dropbear", "candidate/kernel-build/.config",
                 "candidate/kernel-build/System.map", "candidate/kernel-build/arch/arm64/boot/Image",
                 "usb-model-kernel/.config", "link.env", *(p.relative_to(D) for p in (D/"keys").iterdir())):
        out = d/name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.hardlink_to(D/name)

    def adapt(path, pin, changes, bindings):
        assert path == builder.ref.CONTROL
        old = "shutil.copyfile(prior/'compose.c',comp)"
        new = old + ";set_args(comp)"
        return local_adapter(path, pin, changes+[(old,new)], dict(bindings,set_args=set_args))

    def set_args(path):
        original = path.read_text()
        token = '"rdinit=/init cpuidle.off=1"'
        assert original.count(token)==1
        path.write_text(original.replace(token, token[:-1]+" "+flag+'"'))

    builder.ref.local_adapter = adapt
    builder.ref.package(d)


def verify(d, flag):
    builder.D = d
    builder.audit()
    for name in ("bound-Image", "bound-board.dtb", "bound-initrd.gz"):
        path = "candidate/handoff/"+name
        assert (d/path).read_bytes() == (D/path).read_bytes()
    checks = json.loads((d/"controls/cases.json").read_text())
    assert {r['case'] for r in checks if r['unflatten_returned']} == {f"board-{i}" for i in range(6)}
    for i in range(6):
        dt = d/f"controls/board-{i}/output.dtb"
        raw = sp.check_output(["fdtget", "-ts", dt, "/chosen", "bootargs"], text=True)
        assert raw.strip()=="rdinit=/init cpuidle.off=1 "+flag
    print("Identical kernel, ramdisk, board and six verified handoffs", flag)


if __name__=="__main__":
    assert __debug__
    os.umask(0o077)
    step, key = sys.argv[1:]
    flag = args[key]
    d = D.with_name(D.name.replace("memladder-", f"memladder-{key}-"))
    if step == "package":
        package(d, flag)
    elif step == "check":
        os.environ["TMPDIR"] = str(d/"tmp")
        handoff = local_adapter(b.SSH/"handoff.py",
            "c7985399673f836e43cd73c492d0b791aaa84cf36926bb5064dc7db0c48d26b5",[],{})
        handoff.run(d, "controls", [f"board-{i}" for i in range(6)])
        verify(d, flag)
    elif step == "verify":
        verify(d, flag)
    else:
        raise ValueError(step)
