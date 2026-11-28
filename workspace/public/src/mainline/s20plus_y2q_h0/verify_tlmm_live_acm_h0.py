"""Receive the packaged PID1's new line on an isolated virtual CDC ACM host."""
import argparse
import gzip
import json
import os
import re
import selectors
import socket
import tempfile
import subprocess
import time

from build_tlmm_live_h0 import EXP, OUT
from tlmm_live_h0 import acm
from tlmm_live_h0 import return_snapshot
from verify_tlmm_live_h0 import first_trigger, fixture, REFERENCE, vm

LAB = EXP.with_name("s20plus-y2q-host-closure-20261127")


def ramfs(out):
    source = (LAB/"observer.c").read_text()
    old = 'if (memmem(data,used," stage=ACM_READY\\n",17)) break;'
    assert source.count(old) == 1
    source = source.replace(old, '''char *frame = memmem(data,used,"\\nY2Q5 ",6);
            if (frame && memchr(frame+6,'\\n',data+used-(frame+6))) break;''')
    unit = out/"observer.c"
    unit.write_text(source)
    subprocess.run(["aarch64-linux-gnu-gcc","-D_GNU_SOURCE","-static","-O2","-Wall","-Wextra","-Werror",
                    "-o",out/"lab-start",unit],check=True)
    manifest = out/"observer.list"
    manifest.write_text(f"file /lab-start {out}/lab-start 0755 0 0\n")
    cpio = subprocess.check_output([OUT/"kernel-build/usr/gen_init_cpio","-t","0",manifest])
    # Append only the lab observer. PID1 execs the original /init from the first archive.
    path=out/"observed-initrd.gz"
    path.write_bytes((OUT/"initrd.gz").read_bytes()+gzip.compress(cpio,mtime=0))
    return path


def capture_ring(qmp, path):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(5)
        client.connect(qmp)
        with client.makefile("rwb") as stream:
            assert "QMP" in json.loads(stream.readline())
            def command(name, **args):
                stream.write(json.dumps(dict(execute=name, arguments=args)).encode()+b"\n")
                stream.flush()
                while True:
                    reply=json.loads(stream.readline())
                    if "event" not in reply:
                        assert "return" in reply, reply
                        return
            command("qmp_capabilities")
            command("stop")
            command("pmemsave",val=vm.BASE-vm.GUARD,size=vm.LENGTH+2*vm.GUARD,filename=str(path))


def observe(case):
    idle = case == "idle-acm"
    anchor = idle or case in ("both","log-only")
    usb = idle or case in ("both","acm-only")
    out=EXP/("usb-"+case)
    out.mkdir()
    dt=fixture(out,anchor)
    rd=ramfs(out)
    obj=EXP/"usb-model-kernel" if usb else OUT/"kernel-build"
    seed=REFERENCE/"seed.ram"
    cmd=vm.qemu()+["-serial","stdio","-kernel",obj/"arch/arm64/boot/Image","-dtb",dt,"-initrd",rd,
        "-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
        "-device",f"loader,file={seed},addr={vm.BASE-vm.GUARD:#x},force-raw=on"]
    with tempfile.TemporaryDirectory() as tmp:
        qmp = tmp + "/monitor"
        gdb = tmp + "/debugger"
        if idle:
            cmd += ["-S","-gdb",f"unix:{gdb},server=on,wait=off"]
        raw = run_guest(cmd + ["-qmp", "unix:"+qmp+",server=on,wait=off"], out, qmp, gdb, obj, idle)
    return check_guest(out, raw, anchor, usb, idle)


def run_guest(cmd, out, qmp, gdb, obj, idle):
    with subprocess.Popen(cmd,env=vm.ENV,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as guest:
        raw=b""
        try:
            if idle:
                end = time.monotonic()+5
                while not os.path.exists(gdb) and time.monotonic()<end:
                    time.sleep(.02)
                address = first_trigger(obj)
                script = out/"idle.gdb"
                script.write_text(f"target remote {gdb}\nhbreak *{address:#x}\ncontinue\n"
                                  f"python assert int(gdb.parse_and_eval('$pc')) % (1<<64) == {address}\n"
                                  "set $pc=$pc+4\ndetach\n")
                with (out/"gdb.log").open("wb") as log:
                    subprocess.run([vm.GDB,"-nx","-q","-batch","-x",script],stdout=log,stderr=log,check=True,timeout=35)
            with selectors.DefaultSelector() as sel:
                sel.register(guest.stdout,selectors.EVENT_READ)
                end=time.monotonic()+55
                while time.monotonic()<end and sel.select(max(0,end-time.monotonic())):
                    chunk=os.read(guest.stdout.fileno(),8192)
                    if not chunk:break
                    raw+=chunk
                    if re.search(rb"(?m)^H0_END [^\n]+\n",raw):break
            capture_ring(qmp, out/"observed.ram")
        finally:
            guest.terminate()
            (out/"console.log").write_bytes(raw)
    return raw


def check_guest(out, raw, anchor, usb, idle):
    nonce=json.loads((OUT/"stage.json").read_bytes())["nonce"]
    assert b" stage=INIT_ENTERED" in raw
    ring = (out/"observed.ram").read_bytes()
    seed = (REFERENCE/"seed.ram").read_bytes()
    assert anchor or ring == seed
    returned = return_snapshot(vm.stock_snapshot(ring[vm.GUARD:-vm.GUARD]),nonce)
    assert len(returned["windows"]) == int(anchor)
    rows = [row for window in returned["windows"] for row in window]
    expected = dict(gpio19_return=not idle, gpio24_before=not idle, gpio24_return=not idle,
                    wait_completed=not idle, outer_return=not idle)
    assert not anchor or expected in rows
    (out/"returned.json").write_text(json.dumps(returned,indent=2)+"\n")
    if not usb:
        assert b"H0_END no_tty" in raw and b"H0_PAYLOAD " not in raw
        return None
    attrs=dict(re.findall(r"^H0_ATTR (\w+)=(.*)$",raw.decode(errors="replace").replace("\r",""),re.M))
    assert tuple(attrs[k] for k in ("idVendor","idProduct","product","tty_driver",
           "bInterfaceClass","bInterfaceSubClass","bInterfaceProtocol","bInterfaceNumber")) == (
           "1d6b","0104","S20+ y2q mainline witness","cdc_acm","02","02","00","00")
    matched,=re.findall(rb"(?m)^H0_PAYLOAD ([a-f0-9]+)\r?$",raw)
    data=bytes.fromhex(matched.decode())
    assert f"\nS20PLUS_Y2Q_MAINLINE_V1 id={nonce} pid=1 stage=ACM_READY\n".encode() in data
    facts=acm(data,attrs["serial"],nonce)
    assert facts == expected
    assert not anchor or facts in rows
    (out/"received.bin").write_bytes(data)
    return facts


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",choices=("both","log-only","acm-only","neither","idle-acm"))
    case=parser.parse_args().case
    facts=observe(case)
    print(json.dumps({"case":case,"acm":facts}))
