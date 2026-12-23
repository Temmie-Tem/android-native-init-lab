"""Offline y2q mux candidate. Use a fresh private copy of the pre-checkpoint G3 tree."""
import argparse
import json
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
RETURN_CONFIG = "786debf9140673a7a396b915610e1e3a2a369542f4f6b25a2892063d31c3b5ab"
BOARD = "5237751d0b422ac5ba93819aecabf106206ef36db13f08a9ca45821b30b81ced"

# --screen only. The IYC2 display driver scans out 1440x3200 with 4 bytes per
# pixel from 0x9c000000. Use rows 320..1599, a page-aligned 90x40 text area.
SCREEN_CONFIG = "a9befeb5bcce7227e71d0d655b67e7b7a953ca6b292a1df509218b7842b25532"
SCREEN_BOARD = "6c1d15d37acb73198dfdf0a3c96ce5d22ce97499fba1f1e7bb5b2f4b5df480cd"
SCREEN_NODE = "/chosen/framebuffer@9c000000"
SCREEN_ROWS = (320, 1280)
SCREEN_STRIDE = 1440 * 4
SCREEN_KCONFIG = ("-k", "-e", "VT", "-e", "VT_CONSOLE", "-d", "CONSOLE_TRANSLATIONS", "-e", "FB",
                  "-e", "FB_SIMPLE", "-d", "FB_DEVICE", "-e", "FRAMEBUFFER_CONSOLE", "-e", "FONTS",
                  "-e", "FONT_TER16x32", "-d", "FONT_8x8", "-d", "FONT_8x16", "-d", "LOGO",
                  "-d", "INPUT_KEYBOARD", "-d", "INPUT_MOUSE", "-d", "SERIO", "-d", "HID_SUPPORT",
                  "--set-val", "DUMMY_CONSOLE_COLUMNS", "90", "--set-val", "DUMMY_CONSOLE_ROWS", "40")


def recipe(exp, returns=False, screen=False):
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
        ("profile='usb-commanded-download-h0'", "profile='usb-mux-return-screen-h0'" if screen
         else "profile='usb-mux-return-h0'" if returns else "profile='usb-mux-opp-h0'"),
        ("reader_sha=sha(Path(reader.__file__))", "reader_sha=sha(route_reader)"),
    ]
    mod = local_adapter(path, pin, changes, dict(prepare_mux=lambda c: prepare_mux(c, returns, screen), mux_dir=HERE, old_init=init,
                                               route_reader=ROUTE / "reader.py"))
    mod.d, mod.c, mod.prior = exp, exp / "candidate", exp / "reference"
    return mod


def prepare_mux(c, returns=False, screen=False):
    src = c / "linux-6.18"
    (c / "ramfs").mkdir(exist_ok=True)
    shutil.copyfile(HERE.parent / "init.c", c / "init.c")
    shutil.copyfile(ROUTE / "receipt.h", src / "init/receipt.h")
    shutil.copyfile(ROUTE / "kernel.inc", src / "init/y2q-route.inc")
    # Reuse just the kernel half. No old USB Download or command listener.
    patch = (ROUTE / "instrument.patch").read_bytes()
    parts = [(HERE / "init.patch").read_bytes(), patch[patch.index(b"--- a/linux-6.18/"):]]
    if returns:
        # Last, so every existing PID 1 ending also reaches the return.
        parts.append((HERE / "return.patch").read_bytes())
        parts.append((HERE / "slot.patch").read_bytes())
    if screen:
        parts.append((HERE / "screen.patch").read_bytes())
    for data in parts:
        subprocess.run(["patch", "--batch", "--fuzz=0", "-p1"], input=data, cwd=c, check=True)
    path = src / "drivers/pmdomain/qcom/Kconfig"
    code = path.read_text()
    at = code.index("\n\thelp", code.index("config QCOM_RPMHPD\n"))
    path.write_text(code[:at] + "\n\tselect PM_OPP" + code[at:])


def screen_board(c):
    """Enable the framebuffer node with the size and stride IYC2 really uses."""
    board = c / "board.dtb"
    first, rows = SCREEN_ROWS
    for kind, key, *values in (
            ("-tx", "reg", "0", format(0x9c000000 + first * SCREEN_STRIDE, "x"),
             "0", format(rows * SCREEN_STRIDE, "x")),
            ("-ti", "width", "1440"), ("-ti", "height", str(rows)),
            ("-ti", "stride", str(SCREEN_STRIDE)), ("-ts", "status", "okay")):
        subprocess.run(["fdtput", kind, board, SCREEN_NODE, key, *values], check=True)
    loader.read_bound(board, SCREEN_BOARD)
    path = c / "kernel-inputs.json"
    meta = json.loads(path.read_bytes())
    meta["board"] = SCREEN_BOARD
    path.write_text(json.dumps(meta, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("--returns", action="store_true", help="add the timed Download request")
    parser.add_argument("--screen", action="store_true",
                        help="with --returns: show the kernel log on the firmware framebuffer")
    parser.add_argument("step", choices=("prepare", "kernel", "package"))
    args = parser.parse_args()
    exp = args.experiment.resolve(strict=True)
    if exp.parent != loader.PRIVATE / "analysis":
        parser.error("private analysis directory required")
    if args.screen and not args.returns:
        parser.error("--screen needs --returns")
    mod = recipe(exp, args.returns, args.screen)
    config = SCREEN_CONFIG if args.screen else RETURN_CONFIG if args.returns else CONFIG
    board = SCREEN_BOARD if args.screen else BOARD
    obj = mod.c / "kernel-build"
    if args.step == "prepare":
        obj.mkdir(exist_ok=True)
        if (mod.c / "build-id.h").exists():
            parser.error("use a fresh candidate")
        loader.read_bound(mod.prior / "gen_init_cpio", "45316da675e61ceda74e25b7f2f96e28e896fc6a116f61509f507b588fe133e7")
        loader.read_bound(mod.prior / "board.dtb", BOARD)
        (obj / ".config").write_bytes(loader.read_bound(mod.prior / ".config", CONFIG))
        if args.returns:
            subprocess.run([mod.c / "linux-6.18/scripts/config", "--file", obj / ".config",
                            "-e", "POWER_RESET_QCOM_PON"], check=True)
        if args.screen:
            subprocess.run([mod.c / "linux-6.18/scripts/config", "--file", obj / ".config",
                            *SCREEN_KCONFIG], check=True)
        mod.prepare()
        if args.screen:
            screen_board(mod.c)
    elif args.step == "kernel":
        env = dict(os.environ, KBUILD_BUILD_USER="lab", KBUILD_BUILD_HOST="y2q",
                   KBUILD_BUILD_VERSION="1", KBUILD_BUILD_TIMESTAMP="2026-12-23 00:00:00 UTC")
        for target in ("olddefconfig", "Image"):
            subprocess.run(["make", "-s", "-C", mod.c / "linux-6.18", f"O={obj}",
                            "ARCH=arm64", "CROSS_COMPILE=aarch64-linux-gnu-", "-j3", target],
                           env=env, check=True)
            loader.read_bound(obj / ".config", config)
    else:
        loader.read_bound(obj / ".config", config)
        loader.read_bound(mod.c / "board.dtb", board)
        loader.read_bound(mod.prior / "compose.c", "1446b9f5f640d61fbeeddfc527d47e4088256b5d9cf024a9ca76f31c0a8e0b2a")
        mod.package()


if __name__ == "__main__":
    main()
