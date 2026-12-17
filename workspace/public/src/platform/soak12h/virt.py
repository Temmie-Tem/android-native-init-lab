"""FYG8 H0 only. V2 kernel, diskless virt, restricted loopback forwarding."""
import argparse
import contextlib
import ipaddress
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v2"))
sys.path.insert(0, str(HERE))
from lab import machine
from lab.files import SCOPE, put, publish, require, sha
from probe import Invalid, Probe

OUT = HERE.parents[3] / "private/outputs"
HOME = OUT / "s22plus-platform-v2"
ROOT = OUT / "s22plus-v2-soak12h-h0-20261217"
DONOR = OUT / "s22plus-v2-listener-qualification-20261216/01/build"
TREE = OUT / "s22plus-mainline-ml028-rc-ssh-cycle-h0-20261105-1/init-vm-1/tree/usr"
LIB = TREE / "lib/aarch64-linux-gnu"
CASES = {
    "smoke": (60, 300), "realtime": (1, 1800), "model": (60, 43200),
    # Socket timeouts are real seconds. Four timed-out WLAN attempts
    # must not age the last 30 s sample by 40 synthetic seconds.
    **{name: (1, 600) for name in ("wifi", "both", "dhcp", "firmware", "rekey", "usb")},
    **{name: (5, 600) for name in ("thermal", "reset", "stale")},
}


def build(folder):
    # Take just the private mount and passive listener from the two verified
    # donors. No board payloads, network configuration or secrets are copied.
    snippets = []
    for variant, pin in [
        ("vm", "eb8f1013ce1a68f8fb5b8f9355e6980d93db4744a5f2e4947717251dddff79e0"),
        ("board", "eb0d49ca92e54b9eb2d7556c5259ee863189cdb6b996829ff978bd36fdd87c1d"),
    ]:
        src = (DONOR / variant / "init.c").read_bytes()
        require(sha(src) == pin, "listener source")
        first = src.index(b"    if(unshare(CLONE_NEWNS)")
        last = src.index(b"return 21;", first) + len(b"return 21;")
        require(last < src.index(b'accept_peer("usb0")') < src.index(b"nextbyte(pair[0],'A')")
                < src.index(b"        station();"), "station order")
        if variant == "board":
            require(b'parameters/path","/network/fw"' in src and
                    b'parameters/path","/run/net/fw"' not in src, "firmware visibility")
        snippets.append(src[first:last])
    require(snippets[0] == snippets[1], "listener fixture drift")
    put(folder / "listener.inc", snippets[0])
    sources = ("meter.c", "meter.h", "guest.c", "virt.py", "probe.py")
    for name in sources:
        put(folder / name, (HERE / name).read_bytes())
    binary = folder / "guest"
    subprocess.run(["/usr/bin/aarch64-linux-gnu-gcc", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                    "-O2", f"-Wl,-rpath-link,{LIB}", "-pthread", "guest.c", "meter.c", LIB / "libcrypto.so.3",
                    "-o", binary], cwd=folder, check=True, timeout=45)
    desc = subprocess.check_output(["file", "-b", binary], text=True).strip()
    require("ARM aarch64" in desc and "ELF 64-bit LSB" in desc, "ABI")
    return dict(abi=desc, sources={name: sha((folder/name).read_bytes()) for name in sources},
                guest=sha(binary.read_bytes()), assets=machine.assets(HOME))


def filesystem(address, hostkey):
    data = bytearray()
    ino = 100

    def entry(name, mode, value=b""):
        nonlocal ino
        ino += 1
        label = name.encode() + b"\0"
        fields = (ino, mode, 0, 0, 1, 0, len(value), 0, 0, 0, 0, len(label), 0)
        data.extend(b"070701" + b"".join(b"%08x" % n for n in fields) + label)
        data.extend(bytes(-len(data) % 4) + value)
        data.extend(bytes(-len(data) % 4))

    for name in ("proc sys dev run run/sshd control network network/fw etc usr usr/sbin usr/lib "
                 "usr/lib/openssh lib lib/aarch64-linux-gnu").split():
        entry(name, 0o40755)
    entry("network/fw/soak.fixture", 0o100400, b"VM")
    entry("soak-virt", 0o100400)
    entry("etc/passwd", 0o100444, b"root:x:0:0::/:/bin/false\nsshd:x:100:100::/run/sshd:/bin/false\n")
    entry("etc/group", 0o100444, b"root:x:0:\nsshd:x:100:\n")
    entry("hostkey", 0o100400, hostkey)
    config = (f"ListenAddress {address}\nPort 2222\nHostKey /hostkey\nPidFile /run/sshd.pid\n"
              "PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n"
              "AllowUsers nobody\nUsePAM no\nLogLevel ERROR\n")
    entry("config", 0o100400, config.encode())
    for name in ("sbin/sshd", "lib/openssh/sshd-session", "lib/openssh/sshd-auth"):
        entry("usr/" + name, 0o100555, (TREE / name).read_bytes())
    entry("lib/ld-linux-aarch64.so.1", 0o100555, (LIB / "ld-linux-aarch64.so.1").read_bytes())
    # Only library sonames, never the donor's config, keys or user data.
    for name in ("libselinux.so.1 libcrypto.so.3 libc.so.6 libpcre2-8.so.0 libz.so.1 "
                 "libzstd.so.1 libpam.so.0 libaudit.so.1 libcap-ng.so.0 libcrypt.so.1 "
                 "libgssapi_krb5.so.2 libkrb5.so.3 libk5crypto.so.3 libcom_err.so.2 "
                 "libkrb5support.so.0 libkeyutils.so.1 libresolv.so.2 libwrap.so.0 "
                 "libwtmpdb.so.0 libsqlite3.so.0 libm.so.6").split():
        entry("lib/aarch64-linux-gnu/" + name, 0o100555, (LIB / name).read_bytes())
    return bytes(data)


def network():
    with contextlib.ExitStack() as stack:
        sockets = [stack.enter_context(socket.socket()) for _ in range(3)]
        for s in sockets:
            s.bind(("localhost", 0))
        ports = [s.getsockname()[1] for s in sockets]
    nets = list(ipaddress.ip_network((10 << 24, 16)).subnets(new_prefix=24))[2:4]
    return ports, nets


def command(ram, nets, ports, reset):
    cmd = machine.command(HOME, ram)
    if reset:
        cmd.remove("-no-reboot")
    i = cmd.index("-nic")
    cmd[i:i+2] = ["-device", "virtio-rng-device"]
    for n, net in enumerate(nets):
        nic = f"v{n}"
        rule = f"user,id={nic},restrict=on,net={net},ipv6=off"
        for port, target in [(ports[n], 8080)] + ([(ports[2], 2222)] if n else []):
            rule += f",hostfwd=tcp:{ipaddress.IPv4Address(0x7f000001)}:{port}-{net[15]}:{target}"
        mac = bytes([2, *secrets.token_bytes(4), n+1]).hex(":")
        cmd += ["-netdev", rule, "-device", f"virtio-net-device,netdev={nic},mac={mac}"]
    return [sys.executable, "-I", "-S", "-c", machine.BIND, str(os.getpid()),
            str(HOME / "assets/lib"), *cmd]


def run(case, folder):
    scale, duration = CASES[case]
    ident = build(folder)
    ports, nets = network()
    key = secrets.token_bytes(32)
    profile = key + f"{case} {scale} {duration} {nets[0][15]} {nets[1][15]}".encode()
    with tempfile.TemporaryDirectory(dir="/dev/shm") as tmp:
        hostkey = Path(tmp) / "host"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", hostkey],
                       check=True, timeout=15)
        ram = Path(tmp) / "ram.cpio"
        base = filesystem(nets[1][15], b"")
        put(ram, filesystem(nets[1][15], hostkey.read_bytes()) +
            machine.initramfs((folder/"guest").read_bytes(), profile))
        opened = machine.clock()
        publish(folder/"launch.json", dict(SCOPE, **ident, case=case, scale=scale, duration=duration,
                opened=opened, filesystem=sha(base), ram=sha(ram.read_bytes())))
        log = folder / "console.log"
        with log.open("xb", buffering=0) as stream:
            p = subprocess.Popen(command(ram, nets, ports, case == "reset"), env={"LANG": "C"},
                                 stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)
            try:
                def watch():
                    require(p.poll() is None and log.stat().st_size <= 65536 and
                            (machine.clock()-opened)/1e9 < 60+duration/scale, "VM exited or budget")
                    data = log.read_bytes()
                    require(b"FAIL " not in data, "guest failed")
                    return data
                try:
                    result = Probe(folder, key, ports, watch, duration, scale).observe()
                except Invalid as error:
                    rejection = dict(rejected=str(error), trace_sha256=sha((folder/"trace.jsonl").read_bytes()))
                    publish(folder/"rejection.json", rejection)
                    if case == "stale" and str(error) == "time or sequence reversal":
                        print(rejection, flush=True)
                        return
                    raise
                require(case != "stale", "accepted stale reply")
                result["runtime_s"] = (machine.clock()-opened)/1e9
                result["trace_sha256"] = sha((folder/"trace.jsonl").read_bytes())
                publish(folder/"result.json", result)
                print(result, flush=True)
            finally:
                p.kill()
                p.wait(timeout=10)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case", choices=CASES)
    args = ap.parse_args()
    os.umask(0o077)
    ROOT.mkdir(mode=0o700, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=ROOT, prefix=args.case+"-"))
    print(folder.name, flush=True)
    run(args.case, folder)
