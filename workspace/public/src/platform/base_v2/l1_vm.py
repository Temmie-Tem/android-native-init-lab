"""Offline control cases using the retained L0 command, NICs and serial stream."""
import os
import re
import selectors
import shutil
import subprocess
import sys
import time
import uuid

from build_l1 import (HERE, HOME, IMAGE, bind, compile_arm, destination,
                      read, pin, publish, require, sha, sk)


def fault_module(folder):
    shutil.copyfile(HERE/"l1_vm_fault.c", folder/"fault.c")
    (folder/"Makefile").write_text("obj-m := fault.o\n")
    subprocess.run(["make", "-s", "-C", HOME/"kernel", f"M={folder}", "ARCH=arm64",
                    "CROSS_COMPILE=aarch64-linux-gnu-", "modules"], check=True)
    module = folder/"fault.ko"
    require("ARM aarch64" in subprocess.check_output(["file", module], text=True), "module ABI")
    return module.read_bytes()


def fixture(folder, src, mode):
    info = read(src/"build-sk02.json")
    require(info["vm"] and info["kernel"] == sha(IMAGE) and
            info["archive"] == sha(src/"init.cpio.gz"), "wrong L1 fixture")
    ram = sk.unpack((src/"init.cpio.gz").read_bytes())
    if mode != "network":
        # Minimize second boot latency and omit all service credentials.
        ram = {k: ram[k] for k in ("dev", "dev/console", "proc", "sys", "network", "network/busybox")}
    ram["init"] = ((HERE/"l1_vm_init.sh").read_bytes(), 0o100500, 0, 0, 0)
    if mode == "network":
        compile_arm(folder, "network-test", ["-static", "-I", src, HERE/"l1_vm_net.c"])
        ram["network-test"] = ((folder/"network-test").read_bytes(), 0o100500, 0, 0, 0)
    else:
        ram["fault.ko"] = (fault_module(folder), 0o100400, 0, 0, 0)
    for name in ("board.inc", "peer_constants.h"):
        require(sha(src/name) == info["generated"][name], "changed VM binding")
        shutil.copyfile(src/name, folder/name)
    (folder/"init.cpio.gz").write_bytes(sk.archive(ram))


REASONS = {"soft": "softlockup: hung tasks", "direct": "L1 direct", "hard": "Hard LOCKUP"}
RESET = re.compile(r"arm_psci_call PSCI Call x0=0x0*(?:84000009|c4000012) ")


def check_fault(mode, lines, times):
    boots = re.findall(r"^L1 boot (\S+)$", lines, re.M)
    require(len(boots)==2 and uuid.UUID(boots[0]) != uuid.UUID(boots[1]), "second boot")
    reason = REASONS[mode]
    require(lines.count("L1 induce ") == lines.count("L1 panic ") == 1 and
            f"L1 induce {mode}\n" in lines and f"L1 panic {reason}\n" in lines and
            "L1 failure" not in lines, "panic reason")
    settings = dict(panic=5, watchdog=1, watchdog_thresh=5, soft_watchdog=1,
                    nmi_watchdog=1, softlockup_panic=1, hardlockup_panic=1,
                    hung_task_panic=1, hung_task_timeout_secs=120)
    for key, val in settings.items():
        require(lines.count(f"L1 {key}={val}\n")==1, key)
    require(lines.count("L1 watchdog_cpumask=0-1\n") == 1, "two CPUs")
    require(len(RESET.findall(lines))==1 and
            lines.index("L1 boot ") < lines.index("L1 induce ") < lines.index("L1 panic ") < RESET.search(lines).start() <
            lines.rindex("L1 boot "), "reset chronology")
    require(set(times) == {"boot1", "induce", "panic", "reset", "boot2"} and
            0 < times["boot1"] <= times["induce"], "missing or late boot")
    delta = times["panic"]-times["induce"]
    delay = times["reset"]-times["panic"]
    restart = times["boot2"]-times["reset"]
    limits = {"direct": 0 <= delta < 2, "soft": 8 < delta < 20, "hard": 4 < delta < 24}
    require(limits[mode] and
            4.8 <= delay < 6 and 0 < restart < 8, "detection or reboot interval")
    return dict(to_panic=delta, panic_to_reset=delay, reset_to_pid1=restart)


def check_time(lines):
    actions = re.findall(r"^L1 NTP (unavailable|step_us|slew_us)", lines, re.M)
    require(actions == ["unavailable", "step_us", "slew_us", "slew_us", "unavailable"],
            "first successful time step and subsequent slews")
    times = [tuple(map(int, row)) for row in re.findall(
        r"^L1 NTP (?:step|slew)_us=(-?\d+) utc_us=(\d+) boot_us=(\d+)$", lines, re.M)]
    require(len(times) == 3 and times[0][0] > 2100000000000000 and
            2208988800000000 <= times[0][1] < 2208988802000000 and
            all(900000 < row[0] < 1100000 and 59000000 < row[2]-prev[2] < 61000000
                for prev, row in zip(times, times[1:])), "era, rate or offset")
    return dict(step_us=times[0][0], slews_us=[t[0] for t in times[1:]])


def run(folder, src, mode):
    vm = bind()
    fixture(folder, src, mode)
    cmd, _, _ = vm.command(folder, folder/"lan.pcap", [0]*4)
    # No host endpoints. For packet tests wire the two existing virtio NICs
    # together entirely inside QEMU. No tap, user networking, disk or DHCP.
    for net in ("lan", "usb"):
        idx, = [i for i,s in enumerate(cmd) if str(s).startswith("user,id="+net+",restrict=on,")]
        cmd[idx] = f"hubport,id={net},hubid=0"
    if mode != "network":
        cmd.remove("-no-reboot")
        cmd += ["-trace", "enable=arm_psci_call"]
    log = folder/"console.log"
    times = {}
    start = time.monotonic()
    env = dict(LD_LIBRARY_PATH=str(vm.sta.vm.QROOT/"usr/lib/x86_64-linux-gnu"), LANG="C")
    with log.open("xb", buffering=0) as out, selectors.DefaultSelector() as sel:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, env=env)
        try:
            sel.register(p.stdout, selectors.EVENT_READ)
            raw = b""
            while time.monotonic()-start < (275 if mode == "network" else 60):
                if not sel.select(1):
                    continue
                data = os.read(p.stdout.fileno(), 4096)
                if not data:
                    break
                out.write(data)
                raw += data
                require(len(raw)<262144, "serial limit")
                now = time.monotonic()-start
                if b"L1 boot " in raw and "boot1" not in times:
                    times["boot1"] = now
                    p.stdin.write(mode.encode()+b"\n")
                    p.stdin.flush()
                for key in ("induce", "panic"):
                    if b"L1 "+key.encode()+b" " in raw:
                        times.setdefault(key, now)
                if RESET.search(raw.decode(errors="replace")):
                    times.setdefault("reset", now)
                if raw.count(b"L1 boot ")==2 and raw.endswith(b"\n"):
                    times["boot2"] = now
                    break
            if mode == "network":
                require(p.wait(timeout=3)==0, "packet case did not power off")
        finally:
            if p.poll() is None:
                p.kill()
            p.wait(timeout=5)
    lines = log.read_text(errors="replace")
    if mode == "network":
        require("L1 network PASS\n" in lines, "packet test")
        result = check_time(lines)
    else:
        result = check_fault(mode, lines, times)
        first, second = re.findall(r"^L1 boot (\S+)$", lines, re.M)
        result.update(previous_boot=first, next_boot=second, panic_reason=REASONS[mode],
                      reason_source="QEMU_PL011", usb_tail=None)
    publish(folder/"result.json", dict(mode=mode, times=times, result=result,
        authority=False, device_actions=0, console=pin(log), command=list(map(str,cmd)),
        kernel=sha(IMAGE), archive=sha(folder/"init.cpio.gz"), source=pin(src/"build-sk02.json")))
    print(mode, result)


if __name__ == "__main__":
    os.umask(0o077)
    require(len(sys.argv)==4 and sys.argv[1] in ("network", *REASONS), "MODE VM_DIR NEW_DIR")
    src = HOME/sys.argv[2]
    require(src.parent == HOME and src.resolve()==src, "VM directory")
    run(destination(sys.argv[3]), src/"vm", sys.argv[1])
