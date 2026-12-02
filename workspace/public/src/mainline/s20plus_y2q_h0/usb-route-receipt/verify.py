"""Boot the actual AP's /init directly and inspect virtual RAM without opening ACM."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import tarfile
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build_uniloader_android import split_boot
import verify_acm_nonce_h0 as usb
import reader


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def scan(raw, key, bb):
    if hashlib.sha256(bb.read_bytes()).hexdigest() != "4d60ab3f5a59ebb2ca863f2f514e6924401b581e9b64f602665c008177626651":
        raise ValueError("wrong stock reader executable")
    rows = subprocess.check_output(["od", "-An", "-v", "-tx1"], input=raw)
    cmd = ["qemu-aarch64", bb, "awk", "-v", "key="+key, "-v", f"expected={len(raw)}", reader.program()]
    result = run(cmd, input=rows, capture_output=True, timeout=120)
    return reader.parse(result.returncode, result.stdout, result.stderr)


def check(exp, case):
    out = exp / ("check-" + case)
    out.mkdir()
    pair = json.loads((exp/"packaged/pair.json").read_bytes())
    ap = (exp/"packaged/AP.tar.md5").read_bytes()
    assert hashlib.sha256(ap).hexdigest() == pair["archives"]["candidate"]["ap"]["sha256"]
    with tarfile.open(fileobj=io.BytesIO(ap)) as tar:
        member, = tar.getmembers()
        assert member.isfile() and member.name == "boot.img.lz4"
        boot = subprocess.check_output(["lz4", "-dc"], input=tar.extractfile(member).read())
    _, handoff, initrd, _ = split_boot(boot)
    candidate = exp/"candidate"
    assert handoff == (candidate/"handoff/handoff.bin").read_bytes()
    assert initrd == (candidate/"initrd.gz").read_bytes()
    dt = usb.fixture(out, anchor=case != "no-anchor")

    def prop(*args):
        run(["fdtput", *args], stdout=subprocess.DEVNULL)

    prop("-ts", dt, "/", "compatible", "samsung,y2q", "lab,y2q-download", "linux,dummy-virt")
    prop(dt, "/", "lab,cable-fixed")
    if case not in ("no-adapter", "no-udc"):
        parent = "/soc@0/geniqup@9c0000"
        for node, compat in [("/soc@0", "simple-bus"), (parent, "simple-bus"), (parent+"/i2c@980000", "lab,y2q-mailbox")]:
            prop("-p", "-c", dt, node)
            prop("-ts", dt, node, "compatible", compat)
    if case == "slow-stage":
        prop(dt, "/", "lab,slow-stage")
    seed = usb.REFERENCE/"seed.ram"
    image = exp/"usb-model-kernel/arch/arm64/boot/Image"
    if case == "no-udc":
        image = candidate/"kernel-build/arch/arm64/boot/Image"
    with tempfile.TemporaryDirectory() as tmp:
        sock = Path(tmp)/"qmp"
        cmd = usb.vm.qemu()+["-serial", "stdio", "-qmp", f"unix:{sock},server=on,wait=off",
            "-kernel", image, "-dtb", dt, "-initrd", candidate/"initrd.gz",
            "-append", "console=ttyAMA0 rdinit=/init cpuidle.off=1",
            "-device", f"loader,file={seed},addr={usb.vm.BASE-usb.vm.GUARD:#x},force-raw=on"]
        with (out/"serial.log").open("wb") as log, subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                stdout=log, stderr=log, env=usb.vm.ENV) as guest:
            try:
                landmark = {"no-udc": b"stage=INIT_ENTERED", "slow-stage": b"Y2Q_MAIL stage 6", "no-adapter": b"Y2Q_CABLE plugged",
                            "routed": b"Y2Q_MAIL trigger 6", "no-anchor": b"Y2Q_MAIL trigger 6"}[case]
                end = time.monotonic()+45
                while landmark not in (out/"serial.log").read_bytes():
                    if guest.poll() is not None or time.monotonic()>end:
                        raise RuntimeError("missing virtual route landmark")
                    time.sleep(.1)
                time.sleep(2)
                with socket.socket(socket.AF_UNIX) as conn:
                    conn.settimeout(8)
                    conn.connect(str(sock))
                    with conn.makefile("rwb", buffering=0) as stream:
                        assert "QMP" in json.loads(stream.readline())

                        def qmp(name, arguments):
                            stream.write(json.dumps(dict(execute=name, arguments=arguments)).encode()+b"\n")
                            while True:
                                msg = json.loads(stream.readline())
                                if "event" not in msg:
                                    assert "return" in msg, msg
                                    return
                        qmp("qmp_capabilities", {})
                        qmp("stop", {})
                        dump = out/"virtual.ram"
                        qmp("pmemsave", dict(val=usb.vm.BASE-usb.vm.GUARD, size=seed.stat().st_size,
                                             filename=str(dump)))
            finally:
                guest.terminate()
                guest.wait(timeout=10)
    raw = dump.read_bytes()
    stock = usb.vm.stock_snapshot(raw[usb.vm.GUARD:-usb.vm.GUARD])
    import struct
    before = seed.read_bytes()
    cursor = struct.unpack_from("<I", before, usb.vm.GUARD+8)[0] % usb.vm.RING
    start = usb.vm.GUARD + usb.vm.HEADER + (cursor if cursor >= 256 else usb.vm.RING) - 256
    assert raw[:start] == before[:start] and raw[start+240:] == before[start+240:]
    bb = exp.parent/"s20plus-y2q-fdt-d0-20261123/busybox"
    facts = scan(stock, pair["nonce"], bb)
    log = (out/"serial.log").read_bytes()
    assert log.count(b"Y2Q_MAIL trigger 6") == int(case in ("routed", "no-anchor"))
    if case == "no-anchor":
        assert facts["state"] == "no_record" and raw == before
    elif case == "no-udc":
        assert {r["stage"] for r in facts["observations"]} == {"pid1", "udc-wait"}
    else:
        terminal, = [r for r in facts["observations"] if r["stage"] == "finished"]
        expected = {"routed": ("usb-readback", 63, "opcode-reply", 9),
                    "slow-stage": ("write-uncertain", 63, "stage-acknowledged", None),
                    "no-adapter": ("no-adapter", None, "no-write-observed", None)}
        assert tuple(terminal[k] for k in ("outcome","before","write_at_sample","after")) == expected[case]
    (out/"result.json").write_text(json.dumps(facts, indent=2)+"\n")
    print(case, facts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("case", choices=("routed","slow-stage","no-adapter","no-anchor","no-udc"))
    args = parser.parse_args()
    check(args.experiment.resolve(), args.case)
