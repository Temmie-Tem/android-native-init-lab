"""Diskless ACM trials. PL011 drives the virtual PC, virtio carries only tty reads."""
import os
from pathlib import Path
import re
import selectors
import shutil
import subprocess
import sys
import time
import uuid

from board import (BOARD, HERE, IMAGE, KERNEL, OUT, compile_arm, donor, gadget,
                   pin, publish, read, require, sha, sk, DONOR, kernel)
from collect import capture, record
import l1_vm
from build_l1 import PRIVATE

QROOT = PRIVATE/"tools/qemu-arm64-10.2.1/root"
QEMU = QROOT/"usr/bin/qemu-system-aarch64"
LIMIT = 262144


def fixture(folder):
    # Exercise the actual board configfs producer up to and including UDC bind.
    donor()
    kernel()
    require(sha(BOARD/"boot.inc") == sha(HERE/"boot.inc") and
            sha(BOARD/"init.cpio.gz") == read(BOARD/"result.json")["archive"], "board drift")
    code = gadget((DONOR/"board.inc").read_text())
    require(code == (BOARD/"board.inc").read_text(), "different board gadget")
    code = code[:code.index("static int download_ready(")]
    code = re.sub(r'static const char canary_udc\[\]="[^"]+";',
                  'static const char canary_udc[]="dummy_udc.0";', code)
    headers = (BOARD/"init.c").read_text().split('#include "board.inc"')[0]
    src = folder/"bind.c"
    src.write_text(headers + code + """
int main(void) {
    deadline=now_ms()+2000;
    int rc=usb();
    if(rc)fprintf(stderr,"bind: %s\\n",strerror(rc));
    return rc;
}
""")
    compile_arm(folder, "bind", ["-static", "-I", HERE, "-Wno-unused-function", src])
    compile_arm(folder, "proof", ["-static", HERE/"proof.c"])
    shutil.copyfile(HERE.parent/"l1_vm_fault.c", folder/"fault.c")
    (folder/"Makefile").write_text("obj-m := fault.o\n")
    subprocess.run(["make", "-s", "-j2", "-C", KERNEL, f"M={folder}", "ARCH=arm64",
                    "CROSS_COMPILE=aarch64-linux-gnu-", "modules"], check=True)
    modules = [KERNEL/"drivers/usb/gadget/udc/dummy_hcd.ko",
               KERNEL/"drivers/usb/class/cdc-acm.ko", folder/"fault.ko"]
    subprocess.run(["file", *modules, folder/"bind", folder/"proof"], check=True)
    ram = sk.unpack((BOARD/"init.cpio.gz").read_bytes())
    ram = {k: ram[k] for k in ("dev", "dev/console", "proc", "sys", "config", "network", "network/busybox")}
    for path in [*modules, folder/"bind", folder/"proof", HERE/"guest.sh"]:
        ram["init" if path.name == "guest.sh" else path.name] = (path.read_bytes(), 0o100500, 0, 0, 0)
    (folder/"init.cpio.gz").write_bytes(sk.archive(ram))


def check_acm(mode, data, lines, times):
    boot = re.search(r"^L1 boot (\S+)$", lines, re.M)[1]
    ready = b"ACM ready " + boot.encode()
    panic = b"Kernel panic - not syncing: " + l1_vm.REASONS[mode].encode() + b"\n"
    require(data.count(ready) == 1 and data.count(panic) == 1 and
            data.index(ready) < data.index(panic), "missing or duplicate ACM panic")
    if mode == "soft":
        require(b"soft lockup" in data[data.index(ready):data.index(panic)], "ACM soft lockup")
    require(times["induce"] <= times["acm"] < times["reset"], "late ACM")
    require(all("USB "+row+"\n" in lines for row in ("0 02 0d", "1 0a 00", "2 02 02", "3 0a 00")),
            "NCM/ACM interfaces")
    require(re.search(r"^ttyGS0\s+.*\(E[^C)]*\)", lines, re.M) and
            re.search(r"^tty0\s+.*\(EC", lines, re.M), "console routing")


NORMAL = ("stream", "absent", "unread")
LOSS = re.compile(rb"\[missed ([1-9][0-9]*) bytes\]")
OFF = re.compile(r"arm_psci_call PSCI Call x0=0x0*84000008 ")


def check_lifecycle(mode, data, lines, times):
    boots = re.findall(r"^L1 boot (\S+)$", lines, re.M)
    require(mode in NORMAL and len(boots) == 1 and str(uuid.UUID(boots[0])) == boots[0],
            "one guest boot")
    boot = boots[0]
    require(not l1_vm.RESET.search(lines) and len(OFF.findall(lines)) == 1 and
            not any(s in lines for s in ("L1 panic ", "ACM failure", "L1 induce ")) and
            b"Kernel panic" not in data, "unexpected exit")
    require(re.search(r"^ttyGS0\s+.*\(E[^C)]*\)", lines, re.M) and
            re.search(r"^tty0\s+.*\(EC", lines, re.M) and
            "console=ttyGS0,115200 console=tty0 panic=5" in lines, "console routing")
    usb = re.findall(r"^USB (.+)$", lines, re.M)
    require(usb == ([] if mode == "absent" else ["0 02 0d", "1 0a 00", "2 02 02", "3 0a 00"]),
            "NCM/ACM interfaces")
    events = ["ACM begin " + mode, "ACM progress 36864", f"ACM complete {mode} {boot}"]
    if mode == "stream":
        events[1:1] = ["ACM open", "ACM closed 1"]
        events[-1:-1] = ["ACM open", "ACM closed 2"]
        required = [b"Booting Linux on physical CPU", b"Linux version 7.2.11-g0q-ram-h0",
                    b"BV2 pid=1 service=1\n", f"BV2 pid=1 {boot}=1\n".encode(),
                    b"BV2 pressure ", b"BV2 pid=1 service=2\n", f"BV2 pid=1 {boot}=2\n".encode()]
        require(all(data.count(tag) == 1 for tag in required if tag != b"BV2 pressure ") and
                b"BV2 pressure " in data, "kernel or PID1 bytes")
        indexes = [data.index(tag) for tag in required]
        require(indexes == sorted(indexes) and LOSS.search(data, indexes[1], indexes[2]) and
                LOSS.search(data, indexes[4], indexes[5]), "replay or gap order")
        require(times["send1"] < times["close1"] <= times["progress"] < times["send2"] <
                times["close2"] <= times["complete"], "external reader sequence")
    else:
        require(not data, "unexpected reader")
        if mode == "absent":
            events.insert(0, "ACM offline")
    require(re.findall(r"^ACM .+$", lines, re.M) == events and
            lines.index(events[-1]) < OFF.search(lines).start(), "lifecycle order")
    require(0 < times["boot1"] <= times["progress"] < times["complete"] < 45 and
            times["complete"] - times["progress"] >= 5.5, "progress deadline")
    return dict(lost=[int(n) for n in LOSS.findall(data)], received=len(data), resets=0)


def run(folder, mode):
    require(sha(QEMU) == read(HERE.parents[1]/"v2/targets/arm64-virt.json")["emulator"], "QEMU")
    for name in ("in", "out"):
        os.mkfifo(folder/("acm."+name))
    cmd = [QEMU, "-machine", "virt,gic-version=3,virtualization=on", "-cpu", "cortex-a76",
           "-smp", "2", "-m", "768", "-nodefaults", "-display", "none", "-monitor", "none",
           "-serial", "stdio", "-kernel", IMAGE, "-initrd", folder/"init.cpio.gz",
           "-device", "virtio-rng-device", "-nic", "none", "-trace", "enable=arm_psci_call",
           "-device", "virtio-serial-device", "-chardev", f"pipe,id=usb,path={folder}/acm",
           "-device", "virtserialport,chardev=usb,name=printk"]
    env = dict(LD_LIBRARY_PATH=str(QROOT/"usr/lib/x86_64-linux-gnu"), LANG="C")
    times = {}
    raw = data = b""
    start = time.monotonic()
    with (folder/"acm.out").open("r+b", buffering=0) as pipe, capture(folder) as log, \
            (folder/"pl011.log").open("xb") as serial, selectors.DefaultSelector() as sel:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, env=env)
        try:
            sel.register(p.stdout, selectors.EVENT_READ)
            sel.register(pipe, selectors.EVENT_READ)
            def send(name, token):
                if name not in times:
                    times[name] = time.monotonic()-start
                    p.stdin.write(token.encode()+b"\n")
                    p.stdin.flush()

            done = False
            while time.monotonic()-start < 48 and not done:
                for key, _ in sel.select(1):
                    chunk = os.read(key.fd, 16384)
                    if not chunk:
                        done = True
                        break
                    if key.fileobj is pipe:
                        record(log, chunk)
                        data += chunk
                    else:
                        record(serial, chunk)
                        raw += chunk
                    require(len(raw)+len(data) <= LIMIT, "VM byte limit")
                    lines = raw.decode(errors="replace").replace("\r", "")
                    boots = re.findall(r"^L1 boot (\S+)\n", lines, re.M)
                    if not boots:
                        continue
                    send("boot1", mode)
                    now = time.monotonic()-start
                    if l1_vm.RESET.search(lines):
                        times.setdefault("reset", now)
                    if len(boots) > 1:
                        times["boot2"] = now
                        done = True
                        break
                    if mode in NORMAL:
                        if "ACM progress 36864\n" in lines:
                            times.setdefault("progress", now)
                        if f"ACM complete {mode} {boots[0]}\n" in lines:
                            times.setdefault("complete", now)
                        if mode == "stream":
                            if "ACM begin stream\n" in lines:
                                send("open1", "open")
                            if "progress" in times:
                                send("open2", "open")
                            for i in (1, 2):
                                if lines.count("ACM open\n") >= i and len(LOSS.findall(data)) >= i:
                                    send(f"send{i}", "send")
                                if f"BV2 pid=1 {boots[0]}={i}\n".encode() in data:
                                    send(f"close{i}", "close")
                    else:
                        if f"ACM ready {boots[0]}\n".encode() in data:
                            send("ready", "go")
                        for name in ("induce", "panic"):
                            if "L1 "+name+" " in lines:
                                times.setdefault(name, now)
                        if b"Kernel panic - not syncing: " + l1_vm.REASONS[mode].encode()+b"\n" in data:
                            times.setdefault("acm", now)
            if mode in NORMAL and done:
                require(p.wait(timeout=3) == 0, "poweroff")
        finally:
            p.kill()
            p.wait(timeout=5)
    lines = Path(serial.name).read_text(errors="replace")
    actual = Path(log.name)
    acm = pin(actual) if data else dict(path=str(actual), size=0, sha256=sha(actual))
    publish(folder/"trial.json", dict(mode=mode, times=times, authority=False, device_actions=0,
            acm=acm, pl011=pin(Path(serial.name)), kernel=sha(IMAGE),
            archive=sha(folder/"init.cpio.gz"), command=list(map(str, cmd)),
            sources=[pin(p) for p in (HERE/"guest.sh", HERE/"vm.py", HERE/"collect.py",
                                      HERE.parent/"l1_vm_fault.c", folder/"bind.c", HERE/"boot.inc",
                                      HERE/"proof.c", BOARD/"result.json", OUT/"kernel.sha256")]))
    print(times, flush=True)
    if mode in NORMAL:
        report = check_lifecycle(mode, actual.read_bytes(), lines, times)
        print(report)
        publish(folder/"result.json", dict(trial=pin(folder/"trial.json"), **report,
                authority=False, device_actions=0))
        return
    timings = l1_vm.check_fault(mode, lines, {k:v for k,v in times.items() if k not in ("ready","acm")})
    check_acm(mode, Path(log.name).read_bytes(), lines, times)
    publish(folder/"result.json", dict(trial=pin(folder/"trial.json"), **timings,
            acm_before_reset=times["reset"]-times["acm"], authority=False, device_actions=0))


if __name__ == "__main__":
    os.umask(0o077)
    mode, name = sys.argv[1:]
    folder = OUT/name
    require(mode in (*NORMAL, "direct", "soft") and folder.resolve() == folder and folder.parent == OUT, "trial")
    folder.mkdir()
    fixture(folder)
    run(folder, mode)
