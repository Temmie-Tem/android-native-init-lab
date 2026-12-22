"""Offline y2q mux candidate. Use a fresh private copy of the pre-checkpoint G3 tree."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build_consolidated import local_adapter, loader

ROUTE = HERE.parent / "usb-route-receipt"
CONFIG = "807e00186a624f3ef9dacebfa4242d563707fb2acf990b6e3ac8942d3cc6e9ee"
BOARD = "5237751d0b422ac5ba93819aecabf106206ef36db13f08a9ca45821b30b81ced"


def recipe(exp):
    # Retain the original compiler, getpid binding, initrd extent, loader and AP
    # checks. Replace only PID 1 preparation and the profile/reader identity.
    path = HERE.parent / "usb-control/build.py"
    pin = "5820dd57cae4b22eddab24e44edddef5aa90a86e958e57641ac72f84b4731a6b"
    text = loader.read_bound(path, pin).decode()
    original = text[text.index("    (c/'return-key.h')"):text.index("    elf=c/'ramfs/init'")]
    init, = (line.split()[2] for line in (exp / "reference/initramfs.list").read_text().splitlines()
             if line.startswith("file /init "))
    changes = [
        (original, "    prepare_mux(c)\n"),
        ("'-Os','-static'", "'-Os','-static','-ffunction-sections','-fdata-sections','-Wl,--gc-sections','-I',mux_dir"),
        ("str(prior),str(c)", "old_init,str(elf)"),
        ("prior/'kernel-build/usr/gen_init_cpio'", "prior/'gen_init_cpio'"),
        ("profile='usb-commanded-download-h0'", "profile='usb-mux-opp-h0'"),
        ("reader_sha=sha(Path(reader.__file__))", "reader_sha=sha(route_reader)"),
    ]
    mod = local_adapter(path, pin, changes, dict(prepare_mux=prepare_mux, mux_dir=HERE, old_init=init,
                                               route_reader=ROUTE / "reader.py"))
    mod.d, mod.c, mod.prior = exp, exp / "candidate", exp / "reference"
    return mod


def prepare_mux(c):
    src = c / "linux-6.18"
    (c / "ramfs").mkdir(exist_ok=True)
    shutil.copyfile(HERE.parent / "init.c", c / "init.c")
    shutil.copyfile(ROUTE / "receipt.h", src / "init/receipt.h")
    shutil.copyfile(ROUTE / "kernel.inc", src / "init/y2q-route.inc")
    # Reuse just the kernel half. No old USB Download or command listener.
    patch = (ROUTE / "instrument.patch").read_bytes()
    for data in ((HERE / "init.patch").read_bytes(), patch[patch.index(b"--- a/linux-6.18/"):]):
        subprocess.run(["patch", "--batch", "--fuzz=0", "-p1"], input=data, cwd=c, check=True)
    path = src / "drivers/pmdomain/qcom/Kconfig"
    code = path.read_text()
    at = code.index("\n\thelp", code.index("config QCOM_RPMHPD\n"))
    path.write_text(code[:at] + "\n\tselect PM_OPP" + code[at:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("step", choices=("prepare", "kernel", "package"))
    args = parser.parse_args()
    exp = args.experiment.resolve(strict=True)
    if exp.parent != loader.PRIVATE / "analysis":
        parser.error("private analysis directory required")
    mod = recipe(exp)
    obj = mod.c / "kernel-build"
    if args.step == "prepare":
        obj.mkdir(exist_ok=True)
        if (mod.c / "build-id.h").exists():
            parser.error("use a fresh candidate")
        loader.read_bound(mod.prior / "gen_init_cpio", "45316da675e61ceda74e25b7f2f96e28e896fc6a116f61509f507b588fe133e7")
        loader.read_bound(mod.prior / "board.dtb", BOARD)
        (obj / ".config").write_bytes(loader.read_bound(mod.prior / ".config", CONFIG))
        mod.prepare()
    elif args.step == "kernel":
        env = dict(os.environ, KBUILD_BUILD_USER="lab", KBUILD_BUILD_HOST="y2q",
                   KBUILD_BUILD_VERSION="1", KBUILD_BUILD_TIMESTAMP="2026-12-23 00:00:00 UTC")
        for target in ("olddefconfig", "Image"):
            subprocess.run(["make", "-s", "-C", mod.c / "linux-6.18", f"O={obj}",
                            "ARCH=arm64", "CROSS_COMPILE=aarch64-linux-gnu-", "-j3", target],
                           env=env, check=True)
            loader.read_bound(obj / ".config", CONFIG)
    else:
        loader.read_bound(obj / ".config", CONFIG)
        loader.read_bound(mod.c / "board.dtb", BOARD)
        loader.read_bound(mod.prior / "compose.c", "1446b9f5f640d61fbeeddfc527d47e4088256b5d9cf024a9ca76f31c0a8e0b2a")
        mod.package()


if __name__ == "__main__":
    main()
