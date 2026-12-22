"""Offline FYG8 fixture derived from wifi-load 73046c882d. No host network."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import load72

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "base_v2"))
import build_l1 as l1
from build_l0 import PRIVATE, ROOT, SRC, sk, build, require
import station_soak_vm as lab

VM = l1.RETAINED / "telemetry-vm01/vm"
DONOR = "a841d3d3767474fd262ebb4fe00f81de098a90eb83f784d7b6fa1cf789a72e0c"
LOCK = "/tmp/claude-1000/s/771088834033/scratchpad/vm2.lock"


def prepare(home):
    info = json.loads(build.checked(VM/"build-sk02.json", l1.DONORS["vm"][1]))
    for name in ("meter.c", "meter.h", "peer_constants.h"):
        (home/name).write_bytes(build.checked(VM/name, info["generated"][name]))
    ram = {n: v for n, v in sk.unpack(build.checked(VM/"init.cpio.gz", DONOR)).items()
           if n in "network network/busybox dev dev/console run proc sys".split()}
    header = (SRC/"mainline/s22plus_wdt_h0/handset/phase_peer.h").read_text()
    (home/"mac.inc").write_text(sk.part(header, "static void apt_mac(", "static int apt_call_observed"))
    pc = ipaddress.IPv4Address(re.search(r'APT_HOST_IP "([^"]+)"', (home/"peer_constants.h").read_text())[1])
    require(pc.is_private and (pc+50) in ipaddress.IPv4Network((pc, 24), strict=False), "VM pair")
    (home/"pair.h").write_text(f'#define PC "{pc}"\n#define PHONE "{pc+50}"\n')
    l1.compile_arm(home, "peer", ["-static", "-Wno-unused-function", "-I", SRC/"native-init",
                                  HERE/"peer.c", home/"meter.c"])
    for name, data, mode in (("init", (HERE/"init.sh").read_bytes(), 0o500),
                             ("peer", (home/"peer").read_bytes(), 0o500)):
        ram[name] = (data, 0o100000 | mode, 0, 0, 0)
    return ram


def command(home):
    vm = lab.sta.vm
    vm.QROOT = home/"qemu"
    shutil.copytree(PRIVATE/"tools/qemu-arm64-10.2.1/root", vm.QROOT, symlinks=True)
    vm.QEMU = vm.QROOT/"usr/bin/qemu-system-aarch64"
    kernel = home/"Image"
    kernel.write_bytes(build.checked(l1.RETAINED/"integrated-kernel/kernel/arch/arm64/boot/Image",
                                     l1.L1_IMAGE_SHA))
    cmd = vm.command(home, 2, kernel)
    del cmd[cmd.index("-drive"):cmd.index("-netdev")]
    # Only the two guest virtio NICs on one internal hub. No tap, SLIRP or port forwarding.
    nets = [i+1 for i, arg in enumerate(cmd) if arg == "-netdev"]
    require(len(nets) == 2 and "-drive" not in cmd, "unexpected VM")
    for i, name in zip(nets, ("lan", "usb")):
        require(cmd[i].startswith(f"tap,id={name},"), "unexpected NIC")
        cmd[i] = f"hubport,id={name},hubid=0"
    return cmd


def trial(home, base, cmd, mode):
    case = home/mode
    case.mkdir()
    key = os.urandom(32)
    ram = dict(base)
    ram["vm-key"] = (key, 0o100400, 0, 0, 0)
    ram["mode"] = ((mode+"\n").encode(), 0o100400, 0, 0, 0)
    initrd = case/"init.cpio.gz"
    initrd.write_bytes(sk.archive(ram))
    args = cmd + ["-device", "virtio-serial-device", "-chardev", f"file,id=ev,path={case/'raw'}",
                  "-device", "virtserialport,chardev=ev,name=evidence"]
    args[args.index("-initrd")+1] = initrd
    timeout = {"sustained": "1900", "slab": "320"}.get(mode, "100")
    with (case/"console").open("xb") as out:
        subprocess.run(["flock", "-w", "3600", LOCK, "timeout", "-k", "5", timeout,
                        *args], check=True, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                       env=dict(LD_LIBRARY_PATH=str(home/"qemu/usr/lib/x86_64-linux-gnu"), LANG="C"))
    console = (case/"console").read_bytes()
    require(b"LOAD72_DONE" in console, "guest stopped")
    boot, = re.findall(rb"LOAD72_BOOT ([a-f0-9-]{36})", console)
    with (case/"raw").open("rb") as f:
        os.fsync(f.fileno())
        raw = f.read((load72.MAX_SLAB+96)*73+1)
    if mode == "off":
        require(not raw, "unexpected default activity")
        rows = []
    elif mode == "slab":
        rows = load72.slab_series(raw, key, boot)
        require(any(name == "TCP" and kib > 0 for name, kib, _ in rows[1]["hour"]["top8"]),
                "unconnected socket control did not register")
    else:
        rows = load72.load_series(raw, key, boot, mode)
    (case/"results.json").write_text(json.dumps(rows, indent=2)+"\n")
    print(mode, len(rows), "rows", len(raw), "bytes", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slab", action="store_true", help="accelerate 73 hourly samples")
    load = parser.add_mutually_exclusive_group()
    load.add_argument("--load", action="store_true", help="six short phases and four stop boots")
    load.add_argument("--sustained", action="store_true", help="six 300 s VM phases")
    args = parser.parse_args()
    os.umask(0o077)
    out = ROOT/"workspace/private/outputs"
    out.mkdir(exist_ok=True)
    home = Path(tempfile.mkdtemp(prefix="load72-", dir=out))
    print(home, flush=True)
    base, cmd = prepare(home), command(home)
    trial(home, base, cmd, "off")
    if args.slab:
        trial(home, base, cmd, "slab")
    if args.load:
        for mode in ("load", *load72.FAULTS):
            trial(home, base, cmd, mode)
    if args.sustained:
        trial(home, base, cmd, "sustained")


if __name__ == "__main__":
    main()
