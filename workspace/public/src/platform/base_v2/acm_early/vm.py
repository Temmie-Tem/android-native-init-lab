"""Diskless dummy_udc and the retained public 300 s BV21 binding trial."""
import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

from build_early import (HERE, OUT, acm, compile_arm, compile_init, only, pin,
                         observer_notes, prepare, publish, read, require, sha, sk)
import station_soak_vm as lab
import bv21

LAB = sk.OUT/"s22plus-bv2-acm-12h-board/qualification"
VM = LAB/"short01"
HARNESS = LAB/"binding01/station_lab.py"


def edit(path, *changes):
    code = path.read_text()
    for old, new in changes:
        code = only(code, old, new)
    path.write_text(code)


def fixture(folder, mode):
    ref = VM/"build-sk02.json"
    require(sha(ref) == "ad5e559ea45719e10769bdd64174f42ad757ec62f38b32f03581a4d58a8b07d5",
            "short fixture")
    info = read(ref)
    acm.kernel()
    require(info["vm"] and info["credentials"] == "PUBLIC_VM" and info["duration"] == 300
            and info["archive"] == sha(VM/"init.cpio.gz") and info["kernel"] == sha(acm.IMAGE),
            "VM identity")
    prepare(VM, info["generated"], folder)
    shutil.copyfile(HERE/"fixture.inc", folder/"fixture.inc")
    shutil.copyfile(acm.HERE/"proof.c", folder/"proof.c")
    # Report only *received* bytes on PL011, after forwarding to virtio.
    edit(folder/"proof.c", ("poll(p, 2, 35000)", "poll(p, 2, -1)"),
         ("            pos += sent;\n        }", r'''            pos += sent;
        }
        static char stream[262144];
        static size_t used;
        CHECK(used + n < sizeof stream);
        memcpy(stream+used,bytes,n);
        used+=n;
        static int kernel, failure;
        if (!kernel && memmem(stream,used,"Booting Linux",13)) {
            kernel=1; dprintf(2,"RX kernel\n");
        }
        if (!failure && memmem(stream,used,"exec-errno=2\n",13)) {
            failure=1; dprintf(2,"RX exec-errno=2\n");
        }'''))
    if mode == "missing":
        # The fatal exec note ends this relay's capture. It has already
        # forwarded the entire chunk. Do not race virtio shutdown on the
        # next write. PL011 independently records the guardian and return.
        marker = r'dprintf(2,"RX exec-errno=2\n");'
        edit(folder/"proof.c", (marker, marker+" _exit(0);"))
    compile_arm(folder, "proof", ["-static", folder/"proof.c"])
    board = folder/"board.inc"
    edit(board, ('"a600000.usb"', '"dummy_udc.0"'),
         ('    if((e=put("UDC",udc)))return e;', '''    if((e=put("UDC",udc)))return e;
    check_link("bound",0);'''))
    edit(folder/"fixture.inc", ('#include "board.inc"',
         'static void check_link(const char *, int);\n#include "board.inc"'))
    # Leave both the real NCM device and the BV21 SLIRP stand-in down.
    # Only after checking the actual configured device, hand the usb0 name
    # to virtio so the retained station/TLS/service harness can reach it.
    init = folder/"init.c"
    init.write_text(observer_notes(folder, init.read_text()))
    setup = re.search(r'char b\[\]=\{([0-9,]+)\}', init.read_text())[1]
    script = bytes(map(int, setup.split(','))).decode()
    script = only(script[:script.index('"$b" ifconfig usb0')], "name usb0", "name peer0")
    edit(init, (setup, ','.join(map(str, script.encode()))),
         ('#include "board.inc"', '#include "fixture.inc"'),
         ('    if(!early_console()', '    vm_start();\n    if(!early_console()'),
         ('    acm_note("guardian",1);', '    vm_report();\n    acm_note("guardian",1);'),
         ('static int observe(void)\n{', 'static int observe(void)\n{\n    check_link("observer",0);'),
         ('    if(network("usb0"))return 9;', '''    check_link("allowed",0);
    if(network("usb0"))return 9;
    check_link("configured",1);
    child("/handoff",NULL);
    if(network("usb0"))return 9;'''))
    edit(folder/"route.inc", ('    int s=witness_socket();\n    struct pollfd',
         '    check_link("challenge",0);\n    int s=witness_socket();\n    struct pollfd'))
    edit(folder/"board_guard.inc", ('    reboot(RB_POWER_OFF);',
         '''    dprintf(2,"VM guardian Download request\\n");
    if(!active)check_link("return",0);
    reboot(RB_POWER_OFF);'''))
    command = compile_init(folder, 300, ["-DSTATION_VM", "-DBACKUP_VM", "-DCANARY_H0_VM"])
    ram = sk.unpack((VM/"init.cpio.gz").read_bytes())
    ram["init"] = ((folder/"init").read_bytes(), *ram["init"][1:])
    if mode == "missing":
        del ram["lib/ld-linux-aarch64.so.1"]
    ram["handoff"] = (b"""#!/network/busybox sh
set -eu
b=/network/busybox
$b ip addr flush dev usb0
$b ip link set usb0 down
$b ip link set usb0 name dummy0
$b ip link set peer0 name usb0
""", 0o100500, 0, 0, 0)
    for path in (acm.KERNEL/"drivers/usb/gadget/udc/dummy_hcd.ko",
                 acm.KERNEL/"drivers/usb/class/cdc-acm.ko", folder/"proof"):
        ram[path.name] = (path.read_bytes(), 0o100500, 0, 0, 0)
    if mode == "normal":
        shutil.copytree(VM/"keys", folder/"keys")
    (folder/"init.cpio.gz").write_bytes(sk.archive(ram))
    publish(folder/"build-sk02.json", dict(vm=True, authority=False, device_actions=0,
            duration=300, mode=mode, kernel=info["kernel"], archive=sha(folder/"init.cpio.gz"),
            command=command, donor=pin(ref), sources=[pin(p) for p in
            (HERE/"build_early.py", HERE/"vm.py", HERE/"fixture.inc", HERE/"diagnostic.inc", HERE/"early.inc", acm.HERE/"proof.c")]))


def run(src, mode):
    require(os.environ["OUTER_NET"] != os.readlink("/proc/self/ns/net") and
            {n for _,n in socket.if_nameindex()} == {"lo"}, "isolated loopback only")
    require(sha(HARNESS) == "8fb53a386f5977d811a61fcae755bb8916b5632fd6572f397828573ede64d31a",
            "binding harness")
    lab.build.PERF_KERNEL, lab.build.PERF_SHA = acm.IMAGE, sha(acm.IMAGE)
    args = ["-device","virtio-serial-device","-chardev","file,id=usbconsole,path="+str(src/"acm.log"),
            "-device","virtserialport,chardev=usbconsole,name=printk"]
    program = only(HARNESS.read_text(), '    cmd += ["-object",', '    cmd += extra\n    cmd += ["-object",')
    program = only(program, 'study="BV2-12H"', 'study="BV2-30M"')
    path = src/"station_lab.py"
    path.write_text(program)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        scope = dict(vars(lab), __file__=str(path), extra=args, bv21=bv21, udp=udp,
                     raw_frame=lambda d: bytes.fromhex(read(d/"vm-frame.json")["raw"]))
        exec(compile(program, str(path), "exec"), scope)
        scope["HOME"] = src
        if mode == "normal":
            udp.bind(("127.0.0.1",lab.sta.station.LAN_PORT))
            scope["run"](src)
            verified, = src.glob("trial-*/verified.json")
            return verified.parent/"console.log"
        ports = [scope["listen_port"]() for _ in range(4)]
        cmd, _, _ = scope["command"](src,src/"lan.pcap",ports)
        console = src/"console.log"
        with console.open("xb") as log:
            subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                env=dict(LD_LIBRARY_PATH=str(lab.sta.vm.QROOT/"usr/lib/x86_64-linux-gnu"), LANG="C"),
                timeout=55, check=True)
        return console


if __name__ == "__main__":
    os.umask(0o077)
    mode, name = sys.argv[1:]
    require(mode in ("normal", "missing", "deny") and re.fullmatch("[a-z0-9-]+", name), "trial")
    folder = OUT/name
    fixture(folder, mode)
    print(run(folder, mode), flush=True)
