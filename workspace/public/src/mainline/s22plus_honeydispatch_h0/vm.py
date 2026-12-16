"""Run only from the lab checkout. Control stays inside the private VM directory."""
import argparse
import hashlib
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys

LAB = Path(__file__).resolve().parents[5]
PRIVATE = LAB / "workspace/private"
TOOLS = PRIVATE / "tools"
Q = TOOLS / "qemu-arm64-10.2.1/root/usr"
IMAGE = TOOLS / "generic-arm64-guest/root/boot/vmlinuz-6.12.94+deb13-arm64"
SHA = "cbe59a02e7ea979a150661032440c94e2c4db0b735af2416e11ae5cac15a58e4"
SOURCE = PRIVATE / "outputs/s22plus-m4-sysv-qal_p234/working.ext4"


def check(w):
    disk = w / "root.ext4"
    if (w.parent != PRIVATE / "outputs" or not w.name.startswith("s22plus-honeydispatch-vm-")
            or disk.is_symlink() or not disk.is_file() or disk.samefile(SOURCE)
            or disk.stat().st_nlink != 1):
        raise ValueError("expected independent private copy")


def network(install):
    # Restricted even at baseline. No QEMU DNS, no IPv6, no host listener on LAN.
    options = "user,id=vm,restrict=on,ipv6=off"
    if install:
        return options + ",guestfwd=tcp:10.0.2.100:80-cmd:/usr/bin/env -i /usr/bin/socat STDIO TCP:127.0.0.1:18081"
    return (options + ",hostfwd=tcp:127.0.0.1:18080-10.0.2.15:80"
            + ",guestfwd=tcp:10.0.2.100:80-cmd:/usr/bin/env -i /usr/bin/socat STDIO TCP:127.0.0.1:18082")


def boot(w, stage):
    check(w)
    if hashlib.sha256(IMAGE.read_bytes()).hexdigest() != SHA:
        raise ValueError("kernel identity")
    cmd = [Q / "bin/qemu-system-aarch64", "-M", "virt", "-cpu", "max",
           "-smp", "2", "-m", "2048", "-nodefaults", "-display", "none",
           "-qmp", "unix:qmp,server=on,wait=off", "-no-reboot", "-kernel", IMAGE, "-initrd", "boot.gz",
           "-append", "console=ttyAMA0 net.ifnames=0 systemd.getty_auto=no panic=1",
           "-serial", "file:" + stage + ".boot", "-pidfile", "vm.pid",
           "-chardev", "socket,id=ctl,path=control,server=on,wait=off",
           "-device", "virtio-serial-device", "-device", "virtconsole,chardev=ctl",
           "-device", "virtio-rng-device", "-drive", "if=none,id=root,format=raw,file=root.ext4",
           "-device", "virtio-blk-device,drive=root", "-netdev", network(stage == "install"),
           "-device", "virtio-net-device,netdev=vm"]
    return subprocess.call(cmd, cwd=w, env={"LD_LIBRARY_PATH": str(Q / "lib/x86_64-linux-gnu"),
                                            "LANG": "C"})


def run(w, script):
    token = secrets.token_hex(12).encode()
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(900)
        sock.connect(str(w / "control"))
        sock.sendall(b"(\n" + script + b"\n) </dev/null\nprintf '\\n" + token + b"%s\\n' $?\n")
        with sock.makefile("rb") as stream:
            for line in stream:
                if line.startswith(token):
                    return int(line[len(token):])
                sys.stdout.buffer.write(line)
                sys.stdout.flush()
    raise RuntimeError("lost guest")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("stage", choices=["install", "test", "recovery", "confirm", "run"])
    args = parser.parse_args()
    if args.stage == "run":
        sys.exit(run(args.directory, sys.stdin.buffer.read()))
    sys.exit(boot(args.directory.resolve(), args.stage))
