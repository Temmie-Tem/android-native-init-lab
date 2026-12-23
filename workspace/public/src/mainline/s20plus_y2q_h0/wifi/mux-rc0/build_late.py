"""Offline build in a fresh private analysis directory.

Copy B's reference/, candidate/linux-7.2.11/, model-src/ and the two .config
files at their original relative locations. Never hardlink to the donor.
Use the normal local handoff and original-BOOT inputs. Pass this directory
then prepare, kernel, package and model in separate invocations. The model
uses a different config, tree and Image. It must never be packaged.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
Y = HERE.parents[1]
sys.path.insert(0, str(Y))
from build_consolidated import local_adapter, loader

base = local_adapter(Y / "ram-acm-7/build.py",
    "0e308e6aa5c3154a0ca43d8b47dedc9cc868b2d72cdd3d095abe158fe0f1dc14", [], {})
read = loader.read_bound
run = base.run
CONFIG = {
    "kernel-build": "3a171948fa11a18b185a3ae0fd163c37506103bc98ab44a0f94ad7c88dadb9f4",
    "usb-model-kernel": "6f944cdd5c37837f94a1f078385ea5c1e3f72e4a71773472b0a0d3689b88d8ca",
}


def patch(path, name):
    run("patch", "--no-backup-if-mismatch", "--batch", "--forward", "-F0",
        "-p1", input=(HERE / name).read_bytes(), cwd=path)


def prepare_init(c, link):
    base.prepare_init(c, False)
    patch(c, "../../usb-mux/slot.patch")
    patch(c, "first.patch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("step", choices=["prepare", "kernel", "model", "package"])
    args = parser.parse_args()
    exp = args.experiment.resolve(strict=True)
    if exp.parent != loader.PRIVATE / "analysis":
        parser.error("select an isolated analysis directory")
    mod = base.recipe(exp, True)
    mod.prepare_init = prepare_init
    mod.rc = HERE
    c = mod.c
    src = c / "linux-7.2.11"
    read(base.MUX / "mux.h", "26894c03416b7ae220493eaa1a464a1c5a8656acac652e3794fa789321683a36")
    read(base.MUX / "slot.patch", "be658ac44eedad77bf88c0b8a3afc6cfa1f64fbe8b7703fc19e8a711d9a030bf")
    read(base.MUX / "return.h", "417584726215100c36d3702fe1305f508fa9965cf1310af399643db699feef1d")
    read(mod.prior / "return.config", "786debf9140673a7a396b915610e1e3a2a369542f4f6b25a2892063d31c3b5ab")
    read(mod.prior / "initrd.gz", "bd6284b8f1cfa92a3e630b8f46cbf0aee2a972b3d1c1a7217d8160c2e3bae7ce")
    if args.step == "prepare":
        if (c / "build-id.h").exists():
            parser.error("use a new candidate")
        read(mod.prior / "gen_init_cpio", "45316da675e61ceda74e25b7f2f96e28e896fc6a116f61509f507b588fe133e7")
        run("aarch64-linux-gnu-gcc", "-E", "-nostdinc", "-undef", "-D__DTS__",
            "-x", "assembler-with-cpp", "-I", Y, "-I", src / "scripts/dtc/include-prefixes",
            "-I", src / "arch/arm64/boot/dts/qcom", HERE / "late.dts", "-o", c / "board.pp")
        run("dtc", "-I", "dts", "-O", "dtb", "-o", c / "compiled.dtb", c / "board.pp")
        mod.prepare()
        return
    read(c / "board.dtb", "dd8cdfe856bfc814418b07e596b9570083aa2325b1c8d4f73b81059f26336331")
    if args.step == "package":
        read(mod.prior / "compose.c", "1446b9f5f640d61fbeeddfc527d47e4088256b5d9cf024a9ca76f31c0a8e0b2a")
        read(c / "kernel-build/.config", CONFIG["kernel-build"])
        mod.package()
        return
    model = args.step == "model"
    obj = exp / "usb-model-kernel" if model else c / "kernel-build"
    if model:
        src = exp / "model-src"
        shutil.copyfile(c / "linux-7.2.11/init/y2q-trial-data.h", src / "init/y2q-trial-data.h")
    read(obj / ".config", CONFIG[obj.name])
    dwc = src / "drivers/pci/controller/dwc"
    read(dwc / "pcie-qcom.c", "1971fcc4ff9da6611838f08afd5e54d0e66bd3ad50a42c42ee3f9ace76b72206")
    read(dwc / "y2q-id.inc", "920ddb9213cac48a58fcc6bbe30546bdd02914de1ba708818a907b04b8a8ca0f")
    read(src / "drivers/base/platform.c", "e192ef1d8153c781c7f14096398c0eb75c7023f6f1bc81071153e1217b4cc0e0")
    read(src / "drivers/phy/qualcomm/phy-qcom-qmp-pcie.c", "656bf507affd9c47d4ac63df0e58547d4f0614c34915284f8d0dc8f0b395acaa")
    patch(src, "late.patch")
    shutil.copyfile(HERE / "worker.inc", dwc / "worker.inc")
    if model:
        patch(src, "model.patch")
        shutil.copyfile(HERE / "fixture.inc", dwc / "fixture.inc")
    make = ["make", "-s", "-C", src, f"O={obj}", "ARCH=arm64", "CROSS_COMPILE=aarch64-linux-gnu-", "-j6"]
    run(*make, "olddefconfig")
    read(obj / ".config", CONFIG[obj.name])
    subprocess.run([*make, "Image"], check=True, timeout=2400)
    read(obj / ".config", CONFIG[obj.name])


if __name__ == "__main__":
    os.umask(0o077)
    main()
