"""Drive a post-enumeration challenge from the host through QEMU's virtual ACM."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import select
import subprocess
import tarfile
import tempfile
import time

import acm_nonce_h0 as protocol
from build_acm_nonce_h0 import EXP
from build_uniloader_android import split_boot
from tlmm_live_h0 import acm
from verify_tlmm_live_h0 import REFERENCE, first_trigger, fixture, vm

SOURCE = Path(__file__).resolve().parent


def test_ramdisk(out):
    candidate = EXP/"candidate"
    pair = json.loads((EXP/"packaged/pair.json").read_bytes())
    package = (EXP/"packaged/AP.tar.md5").read_bytes()
    assert hashlib.sha256(package).hexdigest() == pair["archives"]["candidate"]["ap"]["sha256"]
    with tarfile.open(fileobj=io.BytesIO(package)) as archive:
        member, = archive.getmembers()
        assert member.isfile() and member.name == "boot.img.lz4"
        boot = subprocess.check_output(["lz4", "-dc"], input=archive.extractfile(member).read())
    _, handoff, ramdisk, _ = split_boot(boot)
    assert handoff == (candidate/"handoff/handoff.bin").read_bytes()
    assert handoff.endswith((candidate/"kernel-build/arch/arm64/boot/Image").read_bytes())
    assert ramdisk == (candidate/"initrd.gz").read_bytes()
    relay = out/"lab-start"
    subprocess.run(["aarch64-linux-gnu-gcc", "-static", "-Os", "-Wall", "-Wextra", "-Werror",
                    "-o", relay, SOURCE/"acm-nonce-vm-host.c"], check=True)
    manifest = out/"relay.list"
    manifest.write_text(f"file /lab-start {relay} 0755 0 0\n")
    cpio = subprocess.check_output([candidate/"kernel-build/usr/gen_init_cpio", "-t", "0", manifest])
    path = out/"test-initrd.gz"
    path.write_bytes(ramdisk + gzip.compress(cpio, mtime=0))
    return path, "y2q-" + pair["nonce"]


class Capture:
    def __init__(self, guest):
        self.guest = guest
        self.log = bytearray()
        self.partial = b""
        self.rx = bytearray()
        self.tx = 0

    def wait(self, predicate, seconds):
        deadline = time.monotonic()+seconds
        while not predicate():
            left = deadline-time.monotonic()
            if left <= 0 or not select.select([self.guest.stdout], [], [], left)[0]:
                raise TimeoutError("virtual ACM observation expired")
            data = os.read(self.guest.stdout.fileno(), 8192)
            if not data or len(self.log) + len(data) > 512*1024:
                raise ValueError("incomplete or oversized VM trace")
            self.log.extend(data)
            lines = (self.partial + data).split(b"\n")
            self.partial = lines.pop()
            for line in lines:
                line = line.rstrip(b"\r")
                if line.startswith(b"H0_ERROR "):
                    raise RuntimeError(line.decode("ascii"))
                if line.startswith(b"H0_USB_RX "):
                    self.rx.extend(bytes.fromhex(line.split()[1].decode("ascii")))
                if line.startswith(b"H0_USB_TX "):
                    self.tx += int(line.split()[1])

    def send(self, data):
        target = self.tx + len(data)
        self.guest.stdin.write(data)
        self.guest.stdin.flush()
        self.wait(lambda: self.tx == target, 5)


def skip_first_trigger(sock, obj, out):
    end = time.monotonic()+5
    while not sock.exists() and time.monotonic()<end:
        time.sleep(.02)
    address = first_trigger(obj)
    script = out/"idle.gdb"
    script.write_text(f"target remote {sock}\nhbreak *{address:#x}\ncontinue\n"
                      f"python assert int(gdb.parse_and_eval('$pc')) % (1<<64) == {address}\n"
                      "set $pc=$pc+4\ndetach\n")
    with (out/"gdb.log").open("wb") as log:
        subprocess.run([vm.GDB,"-nx","-q","-batch","-x",script],stdout=log,stderr=log,check=True,timeout=35)


def exchange(cap, serial, case, out):
    build = serial[4:].encode("ascii")
    cap.wait(lambda: acm(bytes(cap.rx), serial, serial[4:]) is not None, 25)
    attrs = re.findall(rb"^H0_ATTR ([a-z]+)=([^\r\n]+)\r?$", cap.log, re.M)
    assert len(attrs) == 3 and dict(attrs) == {
        b"serial": serial.encode(), b"speed": b"480", b"product": b"S20+ y2q mainline witness",
    }
    if case == "partial-echo":
        cap.send(b"stale terminal text")
        previous = cap.rx.count(b" stage=ACM_READY\n")
        cap.wait(lambda: cap.rx.count(b" stage=ACM_READY\n") > previous, 3)
    # Fresh challenge is generated only AFTER the virtual host receives this build's ready pair.
    challenge, request = protocol.request(serial)
    invalid = case in ("wrong-build", "bad-nonce")
    if case == "wrong-build":
        request = request.replace(build, b"f"*32 if build != b"f"*32 else b"0"*32, 1)
    elif case == "bad-nonce":
        request = request[:-2] + b"X\n"
    (out/"request.bin").write_bytes(request)
    cap.send(request[:19])
    cap.send(request[19:-1])
    assert b"Y2Q6 R " not in cap.rx
    assert b"stage=REPLY_COMPLETE" not in cap.log and b"stage=REQUEST_INVALID" not in cap.log
    cap.send(request[-1:])
    stage = b"REQUEST_INVALID" if invalid else b"REPLY_COMPLETE"
    cap.wait(lambda: b"stage="+stage in cap.log, 5)
    expected = 0x047 if case=="idle" else 0x7bb
    state = facts = None
    if not invalid:
        cap.wait(lambda: re.search(rb"\nY2Q6 R [^\n]+\n", cap.rx), 5)
        frame, = re.findall(rb"\nY2Q6 R [^\n]+\n", cap.rx)
        state, facts = protocol.response(frame, serial, challenge)
        assert state == expected
        (out/"reply.bin").write_bytes(frame)
    # The parked PID1 cannot service a second challenge on the same connection.
    other, again = protocol.request(serial)
    assert other != challenge
    cap.send(again)
    try:
        cap.wait(lambda: cap.rx.count(b"Y2Q6 R ") > int(not invalid), 1.2)
    except TimeoutError:
        pass
    assert cap.rx.count(b"Y2Q6 R ") == int(not invalid)
    return dict(case=case, speed_mbps=480, pid1_park=stage.decode(), state=state,
                milestones=facts, request_bytes=len(request), replies=int(not invalid))


def verify(case, out):
    out.mkdir(parents=True, exist_ok=False)
    rd, serial = test_ramdisk(out)
    dt = fixture(out, anchor=case!="no-anchor")
    obj = EXP/"usb-model-kernel"
    seed = REFERENCE/"seed.ram"
    cmd = vm.qemu()+["-serial","stdio","-kernel",obj/"arch/arm64/boot/Image","-dtb",dt,"-initrd",rd,
                     "-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
                     "-device",f"loader,file={seed},addr={vm.BASE-vm.GUARD:#x},force-raw=on"]
    with tempfile.TemporaryDirectory() as tmp:
        sock = Path(tmp)/"debug"
        if case=="idle":
            cmd += ["-S","-gdb",f"unix:{sock},server=on,wait=off"]
        with subprocess.Popen(cmd,env=vm.ENV,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT) as guest:
            cap=Capture(guest)
            try:
                if case=="idle":
                    skip_first_trigger(sock,obj,out)
                result=exchange(cap, serial, case, out)
            finally:
                guest.terminate()
                (out/"console.log").write_bytes(cap.log)
                (out/"acm-rx.bin").write_bytes(cap.rx)
    (out/"result.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",choices=("ready","no-anchor","idle","wrong-build","bad-nonce","partial-echo"))
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    verify(args.case, (args.output or EXP/("exchange-"+args.case)).resolve())
