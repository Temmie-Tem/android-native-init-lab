"""One locked, offline USB mux VM case. Call under the operator's VM flock."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import time

Y2Q = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(Y2Q / "usb-route-receipt"), str(Y2Q)]
import reader
from build_consolidated import local_adapter

# Reuse the AP unpacker, RPMhPD fixture and calibrated stock snapshot/scan.
boot = local_adapter(Y2Q / "se0-opp-boot/verify.py",
    "5a6e60922ad33f39762909878842c764df1e06b37b2c9d5b2c586c090d2ff08e", [], {})
usb, power = boot.usb, boot.power
APPEND = "console=ttyAMA0 cpuidle.off=1 rdinit=/init"
SETTLE = 0  # extra seconds before the VM is stopped

# outcome, write progress, number of read commands, virtual ACM expected
CASES = {
    "routed": ("usb-readback", 5, 3, True),
    "no-enumeration": ("usb-readback", 5, 3, False),
    "no-anchor": ("usb-readback", 5, 3, True),
    "always-usb": ("already-usb", 0, 1, True),
    "fresh-usb": ("already-usb", 0, 2, True),
    "unknown": ("not-open", 0, 1, False),
    "no-clock": ("no-adapter", 0, 0, False),
    "bad-id": ("unknown-id", 0, 0, False),
    "wet": ("skip", 0, 0, False),
    "busy": ("no-mailbox", 0, 0, False),
    "bad-echo": ("no-mailbox", 0, 1, False),
    "slow-stage": ("write-uncertain", 2, 2, False),
    "edge": ("usb-readback", 5, 3, True),
    "lost-strobe": ("write-uncertain", 3, 2, False),
    "write-echo": ("write-uncertain", 4, 2, True),
    "readback-open": ("readback-unproved", 5, 3, True),
}


def capture(out, cmd, acm, wait, seed):
    log, dump = out / "serial.log", out / "virtual.ram"
    cmd += ["-serial", "file:" + str(log), "-qmp", "stdio"]
    with (out / "qemu.log").open("wb") as err, subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, env=usb.vm.ENV) as guest:
        def qmp(name, **args):
            guest.stdin.write(json.dumps(dict(execute=name, arguments=args)).encode() + b"\n")
            guest.stdin.flush()
            while True:
                packet = json.loads(guest.stdout.readline())
                if "event" not in packet:
                    assert "return" in packet, packet
                    return

        try:
            assert "QMP" in json.loads(guest.stdout.readline())
            qmp("qmp_capabilities")
            end = time.monotonic() + 45
            while not log.exists() or b"Y2Q_CABLE plugged-route-open" not in log.read_bytes():
                if guest.poll() is not None or time.monotonic() >= end:
                    raise RuntimeError("no virtual UDC pull-up attempt")
                time.sleep(.1)
            if acm:
                while log.read_bytes().count(b"H0_USB_RX ") < 2:
                    if guest.poll() is not None or time.monotonic() >= end:
                        raise RuntimeError("no repeated ACM report")
                    time.sleep(.1)
            else:
                time.sleep(wait)
            time.sleep(SETTLE)
            qmp("stop")
            qmp("pmemsave", val=usb.vm.BASE-usb.vm.GUARD, size=seed.stat().st_size, filename=str(dump))
        finally:
            guest.terminate()
            guest.wait(timeout=8)
    return log.read_bytes(), dump.read_bytes()


def check(exp, case):
    outcome, tx, reads, acm = CASES[case]
    pair, _ = boot.verify_package(exp)
    out = exp / ("mux-" + case)
    out.mkdir()
    rd = exp / "candidate/initrd.gz"
    dt = usb.fixture(out, anchor=case != "no-anchor")
    loads = power.setup(dt, out, "provider-ready")
    if acm:
        # The older /lab-start entry bypasses the exact /init recorder.
        # The virtual host runs separately, after the candidate mounts /dev.
        (out / "test-initrd.gz").write_bytes(rd.read_bytes() + (exp / "relay.gz").read_bytes())
        rd = out / "test-initrd.gz"
        subprocess.run(["fdtput", dt, "/", "lab,observe-acm"], check=True)
    for node, flag in [("/", "cable-fixed"), ("/", case), (power.RSC, "tcs-completion")]:
        subprocess.run(["fdtput", dt, node, "lab," + flag], check=True)
    if case != "no-clock":
        subprocess.run(["fdtput", dt, power.SE, "lab,adapter"], check=True)
    seed = usb.REFERENCE / "seed.ram"
    cmd = usb.vm.qemu() + ["-kernel", exp/"usb-model-kernel/arch/arm64/boot/Image",
        "-dtb", dt, "-initrd", rd, "-append", APPEND]
    for path, addr in loads + [(seed, usb.vm.BASE-usb.vm.GUARD)]:
        cmd += ["-device", f"loader,file={path},addr={addr:#x},force-raw=on"]
    log, raw = capture(out, cmd, acm, 18 if case == "no-clock" else 7 if reads >= 2 else 2, seed)
    assert not any(t in log for t in (b"Y2Q_MAIL unexpected", b"Kernel panic", b"H0_ERROR"))
    for op, count in ((b"stage 5", reads), (b"trigger 5", reads),
                      (b"stage 6", int(tx >= 1)), (b"trigger 6", int(tx >= 3))):
        assert log.count(b"Y2Q_MAIL " + op) == count, op
    before = seed.read_bytes()
    cursor = struct.unpack_from("<I", before, usb.vm.GUARD + 8)[0] % usb.vm.RING
    start = usb.vm.GUARD + usb.vm.HEADER + (cursor if cursor >= 256 else usb.vm.RING) - 256
    assert raw[:start] == before[:start] and raw[start+240:] == before[start+240:]
    stock = usb.vm.stock_snapshot(raw[usb.vm.GUARD:-usb.vm.GUARD])
    facts = boot.scan(stock, pair["nonce"], exp.parent/"s20plus-y2q-fdt-d0-20261123/busybox")
    (out/"result.json").write_text(json.dumps(facts, indent=2)+"\n")
    terminal = None
    if case == "no-anchor":
        assert raw == before and facts["state"] == "no_record"
    else:
        terminal, = [r for r in facts["observations"] if r["stage"] == "finished"]
        assert terminal["outcome"] == outcome and terminal["write_at_sample"] == reader.WRITES[tx]
    if acm:
        attrs = re.findall(rb"^H0_ATTR ([a-z]+)=([^\r\n]+)\r?$", log, re.M)
        assert len(attrs) == 3 and dict(attrs) == {
            b"serial": ("y2q-" + pair["nonce"]).encode(), b"speed": b"480",
            b"product": b"S20+ y2q mainline witness"}
        rx = b"".join(bytes.fromhex(s.decode()) for s in re.findall(rb"H0_USB_RX ([0-9a-f]+)", log))
        (out/"rx.bin").write_bytes(rx)
        lines = rx.splitlines()
        complete = [line for line in lines if line]
        assert len(complete) >= 2 and len(set(complete)) == 1 and len(complete[0]) <= 256
        match = re.fullmatch(rb"S20PLUS_Y2Q_MAINLINE_V1 id=" + pair["nonce"].encode() +
            rb" pid=1 se0=09010000,00000002,0c000000,03000000,0c030000 status=82b1098100"
            rb" first=([0-9a-f]{3}) route=([0-9a-f]{16})", complete[0])
        assert match and int(match[1], 16) == (9 if case == "always-usb" else 63)
        line = reader.observation(bytes.fromhex(match[2].decode()))
        assert line["stage"] == "finished" and line["outcome"] == outcome
        assert line["write_at_sample"] == reader.WRITES[tx] and (terminal is None or line == terminal)
        terminal = line
    assert terminal["before"] == (63 if tx else 9 if outcome == "already-usb" else 0 if case == "unknown" else None)
    assert terminal["after"] == (9 if outcome == "usb-readback" else 63 if case == "readback-open" else None)
    print(case, outcome, terminal["write_at_sample"], facts["state"], "ACM" if acm else "direct")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("case", choices=CASES)
    args = parser.parse_args()
    check(args.experiment.resolve(strict=True), args.case)
