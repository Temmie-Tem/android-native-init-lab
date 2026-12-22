"""Timed Download request of the packaged S20+ mux image, offline VM only.

The PM8150 PON registers are the December 3 model. It accepts exactly one
write of (old & 1) | 0x2a at 0x88f, so any other or repeated write fails.
"""
import argparse
import json
from pathlib import Path
import subprocess
import time

from verify import boot, power, usb

PON = "/soc@0/spmi@c440000/pmic@0/pon@800"
# writes, final PID 1 stage, guest restarts, allowed result slots (return.h)
CASES = {
    "return": (1, None, True, {14}),
    "return-routed": (1, None, True, {20, 21, 22}),
    "return-no-udc": (1, None, True, {1}),
    "write-fail": (1, b"REASON_NOT_VERIFIED", False, {14}),
    "lost-write": (1, b"REASON_NOT_VERIFIED", False, {14}),
    "no-pon": (0, b"NO_PON", False, {14}),
    # The main thread never comes back from its first bus transfer.
    "stuck": (1, None, True, {0}),
}


def check(exp, case):
    writes, stage, restarts, slots = CASES[case]
    boot.verify_package(exp)
    out = exp / ("return-" + case)
    out.mkdir()
    dt = usb.fixture(out, anchor=True)
    loads = power.setup(dt, out, "provider-ready") if case in ("return-routed", "stuck") else []

    def put(*args):
        subprocess.run(["fdtput", *args], check=True)

    put("-ts", dt, "/", "compatible", "samsung,y2q", "lab,y2q-download", "linux,dummy-virt")
    put(dt, "/", "lab,cable-fixed" if case != "return-no-udc" else "lab,no-udc")
    if case in ("return-routed", "stuck"):
        for node, flag in [("/", "routed" if case != "stuck" else "hang-bus"), (power.RSC, "tcs-completion"), (power.SE, "adapter")]:
            put(dt, node, "lab," + flag)
    if case != "no-pon":
        node = ""
        for part in PON.split("/")[1:]:
            node += "/" + part
            put("-p", "-c", dt, node)
            put("-ts", dt, node, "compatible", "qcom,pm8998-pon" if node == PON else "simple-bus")
        put("-tx", dt, PON, "reg", "800")
    if case in ("write-fail", "lost-write"):
        put(dt, "/", "lab," + case)
    model = "usb-model-kernel"
    cmd = usb.vm.qemu() + ["-no-reboot", "-serial", "file:" + str(out/"serial.log"),
        "-kernel", exp/model/"arch/arm64/boot/Image", "-dtb", dt,
        "-initrd", exp/"candidate/initrd.gz",
        "-append", "console=ttyAMA0 cpuidle.off=1 rdinit=/init"]
    for path, addr in loads + [(usb.REFERENCE/"seed.ram", usb.vm.BASE-usb.vm.GUARD)]:
        cmd += ["-device", f"loader,file={path},addr={addr:#x},force-raw=on"]
    begin = time.monotonic()
    with (out/"qemu.log").open("wb") as err, subprocess.Popen(
            cmd, stdin=subprocess.DEVNULL, stdout=err, stderr=err, env=usb.vm.ENV) as guest:
        log = lambda: (out/"serial.log").read_bytes() if (out/"serial.log").exists() else b""
        try:
            final = b"Restarting system" if restarts else b"stage=" + stage
            while final not in log():
                if guest.poll() is not None or time.monotonic() - begin > 400:
                    raise RuntimeError("no final PID 1 stage")
                time.sleep(.2)
            seen = time.monotonic() - begin
            if restarts:
                assert guest.wait(timeout=15) == 0
            else:
                time.sleep(5)
                assert guest.poll() is None
        finally:
            if guest.poll() is None:
                guest.terminate()
                guest.wait(timeout=8)
    text = log()
    assert b"Kernel panic" not in text and seen >= 145
    slot = (seen - 150) / 6
    assert round(slot) in slots and -0.05 < slot - round(slot) < 0.45, seen
    assert text.count(b"Y2Q_MODEL write 88f 2b") == writes == text.count(b"Y2Q_MODEL write ")
    assert (b"Restarting system" in text) is restarts
    if case == "return-no-udc":
        assert b"stage=UDC_NOT_PRESENT" in text
    if case == "stuck":
        assert text.count(b"Y2Q_MODEL hang") == 1 and b"ACM_" not in text
    if case == "return-routed":
        assert text.count(b"Y2Q_MAIL trigger 6") == 1
    result = dict(case=case, wall_s=round(seen, 1), slot=round(slot), writes=writes, stage=stage and stage.decode(),
                  restarted=restarts)
    (out/"result.json").write_text(json.dumps(result) + "\n")
    print(result, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("case", choices=CASES)
    args = parser.parse_args()
    check(args.experiment.resolve(strict=True), args.case)
