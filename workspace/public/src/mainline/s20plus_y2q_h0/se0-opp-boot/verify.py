"""Read retained RAM from the exact ARM64 candidate without any gadget transport."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tarfile
import tempfile
import time

import reader

sys.path.insert(0, str(reader.HERE.parent))
from build_consolidated import local_adapter
from build_uniloader_android import split_boot
import verify_acm_nonce_h0 as usb

sys.path.insert(0, str(reader.HERE.parent / "se0-power"))
power = local_adapter(reader.HERE.parent / "se0-power/verify.py",
    "9d31918cbab3d7c683f5c27b9bdceb0bc29340a9a44c18d6fb9734f015ed73e2", [],
    {})
CASES = ("no-udc", "provider-missing", "cx-pending", "no-anchor")


def scan(raw, key, busybox):
    if hashlib.sha256(busybox.read_bytes()).hexdigest() != "4d60ab3f5a59ebb2ca863f2f514e6924401b581e9b64f602665c008177626651":
        raise ValueError("wrong original Android BusyBox")
    rows = subprocess.check_output(["od", "-An", "-v", "-tx1"], input=raw)
    output = subprocess.run(["qemu-aarch64", busybox, "awk", "-v", "key=" + key, "-v",
                             f"expected={len(raw)}", reader.program()],
                            input=rows, capture_output=True, timeout=120)
    return reader.parse(output.returncode, output.stdout, output.stderr)


def verify_package(exp):
    candidate = exp / "candidate"
    meta = json.loads((exp / "packaged/pair.json").read_bytes())
    archive = (exp / "packaged/AP.tar.md5").read_bytes()
    assert hashlib.sha256(archive).hexdigest() == meta["archives"]["candidate"]["ap"]["sha256"]
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        member, = tar.getmembers()
        assert member.isfile() and member.name == "boot.img.lz4"
        boot = subprocess.check_output(["lz4", "-dc"], input=tar.extractfile(member).read())
    _, handoff, initrd, _ = split_boot(boot)
    image = candidate / "kernel-build/arch/arm64/boot/Image"
    assert handoff == (candidate / "handoff/handoff.bin").read_bytes()
    assert initrd == (candidate / "initrd.gz").read_bytes() == (candidate / "handoff/bound-initrd.gz").read_bytes()
    assert image.read_bytes() == (candidate / "handoff/bound-Image").read_bytes()
    return meta, image


def dump_ram(sock, path, size):
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(10)
        conn.connect(str(sock))
        with conn.makefile("rwb", buffering=0) as control:
            assert "QMP" in json.loads(control.readline())

            def qmp(command, arguments=None):
                control.write(json.dumps(dict(execute=command, arguments=arguments or {})).encode() + b"\n")
                while True:
                    message = json.loads(control.readline())
                    if "event" not in message:
                        assert "return" in message, message
                        return

            qmp("qmp_capabilities")
            qmp("stop")
            qmp("pmemsave", dict(val=usb.vm.BASE-usb.vm.GUARD, size=size, filename=str(path)))


def vm(exp, case):
    pair, image = verify_package(exp)
    out = exp / ("vm-checkpoints-" + case)
    out.mkdir()
    seed = usb.REFERENCE / "seed.ram"
    dt = usb.fixture(out, anchor=case != "no-anchor")
    loads = power.setup(dt, out, "child-fails" if case == "provider-missing" else "provider-ready")
    if case == "cx-pending":
        # Force an upward CX vote against passive RAM. No synthetic completion.
        db_path = out / "db.bin"
        data = bytearray(db_path.read_bytes())
        aux_offset, = struct.unpack_from("<H", data, 12)
        struct.pack_into("<HH", data, 144 + 20, 4, 0x100)
        struct.pack_into("<HH", data, 144 + aux_offset + 0x100, 0, 0x30)
        db_path.write_bytes(data)
    loads.append((seed, usb.vm.BASE-usb.vm.GUARD))
    with tempfile.TemporaryDirectory() as tmp:
        sock = Path(tmp) / "qmp"
        command = usb.vm.qemu() + ["-serial", "stdio", "-qmp", f"unix:{sock},server=on,wait=off",
              "-kernel", image, "-dtb", dt, "-initrd", exp / "candidate/initrd.gz",
              "-append", "console=ttyAMA0 rdinit=/init cpuidle.off=1"]
        for path, address in loads:
            command.extend(["-device", f"loader,file={path},addr={address:#x},force-raw=on"])
        log = out / "guest.log"
        with log.open("wb") as stream, subprocess.Popen(command, stdin=subprocess.DEVNULL,
                stdout=stream, stderr=stream, env=usb.vm.ENV) as guest:
            try:
                landmark = b"Freeing initrd memory" if case == "cx-pending" else b"stage=INIT_ENTERED"
                end = time.monotonic() + 25
                while landmark not in log.read_bytes():
                    if guest.poll() is not None or time.monotonic() > end:
                        raise RuntimeError("virtual checkpoint landmark missing")
                    time.sleep(0.05)
                time.sleep(0.5)
                dump = out / "virtual.ram"
                dump_ram(sock, dump, seed.stat().st_size)
            finally:
                guest.terminate()
                guest.wait(timeout=10)
    raw, before = dump.read_bytes(), seed.read_bytes()
    pos = struct.unpack_from("<I", before, usb.vm.GUARD+8)[0] % usb.vm.RING
    start = usb.vm.GUARD + usb.vm.HEADER + (pos if pos >= 256 else usb.vm.RING) - 256
    assert raw[:start] == before[:start] and raw[start+240:] == before[start+240:]
    stock = usb.vm.stock_snapshot(raw[usb.vm.GUARD:-usb.vm.GUARD])
    busybox = exp.parent / "s20plus-y2q-fdt-d0-20261123/busybox"
    result = scan(stock, pair["nonce"], busybox)
    if case == "no-anchor":
        assert raw == before and result["state"] == "no_record", result
    else:
        assert result["state"] == "observed" and result["windows"] == 1, result
        if case == "cx-pending":
            assert any(row["last_stage"] == "cx-vote" and row["last_result"] is None and
                       "provider" in row["succeeded"] and "pid1" not in row["succeeded"]
                       for row in result["observations"]), result
        else:
            latest = next(row for row in result["observations"] if row["last_stage"] == "udc-wait")
            assert latest["last_result"] is None and "pid1" in latest["succeeded"], result
            assert "dwc3-core" not in latest["entered"], result
            assert ("provider" in latest["succeeded"]) == (case != "provider-missing"), result
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(case, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("case", choices=CASES)
    args = parser.parse_args()
    vm(args.experiment.resolve(strict=True), args.case)
