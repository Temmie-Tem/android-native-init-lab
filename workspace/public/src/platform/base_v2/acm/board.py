"""Offline ACM overlay of revision 167's WLAN-first BV21, with inert identities."""
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build_l1 import (ROOT, SRC, SK, DTB, RETAINED, compile_arm, only, pin, publish,
                      read, require, root_interpreter, sha, sk)
import s22plus_bv2_layout_v1 as layout

OUT = ROOT/"workspace/private/outputs/acm"
DONOR = RETAINED/"activation/board02/board"
KERNEL = OUT/"kernel"
IMAGE = KERNEL/"arch/arm64/boot/Image"
BOARD = OUT/"board-r167"


def gadget(code):
    # Optional until linked. Exactly one UDC bind, even on composite failure.
    link = '    if(symlink("functions/ncm.usb0","configs/c.1/ncm.usb0"))return errno;'
    return only(code, link, link + r"""
    char value[4];size_t len;
    if(mkdir("functions/acm.console",0700) ||
       read_small("functions/acm.console/port_num",value,sizeof(value),&len) ||
       len!=2 || memcmp(value,"0\n",2) ||
       read_small("functions/acm.console/console",value,sizeof(value),&len) ||
       len!=2 || memcmp(value,"1\n",2) ||
       symlink("functions/acm.console","configs/c.1/acm.console"))
        acm_note("acm-unavailable",1);""")


def messages(code):
    code = only(code, '#include "board.inc"', '#include "boot.inc"\n#include "board.inc"')
    code = only(code, 'execl(bin,bin,arg,NULL);_exit(82);',
                'execl(bin,bin,arg,NULL);acm_note("exec-errno",errno);_exit(82);')
    code = only(code, '    int ready[2];', '    acm_note("guardian",1);\n    int ready[2];')
    code = only(code, '    pid_t work=fork();', '    acm_note("usb-peer",1);\n    pid_t work=fork();')
    code = only(code, '    while(child_pid>0', '    int announced=0;\n    while(child_pid>0')
    code = only(code, '        pid_t p=waitpid(child_pid,', '''        if(!announced && life->epoch){announced=1;acm_note("service",1);}
        pid_t p=waitpid(child_pid,''')
    return only(code, '    dprintf(2,"SOAK PID1 status=', '    acm_note("status",status);\n    dprintf(2,"SOAK PID1 status=')


def donor():
    receipt = DONOR/"build-sk02.json"
    require(sha(receipt) == "776ed5db888e7634acfd534cbe5834cd231721f93484c8f4b3442443fcc4b304",
            "duration donor identity")
    data = read(receipt)
    require(data["credentials"] == "INERT_BOARD" and data["duration"] == 43200 and
            data["wire"] == "BV21" and not data["vm"] and sha(DTB) == data["dtb"] and
            sha(DONOR/"init.cpio.gz") == data["archive"] and
            sha(DONOR/"transport") == data["transport"], "inert L1 inputs")
    for name, digest in data["generated"].items():
        require(sha(DONOR/name) == digest, "changed input " + name)
    return data


def kernel():
    hashes = OUT/"kernel.sha256"
    require(sha(hashes) == "96cc86f7805b2f5b317ee7e8cc6f3bc50959cab0c44c6212593feca08ea61240",
            "ACM kernel set")
    for line in hashes.read_text().splitlines():
        digest, name = line.split()
        require(sha(KERNEL/name) == digest, "kernel drift " + name)
    return pin(hashes)


def archive():
    ram = sk.unpack((DONOR/"init.cpio.gz").read_bytes())
    require(ram["transport"][0] == (DONOR/"transport").read_bytes(), "relay drift")
    root_interpreter(ram)
    ram["init"] = ((BOARD/"init").read_bytes(), *ram["init"][1:])
    return sk.archive(ram)


def build():
    import provision as bv
    data = donor()
    inputs = kernel()
    BOARD.mkdir(mode=0o700)
    for name in data["generated"]:
        shutil.copyfile(DONOR/name, BOARD/name)
    bv.render(BOARD, False, 1)  # Source overlay only. Never provision.
    shutil.copyfile(HERE/"boot.inc", BOARD/"boot.inc")
    for name, edit in (("board.inc", gadget), ("init.c", messages)):
        path = BOARD/name
        path.write_text(edit(path.read_text()))
    args = ["-static", "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
            "-Wno-unused-function", "-Wno-misleading-indentation", "-I", SRC/"native-init",
            "-I", SK, "-I", SRC/"mainline/s22plus_soak_h0", "-DSOAK_DURATION=43200",
            BOARD/"init.c", BOARD/"meter.c"]
    command = compile_arm(BOARD, "init", args)
    raw = archive()
    (BOARD/"init.cpio.gz").write_bytes(raw)
    audit = layout.Layout(layout.decode(raw)).audit()
    print(audit)
    files = [HERE/"board.py", HERE/"boot.inc", HERE.parent/"build_l1.py", Path(bv.__file__),
             Path(layout.__file__), *(HERE.parent/k for k in bv.OVERLAY)]
    publish(BOARD/"result.json", dict(donor=pin(DONOR/"build-sk02.json"), command=command,
            generated=[pin(BOARD/k) for k in (*data["generated"], *bv.OVERLAY, "boot.inc")],
            init=pin(BOARD/"init"), archive=sha(BOARD/"init.cpio.gz"), layout=audit,
            sources=[pin(path) for path in files], kernel=inputs, credentials="INERT_BOARD",
            authority=False, device_actions=0))


if __name__ == "__main__":
    os.umask(0o077)
    require(OUT.resolve() == OUT, "private output")
    build()
