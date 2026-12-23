"""Offline SM-G986N USB + SSH. Start from the untouched run-4 prepared sources."""
from pathlib import Path
import argparse
import gzip
import hashlib
import ipaddress
import json
import os
import re
import secrets
import shutil
import struct
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
Y = HERE.parent
MUX = Y / "usb-mux"
sys.path.insert(0, str(Y))
from build_consolidated import loader, local_adapter
import tlmm_live_h0 as reader

BASE = loader.PRIVATE / "analysis/s20plus-y2q-usb-mux-return4-20261223"
REF = BASE / "reference"
BOARD = "5237751d0b422ac5ba93819aecabf106206ef36db13f08a9ca45821b30b81ced"
CG = "45316da675e61ceda74e25b7f2f96e28e896fc6a116f61509f507b588fe133e7"
PINS = {
    "board": ("786debf9140673a7a396b915610e1e3a2a369542f4f6b25a2892063d31c3b5ab",
              "4daace3b5cd6864d93b9e46290bd34d5e29911664a8341df805701f1a8d80dab", 6356992),
    "model": ("1163ae05e2a58a2aac883bde893cfd7cd64887f8be7d2d07c98e359278e1ad50",
              "176e1e4e9de42f895270e5602fb3bf077f1b4ae3fcd522fc284fbb9c99ac9170", 6815744),
}
CONTROL = Y / "usb-control/build.py"
PIN = "5820dd57cae4b22eddab24e44edddef5aa90a86e958e57641ac72f84b4731a6b"
read = loader.read_bound


def run(*cmd, **kw):
    sp.run(cmd, check=True, **kw)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def paths(d, mode):
    if mode == "model":
        return d / "model-src", d / "usb-model-kernel"
    return d / "candidate/linux-6.18", d / "candidate/kernel-build"


def setup(d):
    d.mkdir(mode=0o700)
    (d / "tmp").mkdir()
    (d / "candidate/ramfs").mkdir(parents=True)
    for mode in PINS:
        src, obj = paths(d, mode)
        orig, old = paths(BASE, mode)
        shutil.copytree(orig, src, symlinks=True)
        obj.mkdir()
        config = obj / ".config"
        config.write_bytes(read(old / ".config", PINS[mode][0]))
        enable = "NET INET UNIX USB_CONFIGFS_NCM UNIX98_PTYS POSIX_TIMERS FUTEX EPOLL FILE_LOCKING BINFMT_SCRIPT PROC_SYSCTL"
        disable = "IPV6 PACKET WIRELESS WLAN NET_VENDOR_REALTEK BLOCK SCSI MMC MTD SOUND BT NETFILTER NET_SCHED NETWORK_FILESYSTEMS ETHERNET NET_CORE MDIO_DEVICE IP_PNP SYSVIPC"
        if mode == "model":
            enable += " NAMESPACES NET_NS NETDEVICES USB_NET_DRIVERS USB_USBNET USB_NET_CDC_NCM VIRTIO_MENU VIRTIO_MMIO VIRTIO_CONSOLE PRINTK_TIME"
        else:
            disable += " NETDEVICES"
        run(src / "scripts/config", "--file", config,
            *[v for flag, opts in (("-e", enable), ("-d", disable)) for sym in opts.split() for v in (flag, sym)])
    keys = d / "keys"
    keys.mkdir(mode=0o700)
    for name in ("client", "host.openssh"):
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "", "-f", keys / name)
    (keys / "known_hosts").write_text("y2q-ram " + (keys / "host.openssh.pub").read_text())
    # Per-image, fixed private /30. Keep the actual values out of the repository.
    n = ipaddress.IPv4Network((0xac100000 + secrets.randbelow(1 << 18) * 4, 30))
    def mac():
        return (b"\x02" + secrets.token_bytes(5)).hex(":")
    link = dict(DEVICE_IP=n[2], HOST_IP=n[1], DEVICE_MAC=mac(), HOST_MAC=mac())
    assert link["HOST_MAC"] != link["DEVICE_MAC"]
    (d / "link.env").write_text("".join(f"{k}={v}\n" for k, v in link.items()))
    c = d / "candidate"
    (c / "link.h").write_text("".join(f'#define {k} "{v}"\n' for k, v in link.items()))
    (c / "build-id.h").write_text('#define Y2Q_BUILD_ID "' + secrets.token_hex(16) + '"\n')


def init(d):
    c = d / "candidate"
    (c / "init.c").write_bytes(read(BASE / "candidate/init.c", "c05d98f5a09f2ba4c12506978a5c8b8c1143140364ed61e11be2e336e9155721"))
    (c / "return.h").write_bytes(read(MUX / "return.h", "417584726215100c36d3702fe1305f508fa9965cf1310af399643db699feef1d"))
    read(MUX / "mux.h", "26894c03416b7ae220493eaa1a464a1c5a8656acac652e3794fa789321683a36")
    for name in ("init", "return"):
        run("patch", "--batch", "--fuzz=0", "-p1", cwd=c, input=(HERE / (name + ".patch")).read_bytes())
    (c / "board.dtb").write_bytes(read(REF / "board.dtb", BOARD))
    nonce, = re.findall('"([a-f0-9]{32})"', (c / "build-id.h").read_text())
    # Retain the exact static /init getpid PC/LR and nonce binding.
    source = read(CONTROL, PIN).decode()
    code = source[source.index("    elf=c/'ramfs/init'"):source.index("    manifest=")]
    code += source[source.index("    meta['board']"):source.index("def package()")]
    code = code.replace("'-static',", "'-static','-ffunction-sections','-fdata-sections','-Wl,--gc-sections','-I',c,'-I',mux,'-I',here,")
    mod = local_adapter(CONTROL, PIN, [(source[source.index("def prepare()"):source.index("def package()")],
                                       "def prepare(c,nonce,board,mux,here):\n" + code)], {})
    mod.prepare(c, nonce, c / "board.dtb", MUX, HERE)
    run("aarch64-linux-gnu-gcc", "-Os", "-static", "-s", "-Wall", "-Wextra", "-Werror",
        "-I", c, HERE / "peer.c", "-o", d / "peer")
    run("file", c / "ramfs/init", d / "peer")
    shutil.copyfile(c / "linux-6.18/init/y2q-trial-data.h", d / "model-src/init/y2q-trial-data.h")


def kernel(d):
    env = dict(os.environ, KBUILD_BUILD_USER="lab", KBUILD_BUILD_HOST="y2q",
               KBUILD_BUILD_VERSION="1", KBUILD_BUILD_TIMESTAMP="2026-12-23 00:00:00 UTC")
    for mode in PINS:
        src, obj = paths(d, mode)
        for target in ("olddefconfig", "Image"):
            run("make", "-s", "-C", src, f"O={obj}", "ARCH=arm64", "CROSS_COMPILE=aarch64-linux-gnu-",
                "-j6", target, env=env)
            read(obj / ".config", PINS[mode][1])
        image = obj / "arch/arm64/boot/Image"
        assert struct.unpack_from("<3Q", image.read_bytes(), 8) == (0, PINS[mode][2], 10)
        assert image.stat().st_size <= PINS[mode][2]
        run("file", image)


def archive(manifest):
    read(REF / "gen_init_cpio", CG)
    return gzip.compress(sp.check_output([REF / "gen_init_cpio", "-t", "0", manifest]), mtime=0)


def package(d):
    c = d / "candidate"
    read(c / "board.dtb", BOARD)
    read(REF / "compose.c", "1446b9f5f640d61fbeeddfc527d47e4088256b5d9cf024a9ca76f31c0a8e0b2a")
    read(c / "kernel-build/.config", PINS["board"][1])
    image = (c / "kernel-build/arch/arm64/boot/Image").read_bytes()
    assert struct.unpack_from("<3Q", image, 8) == (0, PINS["board"][2], 10)
    meta = json.loads((c / "kernel-inputs.json").read_bytes())
    assert sha(c / "ramfs/init") == meta["init_elf"] and sha(c / "initrd.gz") == meta["initrd"]
    # The existing loader verifies exact placement. Recompute its two size-dependent
    # inputs from the pinned envelope, without changing the region or exclusions.
    adjust = """    model["ramdisk"] = model["region"] + model["span"] - aligned(len(initrd), 4096) - 4096
    model["fdt"] = model["ramdisk"] - ALIGN - 4096
"""
    old = "    begin='    cfg = layout(model, image, board, initrd)'"
    mod = local_adapter(CONTROL, PIN, [
        (old, old + "\n    reposition=" + repr(adjust)),
        ("trial_ramdisk\\n'+begin", "trial_ramdisk\\n'+reposition+begin"),
        ("profile='usb-commanded-download-h0'", "profile='usb-ssh-return-h0'"),
        ("reader_sha=sha(Path(reader.__file__))", "reader_sha=sha(route_reader)"),
    ], dict(route_reader=Y / "usb-route-receipt/reader.py"))
    mod.c, mod.d, mod.prior = c, d, REF
    mod.package()
    from build_uniloader_android import split_boot
    packed = d / "packaged"
    data = (packed / "boot.img").read_bytes()
    head, handoff, rd, dt = split_boot(data)
    end = 4096 + sum(loader.aligned(len(x), 4096) for x in (handoff, rd, dt))
    size, offset, length = struct.unpack_from(">3Q", data, len(data) - 52)
    assert len(data) == 64 << 20 and end <= size <= offset and offset+length <= len(data)-64
    assert rd == (c / "initrd.gz").read_bytes() == (c / "handoff/bound-initrd.gz").read_bytes()
    assert sha(c / "handoff/bound-Image") == sha(c / "kernel-build/arch/arm64/boot/Image")
    print("BOOT SHA-256", sha(packed / "boot.img"), "pre-AVB", end, "AVB offset", offset)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dir", type=Path)
    parser.add_argument("step", choices=("setup", "init", "kernel", "ramdisk", "package"))
    args = parser.parse_args()
    output = args.dir.resolve()
    if output.parent != BASE.parent or not output.name.startswith("s20plus-y2q-usb-ssh-") or not __debug__:
        parser.error("fresh private analysis directory and enabled assertions required")
    os.environ["TMPDIR"] = str(output / "tmp")
    if args.step == "ramdisk":
        from payload import ramdisk
        ramdisk(output, archive)
    else:
        globals()[args.step](output)
