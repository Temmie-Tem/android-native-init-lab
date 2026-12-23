"""Use the retained virtual PM8150, GENI, dummy_hcd and a separate NCM peer."""
import argparse
import json
import os
from pathlib import Path
import re
import socket
import subprocess as sp
import sys
import time

from build_ssh import BASE, Y, PINS, read, archive
sys.path.insert(0, str(Y / "usb-mux"))
from verify import boot, usb, power
from verify_return import PON

FAULT = {"crash": 11, "hang": 19, "kill": 9}
RETURN = {"no-udc": 360, "wet": 546, "stuck": 354, "no-enumeration": 474}
CASES = [*FAULT, *RETURN, "routed", "already", "login", "lost-write", "write-fail", "no-pon"]


def fixture(o, case):
    dt = usb.fixture(o, anchor=True)
    loads = power.setup(dt, o, "provider-ready") if case != "no-udc" else []

    def put(*args):
        sp.run(["fdtput", *args], check=True)

    put("-ts", dt, "/", "compatible", "samsung,y2q", "lab,y2q-download", "linux,dummy-virt")
    if case != "no-udc":
        put(dt, "/", "lab,cable-fixed")
        flag = {"already": "always-usb", "stuck": "hang-bus", "wet": "wet",
                "no-enumeration": "no-enumeration"}.get(case, "routed")
        for node, prop in (("/", flag), (power.RSC, "tcs-completion"), (power.SE, "adapter")):
            put(dt, node, "lab," + prop)
        if case not in RETURN:
            put(dt, "/", "lab,observe-acm")
    else:
        put(dt, "/", "lab,no-udc")
    if case != "no-pon":
        node = ""
        for part in PON.split("/")[1:]:
            node += "/" + part
            put("-p", "-c", dt, node)
            put("-ts", dt, node, "compatible", "qcom,pm8998-pon" if node == PON else "simple-bus")
        put("-tx", dt, PON, "reg", "800")
    if case in ("write-fail", "lost-write"):
        put(dt, "/", "lab," + case)
    return dt, loads + [(usb.REFERENCE/"seed.ram", usb.vm.BASE-usb.vm.GUARD)]


def overlay(d, o, case, rd):
    if case in RETURN:
        return rd
    manifest = o / "vm.list"
    items = [f"file /lab-host {d}/peer 0700 0 0"]
    for name, value in (("fault", FAULT.get(case)), ("channels", 7 if case == "login" else None)):
        if value:
            (o / name).write_text(str(value))
            items.append(f"file /{name} {o}/{name} 0400 0 0")
    manifest.write_text("\n".join(items) + "\n")
    combined = o / "vm.gz"
    combined.write_bytes(rd.read_bytes() + archive(manifest))
    return combined


def check_witness(log, pair, case):
    block, = re.findall(rb"H0_ACM 00 480 (.*?)H0_ACM_END", log, re.S)
    lines = [s for s in block.splitlines() if s]
    suffix = b"009 route=0808010900000000" if case == "already" else b"03f route=080b013f05550109"
    expected = (b"S20PLUS_Y2Q_MAINLINE_V1 id=" + pair["nonce"].encode() +
                b" pid=1 se0=09010000,00000002,0c000000,03000000,0c030000 status=82b1098100 first=" + suffix)
    if len(lines) < 3 or any(s != expected for s in lines):
        raise ValueError("ACM witness mismatch")


def test(d, o, case, dry=False):
    o.mkdir(mode=0o700)
    if dry:
        pair = json.loads((d / "candidate/kernel-inputs.json").read_text())
        rd = d / "dry.gz"
    else:
        pair, _ = boot.verify_package(d)
        rd = d / "candidate/initrd.gz"
    read(d / "usb-model-kernel/.config", PINS["model"][1])
    dt, loads = fixture(o, case)
    log = o / "console.log"
    cmd = ["timeout", "-k", "4", "625" if case == "login" else "180", *usb.vm.qemu(),
           "-no-reboot", "-serial", "file:" + str(log),
           "-kernel", d/"usb-model-kernel/arch/arm64/boot/Image", "-dtb", dt,
           "-initrd", overlay(d, o, case, rd), "-append", "console=ttyAMA0 cpuidle.off=1 rdinit=/init"]
    for path, addr in loads:
        cmd += ["-device", f"loader,file={path},addr={addr:#x},force-raw=on"]
    if case == "login":
        cmd += ["-device", "virtio-serial-device"]
        for i in range(1, 8):
            cmd += ["-chardev", f"socket,id=s{i},path=ch{i},server=on,wait=off",
                    "-device", f"virtserialport,chardev=s{i},name=ncm{i},nr={i}"]
    else:
        cmd += ["-icount", "shift=2,sleep=off"]
    end = time.monotonic() + 60
    def data():
        return log.read_bytes() if log.exists() else b""
    def wait(marker):
        while marker not in data():
            if guest.poll() is not None or time.monotonic() > end or b"H0_ERROR" in data():
                raise RuntimeError("missing VM milestone " + marker.decode())
            time.sleep(.05)
    fail = {"lost-write": b"REASON_NOT_VERIFIED", "write-fail": b"REASON_NOT_VERIFIED",
            "no-pon": b"NO_PON"}.get(case)
    begin = time.monotonic()
    with (o / "qemu.log").open("wb") as err, sp.Popen(
            cmd, cwd=o, stdin=sp.DEVNULL, stdout=err, stderr=err, env=usb.vm.ENV) as guest:
        try:
            if case == "login":
                wait(b"H0_CHANNEL 7")
                wait(b"H0_ACM_END")
                if dry:
                    wait(b"VM_ONLY_BOUND")
                    with socket.socket(socket.AF_UNIX) as sock:
                        sock.settimeout(6)
                        sock.connect(str((o / "ch1").relative_to(Path.cwd())))
                        sock.sendall(b"TCP\n")
                        assert sock.recv(64) == b"VM_TCP_OK\n"
                    check_witness(data(), pair, case)
                    (o / "result.json").write_text(json.dumps(dict(case=case, model_only=True,
                        acm_interface=0, ncm_interface=2, tcp_roundtrip=True, ssh_tested=False))+"\n")
                    print("VM-only TCP and ACM passed, no SSH tested")
                    return
                from login import checks
                checks(d, o)
            if fail:
                wait(b"stage=" + fail)
                time.sleep(.5)
                assert guest.poll() is None
            else:
                assert guest.wait(timeout=628 if case == "login" else 186) == 0
        finally:
            if guest.poll() is None:
                guest.terminate()
                guest.wait(timeout=8)
    raw = data()
    assert not any(x in raw for x in (b"Y2Q_MAIL unexpected", b"Kernel panic", b"H0_ERROR", b"Oops:"))
    assert raw.count(b"Y2Q_MODEL write 88f 2b") == raw.count(b"Y2Q_MODEL write ") == (case != "no-pon")
    assert (b"Restarting system" in raw) == (not fail)
    if case != "no-pon":
        ts, = re.findall(rb"\[\s*(\d+\.\d+)\] Y2Q_MODEL write 88f 2b", raw)
        assert abs(float(ts)-RETURN.get(case, 552)) < .5, float(ts)
    if case == "no-udc":
        assert b"stage=UDC_NOT_PRESENT" in raw and b"Y2Q_CABLE" not in raw
    if case == "wet":
        assert b"Y2Q_MAIL bc" in raw and b"Y2Q_MAIL stage" not in raw
    if case == "stuck":
        assert raw.count(b"Y2Q_MODEL hang") == 1
    if case not in RETURN:
        check_witness(raw, pair, case)
    assert raw.count(b"Y2Q_MAIL trigger 6") == (case not in ("already", "wet", "stuck", "no-udc"))
    if case in FAULT:
        assert b"H0_FAULT %d" % FAULT[case] in raw
        if case == "crash" and not dry:
            # Debian Dropbear installs its own SIGSEGV handler and exits 1.
            assert raw.count(b"Aiee, segfault!") == 1
            assert re.findall(rb"Y2Q_SERVICE exit=(\d+)", raw) == [b"256"]
        elif case != "hang":
            assert re.findall(rb"Y2Q_SERVICE exit=(\d+)", raw) == [str(FAULT[case]).encode()]
    if case not in ("crash", "kill"):
        assert b"Y2Q_SERVICE exit=" not in raw
    result = dict(case=case, model_only=dry, wall_s=round(time.monotonic()-begin, 2),
                  pon_s=float(ts) if case != "no-pon" else None, restart=not fail)
    (o / "result.json").write_text(json.dumps(result)+"\n")
    print(result, flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dir", type=Path)
    p.add_argument("name")
    p.add_argument("case", choices=CASES)
    p.add_argument("--dry", action="store_true", help="development fixture only, never SSH evidence")
    a = p.parse_args()
    d = a.dir.resolve(strict=True)
    assert d.parent == BASE.parent and d.name.startswith("s20plus-y2q-usb-ssh-")
    assert (d / a.name).resolve().parent == d and __debug__
    test(d, d/a.name, a.case, a.dry)
