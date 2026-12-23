"""Offline ARM64 guest adapted from s22plus_honeydispatch_h0/{prepare.sh,vm.py}."""
import hashlib
from ipaddress import IPv4Address
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[5]
PRIVATE = LAB / "workspace/private/scratch"
INPUT = LAB.parent / "android-native-init-lab/workspace/private"
MODEL = INPUT / "outputs/s22plus-honeydispatch-vm-20261216T183320Z-4dcs"
LOCK = "/tmp/claude-1000/s/771088834033/scratchpad/vm3.lock"
KERNEL = "vmlinuz-6.12.94+deb13-arm64"
SHA = "cbe59a02e7ea979a150661032440c94e2c4db0b735af2416e11ae5cac15a58e4"


def copy(src, dst):
    if dst.exists() or dst.is_symlink():
        raise ValueError(dst)
    sp.run(["cp", "--reflink=auto", "--sparse=always", src, dst], check=True)


def inputs(w):
    tools = INPUT / "tools"
    shutil.copytree(tools / "qemu-arm64-10.2.1/root/usr", w / "qemu", symlinks=True)
    copy(tools / "generic-arm64-guest/root/boot" / KERNEL, w / "Image")
    shutil.copytree(MODEL / "initrd", w / "initrd")
    copy(MODEL / "root.ext4", w / "base.ext4")


def compile_vm(w):
    if hashlib.sha256((w / "Image").read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong kernel")
    # Documentation-only test network. No gateway, TAP, user net or host socket.
    peer, server = (str(IPv4Address(0xc0000200 + i)) for i in (1, 2))
    (w / "addresses").write_text(f"peer={peer}\nserver={server}\n")
    (w / "peer_constants.h").write_text(f'#define APT_HOST_IP "{peer}"\n')
    sys.path.insert(0, str(HERE.parent))
    from build_l1 import rules
    sys.path.remove(str(HERE.parent))
    usb = str(IPv4Address(0xc6336401))  # unused, outside the test LAN
    (w / "l1.nft").write_bytes(rules(peer, usb, peer, 48479))
    for source, dest in [(HERE / "init.c", "initrd/init"), (HERE.parent / "l1_time.c", "clock")]:
        sp.run(["aarch64-linux-gnu-gcc", "-static", "-Wall", "-Wextra", "-Werror", "-Os",
                "-s", "-I", w, source, "-o", w / dest], check=True)
        sp.run(["file", w / dest], check=True)
    sp.run(["bash", "-eo", "pipefail", "-c",
            "find . -print0 | cpio --null -o -H newc --owner 0:0 | gzip -1 > ../boot.gz"],
           cwd=w / "initrd", check=True)


def service(after, command, options=""):
    return (f"[Unit]\nDefaultDependencies=no\nRequires={after}\nAfter={after}\n"
            f"[Service]\nStandardOutput=tty\nStandardError=tty\n{options}ExecStart={command}\n")


def initial_counter():
    return b"".join(struct.pack("<4I", 0x564d3031, i, 0, 0xffffffff ^ i) * 256 for i in (0, 1))


def decorate(w, disk):
    # All debugfs writes are to a newly copied disposable model.
    copy(w / "base.ext4", disk)
    cmds = ["mkdir /resident", "rm /etc/hostname"]
    for alg in ("ed25519", "rsa", "ecdsa"):
        for suffix in ("", ".pub"):
            cmds.append("rm /etc/ssh/ssh_host_" + alg + "_key" + suffix)
    for name in ("check.sh", "start.sh", "peer.py", "sshd_config", "nginx.conf"):
        shutil.copyfile(HERE / name, w / name)
    for name in ("check.sh", "start.sh", "peer.py", "sshd_config", "nginx.conf",
                 "addresses", "clock", "l1.nft"):
        cmds.append(f"write {name} /resident/{name}")
    cmds.append("set_inode_field /resident/clock mode 0100755")
    (w / "pages").write_bytes(initial_counter())
    cmds.append("write pages /attempts")
    configs = {
        "/etc/hostname": "s22-resident\n",
        "/etc/systemd/journald.conf.d/resident.conf":
            "[Journal]\nStorage=volatile\nRuntimeMaxUse=16M\nRuntimeMaxFileSize=2M\n"
            "RateLimitIntervalSec=30s\nRateLimitBurst=200\n",
        "/etc/apt/apt.conf.d/99resident":
            'APT::Periodic::Enable "0";\nUnattended-Upgrade::Automatic-Reboot "false";\n',
        "resident.target": "[Unit]\nDefaultDependencies=no\n"
            "Requires=resident-ssh.service resident-http.service resident-time.service\n"
            "After=resident-ssh.service resident-http.service resident-time.service\n",
        "resident-link.service": service("systemd-journald.service", "/bin/sh /resident/start.sh",
                                         "Type=oneshot\nRemainAfterExit=yes\n"),
        "resident-ssh.service": service("resident-link.service",
                                        "/usr/sbin/sshd -D -e -f /resident/sshd_config"),
        "resident-http.service": service("resident-link.service", "/usr/sbin/nginx -c /resident/nginx.conf",
            "ExecStartPre=/bin/sh -c '! grep -qw fault=broken /proc/cmdline'\n"),
        "resident-time.service": service("resident-link.service",
            "/bin/sh -ec 'ip netns exec peer python3 -B /resident/peer.py & "
            "while [ ! -e /run/peer-ready ]; do sleep .1; done; "
            "exec /resident/clock 2>/run/time.log'", "RemainAfterExit=yes\n"),
    }
    for name, data in configs.items():
        dest = name if name.startswith("/") else "/etc/systemd/system/" + name
        local = Path(name).name
        (w / local).write_text(data)
        cmds.append(f"write {local} {dest}")
    proc = sp.run(["debugfs", "-w", "-f", "-", disk], cwd=w, text=True, input="\n".join(cmds)+"\n",
                  capture_output=True, check=True)
    if len(proc.stderr.splitlines()) > 1:
        raise ValueError(proc.stderr)


def boot(w, disk, fault, label):
    cmd = ["flock", LOCK, "timeout", "-k", "5", "420", "./qemu/bin/qemu-system-aarch64",
           "-M", "virt", "-cpu", "max", "-smp", "2", "-m", "768", "-nodefaults",
           "-display", "none", "-no-reboot", "-kernel", "Image", "-initrd", "boot.gz",
           "-append", "console=ttyAMA0 net.ifnames=0 systemd.getty_auto=no panic=1 fault="+fault,
           "-serial", "stdio", "-device", "virtio-rng-device"]
    if disk:
        if disk.parent != w or disk.is_symlink() or not disk.is_file() or disk.stat().st_nlink != 1:
            raise ValueError("not a private disk")
        cmd += ["-drive", "if=none,id=root,format=raw,file="+disk.name,
                "-device", "virtio-blk-device,drive=root"]
    for i in range(2):
        cmd += ["-netdev", f"hubport,id=n{i},hubid=0", "-device", f"virtio-net-device,netdev=n{i}"]
    if fault in ("hung", "network", "readonly"):
        cmd += ["-snapshot"]  # throw away each independent fault's guest writes
    log = w / (label+".log")
    print("boot", label, flush=True)
    with log.open("xb") as out:
        sp.run(cmd, cwd=w, stdin=sp.DEVNULL, stdout=out, stderr=sp.STDOUT, check=True,
               env=dict(LANG="C", TMPDIR=str(w), LD_LIBRARY_PATH=str(w / "qemu/lib/x86_64-linux-gnu")))
    return log.read_text(errors="replace")


def tiny_disk(w, case):
    disk = w / (case+".ext4")
    with disk.open("xb") as f:
        f.truncate(32 << 20)
    sp.run(["mkfs.ext4", "-q", "-m", "0", "-b", "4096", disk], check=True)

    def free():
        header = sp.check_output(["dumpe2fs", "-h", disk], text=True, stderr=sp.DEVNULL)
        return int(re.search(r"Free blocks:\s+(\d+)", header)[1])

    if case == "full":
        commands = f"write /dev/null /fill\nfallocate /fill 0 {free()-1}\n"
    else:
        raw = bytearray(initial_counter())
        raw[-1] ^= 1
        (w / "torn").write_bytes(raw)
        commands = "write torn /attempts\n"
    sp.run(["debugfs", "-w", "-f", "-", disk], cwd=w, input=commands, text=True,
           check=True, stdout=sp.DEVNULL)
    if case == "full" and free():
        raise ValueError("fixture still has free blocks")
    return disk


def check(case, log):
    """Check guest decisions against the boot sequence, not the QEMU exit status."""
    def require(ok):
        if not ok:
            raise ValueError(f"{case}: unexpected guest result, inspect the private log")

    feeds = [(int(t), int(age)) for t, age in re.findall(r"^VM FEED ms=(\d+) age=(\d+)$", log, re.M)]
    ends = re.findall(r"^VM DOWNLOAD (\S+) ms=(\d+)$", log, re.M)
    require(len(ends) == 1 and log.count("VM DOWNLOAD") == 1
            and "reboot: Power down" in log.split("VM DOWNLOAD")[1]
            and log.rfind("VM FEED") < log.index("VM DOWNLOAD"))
    reason, end = ends[0]
    counts = re.findall(r"^VM COUNT (\d) seq=(\d+) ms=", log, re.M)
    early = dict(missing="mount", full="space", exhausted="exhausted", torn="counter-invalid")
    if case in early:
        require(not counts and not feeds and "VM HANDOFF" not in log and
                "VM FAIL "+early[case]+" ms=" in log and reason == "failure")
        return
    require(log.count("VM HANDOFF") == 1 and "systemd[1]: systemd 257." in log)
    require(log.index("VM COUNT") < log.index("VM HANDOFF") < log.index("systemd[1]"))
    expected = {"restart": [("1", "4")], "broken2": [("2", "3")],
                "normal": [("1", "2"), ("0", "3")]}
    require(counts == expected.get(case, [("1", "2")]))
    if case.startswith("broken"):
        require(not feeds and "VM UNIT failed" in log and "VM FAIL health" in log
                and reason == "failure" and re.search(r"Failed to start [^\n]*resident-http\.service", log))
        return
    require("VM HEALTH systemd 257" in log and "ssh=1000 http=exact" in log
            and "VM CLOCK step journal=tmpfs apt=off" in log and feeds)
    require(log.index("VM HEALTH") < log.index("VM FEED") < log.index("VM DOWNLOAD"))
    require(feeds[0][0] < 45000 and all(age < 10000 for _, age in feeds))
    require(all(0 < b-a < 15000 for (a, _), (b, _) in zip(feeds, feeds[1:])))
    if case == "normal":
        clear = int(re.search(r"VM COUNT 0 seq=3 ms=(\d+)", log)[1])
        require(reason == "test-end" and "VM FAIL" not in log and "VM CLOCK slew" in log)
        require("VM KEY generated" in log and feeds[0][0]+300000 <= clear < feeds[-1][0])
    else:
        require(len(feeds) == 1)
        marker, stop = {"restart": ("VM STOP after reboot check", "test-end"),
                        "hung": ("VM FROZEN pid=1", "deadline"),
                        "network": ("VM PEER down", "failure"),
                        "readonly": ("VM ROOT readonly", "failure")}[case]
        require(reason == stop and log.index("VM FEED") < log.index(marker) < log.index("VM DOWNLOAD"))
        require(0 <= int(end) - feeds[0][0] <= 15000)
        if case == "hung":
            require(int(end) >= feeds[0][0] - feeds[0][1] + 14999)
        if case == "restart":
            require("VM KEY generated" not in log and "VM FAIL" not in log)
        if case == "network":
            require("VM FAIL health" in log)
        if case == "readonly":
            require("VM FAIL root" in log)
    return re.search(r"^VM HOST (\S+)$", log, re.M)[1]


def suite(w):
    def run(case, disk, fault=None):
        result = check(case, boot(w, disk, fault or case, case))
        print("PASS", case, flush=True)
        return result

    run("missing", None)
    for case in ("full", "torn"):
        run(case, tiny_disk(w, case))
    repeat = w / "repeat.ext4"
    decorate(w, repeat)
    for case in ("hung", "network", "readonly"):
        run(case, repeat)
    run("broken1", repeat, "broken")
    run("broken2", repeat, "broken")
    run("exhausted", repeat)
    normal = w / "normal.ext4"
    decorate(w, normal)
    identity = run("normal", normal)
    if run("restart", normal) != identity:
        raise ValueError("host identity changed across boots")


if __name__ == "__main__":
    os.umask(0o077)
    w = Path(tempfile.mkdtemp(prefix="resident-", dir=PRIVATE))
    print(w, flush=True)
    os.environ["TMPDIR"] = str(w)
    inputs(w)
    compile_vm(w)
    suite(w)
