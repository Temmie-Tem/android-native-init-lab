"""Offline SM-G986N RAM/ACM and RC0 variants. Run from the worktree root."""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
Y = HERE.parent
MUX = Y / "usb-mux"
RC = Y / "wifi/rc0"
sys.path.insert(0, str(Y))
from build_consolidated import local_adapter, loader


def run(*args, **kw):
    subprocess.run(args, check=True, timeout=60, **kw)


def port(src, ref, link):
    # Use the retained, pre-OPP-checkpoint G3 hooks as data. No 6.18 kernel
    # object or generated build identity is imported.
    def apply(data, level=1):
        run("patch", "--no-backup-if-mismatch", "--batch", "--forward", "-F0",
            f"-p{level}", input=data, cwd=src)

    patch = (RC / "rc0.patch").read_bytes()
    if link:
        # Retain the #iommu-cells fix used in the previous y2q link-ID build.
        # Vanilla 7.2.11 assumes four cells. The SM8250 map has two groups of five.
        dwc = src / "drivers/pci/controller/dwc"
        data = loader.read_bound(ref / "pcie-qcom.c",
            "c21198ea12adba3d52a0c0cf9fc950f189e529f9dea1cda44d81d8375b64c164")
        (dwc / "pcie-qcom.c").unlink()
        (dwc / "pcie-qcom.c").write_bytes(data)
        shutil.copyfile(RC / "y2q-id.inc", dwc / "y2q-id.inc")
    else:
        patch = patch[patch.index(b"--- a/drivers/usb/"):]
    apply(patch)
    for name in HOOKS:
        diff = subprocess.run(["diff", "-U1", "--label", "a/" + name, "--label", "b/" + name,
                               ref / "plain" / name, ref / "g3" / name],
                              stdout=subprocess.PIPE, timeout=10)
        if diff.returncode != 1:
            raise ValueError(f"missing G3 change in {name}")
        apply(diff.stdout)
        # Earlier hooks inserted their includes before the kernel licence.
        if b"\n // SPDX" in diff.stdout:
            path = src / name
            lines = path.read_bytes().splitlines(keepends=True)
            i = next(i for i, line in enumerate(lines) if line.startswith(b"// SPDX"))
            lines.insert(0, lines.pop(i))
            path.write_bytes(b"".join(lines))

    for name in EXTRA:
        shutil.copyfile(ref / "g3" / name, src / name)
    route = Y / "usb-route-receipt"
    shutil.copyfile(route / "receipt.h", src / "init/receipt.h")
    shutil.copyfile(route / "kernel.inc", src / "init/y2q-route.inc")
    for folder in ("drivers/i2c/busses", "drivers/soc/qcom"):
        shutil.copyfile(Y / "se0-observe/probe.h", src / folder / "se0-probe.h")
    # The PON hunks apply unchanged. The GENI check moves inside the new
    # runtime-PM helper, ahead of any firmware load or GPI setup.
    board = (Y / "usb-control/board.patch").read_bytes()
    apply(board[board.index(b"--- a/drivers/power/reset/"):])
    apply((HERE / "compat.patch").read_bytes())
    with (src / "drivers/i2c/busses/i2c-qcom-geni.c").open("ab") as out:
        for folder in ("se0-bind", "se0-power"):
            out.write((Y / folder / "trace.inc").read_bytes())
    patch = (route / "instrument.patch").read_bytes()
    apply(patch[patch.index(b"--- a/linux-6.18/"):], 2)


HOOKS = (
    "init/Makefile", "init/main.c", "kernel/sys.c", "kernel/workqueue.c",
    "drivers/base/core.c", "drivers/base/dd.c", "drivers/base/platform.c",
    "drivers/cpuidle/cpuidle-psci-domain.c", "drivers/gpio/gpiolib.c",
    "drivers/of/platform.c", "drivers/pinctrl/qcom/pinctrl-msm.c",
    "drivers/pinctrl/qcom/pinctrl-sm8250.c", "drivers/pmdomain/qcom/rpmhpd.c",
    "drivers/soc/qcom/qcom-geni-se.c", "drivers/phy/qualcomm/phy-qcom-snps-femto-v2.c",
)
EXTRA = ("init/y2q-progress.c", "include/linux/y2q-progress.h", "include/linux/y2q-se0-bind.h")


def kernel(c, ref, link):
    src = c / "linux-7.2.11"
    obj = c / "kernel-build"
    obj.mkdir(exist_ok=True)
    config = obj / ".config"
    config.write_bytes(loader.read_bound(ref / "return.config",
                       "786debf9140673a7a396b915610e1e3a2a369542f4f6b25a2892063d31c3b5ab"))
    run(src / "scripts/config", "--file", config, "--set-str", "LOCALVERSION", "-y2q-acm-h0",
        "-d", "FW_LOADER", "-d", "GPIO_SHARED_PROXY", "-d", "CLK_X1P42100_CAMCC",
        "-d", "CLK_X1P42100_VIDEOCC", "-d", "CLK_X1E80100_GCC", "-d", "IPQ_GCC_9650",
        "-d", "PINCTRL_ELIZA", "-d", "PINCTRL_HAWI", "-d", "PINCTRL_IPQ5210",
        "-d", "PINCTRL_IPQ9650", "-d", "PINCTRL_KAANAPALI", "-d", "PINCTRL_NORD",
        "-d", "PINCTRL_SHIKRA")
    make = ["make", "-s", "-C", src, f"O={obj}", "ARCH=arm64", "CROSS_COMPILE=aarch64-linux-gnu-", "-j3"]
    run(*make, "olddefconfig")
    if link:
        run(src / "scripts/config", "--file", config,
            "-e", "PCI", "-e", "PCI_MSI", "-e", "PCIE_QCOM", "-e", "PHY_QCOM_QMP",
            "-e", "PHY_QCOM_QMP_PCIE", "-d", "PHY_QCOM_QMP_COMBO", "-d", "PHY_QCOM_QMP_USB",
            "-d", "PHY_QCOM_QMP_PCIE_8996", "-d", "PHY_QCOM_QMP_UFS", "-d", "PCI_PWRCTRL_TC9563",
            "-d", "USB_DWC3_HAPS", "-d", "PCIEPORTBUS", "-d", "PCIEASPM", "-d", "HOTPLUG_PCI",
            "-d", "USB_PCI", "-d", "POWER_SEQUENCING_QCOM_WCN", "-d", "VGA_ARB", "-d", "PCI_QUIRKS")
        run(*make, "olddefconfig")
    subprocess.run([*make, "Image"], check=True, timeout=2400)


def prepare_init(c, link):
    (c / "ramfs").mkdir()
    shutil.copyfile(Y / "init.c", c / "init.c")
    shutil.copyfile(Y / "usb-control/pon-download.inc",
                    c / "linux-7.2.11/drivers/power/reset/y2q-pon-download.inc")
    for name in ("init.patch", "return.patch"):
        patch = (MUX / name).read_bytes().replace(b"linux-6.18/", b"linux-7.2.11/")
        run("patch", "--batch", "-F0", "-p1", input=patch, cwd=c)
    if link:
        run("patch", "--batch", "-F0", "-p1", input=(HERE / "acm.patch").read_bytes(), cwd=c)


def recipe(exp, link):
    # Keep the existing ELF/getpid binding, nonce, padded archive, loader and AP checks.
    path = Y / "usb-control/build.py"
    pin = "5820dd57cae4b22eddab24e44edddef5aa90a86e958e57641ac72f84b4731a6b"
    code = loader.read_bound(path, pin).decode()
    init, = (line.split()[2] for line in (exp / "reference/initramfs.list").read_text().splitlines()
             if line.startswith("file /init "))
    profile = "y2q-7-rc0-id" if link else "y2q-7-ram-acm"
    changes = [
        (code[code.index("    (c/'return-key.h')"):code.index("    elf=c/'ramfs/init'")],
         "    prepare_init(c, link)\n"),
        ("'-Os','-static'", "'-Os','-static','-ffunction-sections','-fdata-sections','-Wl,--gc-sections','-I',mux,'-I',rc"),
        ("str(prior),str(c)", "old_init,str(elf)"),
        ("prior/'kernel-build/usr/gen_init_cpio'", "prior/'gen_init_cpio'"),
        ("prior/'board.dtb'", "c/'compiled.dtb'"),
        ("linux-6.18/init/y2q-trial-data.h", "linux-7.2.11/init/y2q-trial-data.h"),
        ("profile='usb-commanded-download-h0'", f"profile='{profile}'"),
        ("reader_sha=sha(Path(reader.__file__))", "reader_sha=sha(route_reader)"),
    ]
    mod = local_adapter(path, pin, changes, dict(prepare_init=prepare_init, link=link,
                        mux=MUX, rc=RC, old_init=init, route_reader=Y / "usb-route-receipt/reader.py"))
    mod.d, mod.c, mod.prior = exp, exp / "candidate", exp / "reference"
    return mod


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("step", choices=["prepare", "kernel", "package"])
    parser.add_argument("--link", action="store_true")
    args = parser.parse_args()
    exp = args.experiment.resolve(strict=True)
    if exp.parent != loader.PRIVATE / "analysis":
        parser.error("use a private analysis directory")
    mod = recipe(exp, args.link)
    c = mod.c
    if args.step == "prepare":
        if (c / "build-id.h").exists():
            parser.error("use a fresh candidate")
        loader.read_bound(mod.prior / "gen_init_cpio", "45316da675e61ceda74e25b7f2f96e28e896fc6a116f61509f507b588fe133e7")
        src = c / "linux-7.2.11"
        port(src, mod.prior, args.link)
        run("aarch64-linux-gnu-gcc", "-E", "-nostdinc", "-undef", "-D__DTS__",
            "-x", "assembler-with-cpp", "-I", Y, "-I", src / "scripts/dtc/include-prefixes",
            "-I", src / "arch/arm64/boot/dts/qcom", RC / "rc0-id.dts" if args.link else HERE / "baseline.dts",
            "-o", c / "board.pp")
        run("dtc", "-I", "dts", "-O", "dtb", "-o", c / "compiled.dtb", c / "board.pp")
        mod.prepare()
    elif args.step == "kernel":
        kernel(c, mod.prior, args.link)
    else:
        cfg = (c / "kernel-build/.config").read_text().splitlines()
        board = (c / "board.dtb").read_bytes()
        if (b"samsung,y2q-rc0-id-only\0" in board) != args.link:
            parser.error("board variant differs")
        for name in ("PCI", "PCIE_QCOM", "PCI_MSI", "PHY_QCOM_QMP_PCIE"):
            if (f"CONFIG_{name}=y" in cfg) != args.link:
                parser.error(f"unexpected {name}")
        for name in ("I2C_CHARDEV", "I2C_QCOM_GENI", "PM_OPP", "POWER_RESET_QCOM_PON", "USB_CONFIGFS_ACM"):
            if f"CONFIG_{name}=y" not in cfg:
                parser.error(f"missing {name}")
        for name in ("MODULES", "NET", "FW_LOADER", "BLOCK", "USB_DUMMY_HCD"):
            if f"CONFIG_{name}=y" in cfg:
                parser.error(f"unexpected {name}")
        loader.read_bound(mod.prior / "compose.c", "1446b9f5f640d61fbeeddfc527d47e4088256b5d9cf024a9ca76f31c0a8e0b2a")
        mod.package()


if __name__ == "__main__":
    os.umask(0o077)
    main()
