"""Exercise the packaged S20+ PID 1 with virtual ACM and a media-free PCI UFS HCI."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import shutil
import tempfile

from build_ufs_link_h0 import EXP, OUT, SRC
import verify_acm_nonce_h0 as usb
import ufs_link_wire as wire


# Each key names the expected first register. Cells are in UFSHCI inspection order.
BUSY_CASES = {
    "busy-ie": ("IE", [0x80000001, 0, 0, 0, 0]),
    "busy-transfer-doorbell": ("UTRLDBR", [0, 0xfedcba98, 0, 0, 0]),
    "busy-task-doorbell": ("UTMRLDBR", [0, 0, 0x80000000, 0, 0]),
    "busy-transfer-run": ("UTRLRSR", [0, 0, 0, 1, 0]),
    "busy-task-run": ("UTMRLRSR", [0, 0, 0, 0, 0xffffffff]),
    "busy-multiple": ("UTMRLDBR", [0, 0, 0x12345678, 0xffffffff, 1]),
    "busy-all": ("IE", [1, 2, 4, 8, 16]),
}


def model(busy_report=False, run_sample=False, h8_window=False, local_get=False, nop=False, nop_swap=False, nop_owned=False, owned_board=False):
    src = OUT/"linux-6.18"
    obj = EXP/"usb-model-kernel"
    obj.mkdir(exist_ok=True)
    (obj/".config").write_bytes((OUT/"kernel-build/.config").read_bytes())
    config = [src/"scripts/config","--file",obj/".config"]
    for option in ("USB","USB_ACM","USB_DUMMY_HCD","PCI","PCI_HOST_GENERIC"):
        config.extend(["-e", option])
    subprocess.run(config,check=True)
    udc = src/"drivers/usb/gadget/udc/core.c"
    before = "kobject_name(&gadget->dev.parent->kobj));"
    text = udc.read_text()
    assert text.count(before)==1
    (EXP/"udc-fixture.c").write_text(text.replace(before,
        '!strcmp(kobject_name(&gadget->dev.parent->kobj), "dummy_udc.0") ? "a600000.usb" : '+before))
    backend = src/"kernel/y2q-ufs.h"
    text = backend.read_text()
    marker = "static void y2q_board_attempt(void)"
    check = '\tif (!of_machine_is_compatible("samsung,y2q"))'
    vm_backend = (SRC/"vm-pci.h").read_text()
    if owned_board:
        assert "y2q_board_nop(dev, base)" in text and ".shutdown = y2q_owned_shutdown" in text
        assert (src/"kernel/y2q-link.h").read_text().endswith((SRC/"nop-owned.h").read_text())
        inc = '#include "y2q-link.h"'
        assert text.count(inc) == 1
        text = text.replace(inc, (SRC/"vm-nop-owned-fault.h").read_text() + "\n" + inc)
        vm_backend = (SRC/"vm-nop-owned.h").read_text()
    elif nop_owned:
        assert (src/"kernel/y2q-link.h").read_bytes() == (SRC/"nop.h").read_bytes()
        vm_backend = "\n".join((SRC/name).read_text() for name in
                               ("nop-list.h", "vm-nop-owned-fault.h", "nop-owned.h", "vm-nop-owned.h"))
    elif nop_swap:
        assert (src/"kernel/y2q-link.h").read_bytes() == (SRC/"nop.h").read_bytes()
        vm_backend = "\n".join((SRC/name).read_text() for name in ("nop-list.h", "nop-swap.h", "vm-nop-swap.h"))
    elif nop:
        assert (src/"kernel/y2q-link.h").read_bytes() == (SRC/"nop.h").read_bytes()
        assert "y2q_nop_once(base, NULL, &y2q_report)" in text
        vm_backend = (SRC/"vm-nop.h").read_text()
    elif local_get:
        assert (src/"kernel/y2q-link.h").read_bytes() == (SRC/"local-get.h").read_bytes()
        assert "y2q_get_format(buf, &y2q_report)" in text
        vm_backend = (SRC/"vm-get-backend.h").read_text()
    elif run_sample or h8_window:
        name = "h8-window" if h8_window else "run-sample"
        assert (src/"kernel/y2q-link.h").read_bytes() == (SRC/(name+".h")).read_bytes()
        assert "y2q_sample_run(base, y2q_read, &y2q_report)" in text and "writel(" not in text
        vm_backend = (SRC/("vm-"+name+".h")).read_text()
    elif busy_report:
        from build_ufs_busy_h0 import apply_busy_report
        with tempfile.TemporaryDirectory() as tmp:
            kernel = Path(tmp)/"kernel"
            kernel.mkdir()
            shutil.copyfile(SRC/"kernel.h", kernel/"y2q-ufs.h")
            shutil.copyfile(SRC/"link.h", kernel/"y2q-link.h")
            apply_busy_report(kernel.parent)
            assert text == (kernel/"y2q-ufs.h").read_text()
            assert (src/"kernel/y2q-link.h").read_bytes() == (kernel/"y2q-link.h").read_bytes()
        read = "return y2q_read(ctx, reg);"
        assert vm_backend.count(read) == 1
        vm_backend = vm_backend.replace(read, "return y2q_vm_busy_read(ctx, reg);")
        vm_backend = (SRC/"vm-busy.h").read_text() + "\n" + vm_backend
    else:
        assert text == (SRC/"kernel.h").read_text()
    assert text.count(marker)==text.count(check)==1
    text = text.replace(marker,vm_backend+"\n"+marker)
    text = text.replace(check,'\tif (of_machine_is_compatible("lab,y2q-pci-model")) {\n'
                        '\t\ty2q_vm_attempt();\n\t\treturn;\n\t}\n'+check)
    (EXP/"vm-kernel.h").write_text(text)
    subprocess.run(["bwrap","--ro-bind","/","/","--dev","/dev","--proc","/proc","--tmpfs","/tmp",
        "--unshare-net","--bind",EXP,EXP,"--ro-bind",EXP/"udc-fixture.c",udc,
        "--ro-bind",EXP/"vm-kernel.h",backend,"--","make","-s","-C",src,f"O={obj}",
        "ARCH=arm64","CROSS_COMPILE=aarch64-linux-gnu-","-j14","olddefconfig","Image"],check=True)


def run(case, out, sample_case=None, *, sample_offsets=None, local_get=False, nop_mode=None, swap_input=None, owned=False):
    out.mkdir(parents=True,exist_ok=False)
    usb.EXP = swap_input or EXP
    rd, serial = usb.test_ramdisk(out)
    dt = usb.fixture(out, anchor=True)
    if case == "board-power":
        # Exercise the real platform driver's probe and domain gate on virt.
        # The synthetic controller has no power domain and is never mapped.
        bus = "/soc@0"
        node = bus+"/ufshc@1d84000"
        for args in (("-c",bus),("-ts",bus,"compatible","simple-bus"),
                     ("-ti",bus,"#address-cells","2"),("-ti",bus,"#size-cells","2"),
                     (bus,"ranges"),("-c",node),("-ts",node,"compatible","samsung,y2q-ufs-link-trial"),
                     ("-tx",node,"reg","0","1d84000","0","3000")):
            subprocess.run(["fdtput",*args[:1],dt,*args[1:]] if args[0].startswith("-")
                           else ["fdtput",dt,*args],check=True)
    else:
        compat = ["samsung,y2q","linux,dummy-virt","lab,y2q-pci-model"]
        if case=="uic-fault":
            compat.append("lab,y2q-uic-fault")
        subprocess.run(["fdtput","-ts",dt,"/","compatible",*compat],check=True)
    busy = BUSY_CASES.get(case)
    if busy:
        subprocess.run(["fdtput", "-tx", dt, "/", "lab,y2q-busy-samples",
                        *(format(value, "x") for value in busy[1])], check=True)
    if sample_case and sample_case[0] is not None:
        subprocess.run(["fdtput", "-tx", dt, "/", "lab,y2q-local-get" if local_get else "lab,y2q-run-samples",
                        *(format(value, "x") for value in sample_case[0])], check=True)
    if nop_mode is not None:
        subprocess.run(["fdtput", "-ti", dt, "/", "lab,y2q-nop", str(nop_mode)], check=True)
    cmd = usb.vm.qemu()+["-serial","stdio","-kernel",EXP/"usb-model-kernel/arch/arm64/boot/Image",
        "-dtb",dt,"-initrd",rd,"-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
        "-device",f"loader,file={usb.REFERENCE/'seed.ram'},addr={usb.vm.BASE-usb.vm.GUARD:#x},force-raw=on"]
    if sample_case or busy or case in ("link","wrong-build","uic-fault"):
        cmd += ["-device","ufs,id=y2qufs,addr=02.0,serial=y2q-h0"]
    trace_events = ["ufs_process_uiccmd","ufs_process_db","ufs_process_req","ufs_exec_scsi_cmd",
                    "ufs_exec_query_cmd","ufs_exec_nop_cmd"]
    if swap_input:
        trace_events.append("ufs_mmio_write")
    if owned:
        trace_events.append("ufs_mmio_read")
    for event in trace_events:
        cmd += ["-trace","enable="+event]
    trace = out/"qemu.stderr"
    with trace.open("wb") as stderr, subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=stderr,env=usb.vm.ENV) as guest:
        cap = usb.Capture(guest)
        try:
            cap.wait(lambda: usb.acm(bytes(cap.rx),serial,serial[4:]) is not None,25)
            assert b"H0_ATTR speed=480" in cap.log and b"H0_ATTR serial="+serial.encode() in cap.log
            nonce, req = wire.request(serial)
            if case == "wrong-build":
                req = req.replace(serial[4:].encode(),b"x"*32,1)
            (out/"request.bin").write_bytes(req)
            cap.send(req[:18]);cap.send(req[18:-1])
            assert b"Y2Q7 R" not in cap.rx
            cap.send(req[-1:])
            state = None
            if case == "wrong-build":
                cap.wait(lambda:b"stage=REQUEST_INVALID" in cap.log,4)
            else:
                frame = rb"\nY2Q7 R [^\n]+\n"
                cap.wait(lambda:re.search(frame,cap.rx) is not None,8)
                reply, = re.findall(frame,cap.rx)
                state = wire.response(reply,serial,nonce)
                if sample_case:
                    assert state == sample_case[1], state
                elif busy:
                    assert state == dict(state="busy", sent=0, before=0, interrupt=0, code=0, after=0,
                                         busy_register=busy[0], busy_value=next(v for v in busy[1] if v)), state
                else:
                    assert state["state"] == {"link":"linked", "absent":"no-controller", "board-power":"power",
                                              "uic-fault":"linked-with-uic-error"}[case], state
                (out/"reply.bin").write_bytes(reply)
            cap.wait(lambda:b"stage=REPLY_COMPLETE" in cap.log or b"stage=REQUEST_INVALID" in cap.log,4)
            _,again=wire.request(serial)
            cap.send(again)
            try:
                cap.wait(lambda:cap.rx.count(b"Y2Q7 R ") > int(state is not None),1.2)
            except TimeoutError:
                pass
            assert cap.rx.count(b"Y2Q7 R ") == int(state is not None)
        finally:
            guest.terminate()
            guest.wait(timeout=5)
            (out/"console.log").write_bytes(cap.log)
            (out/"acm-rx.bin").write_bytes(cap.rx)
    if sample_case and not local_get and nop_mode is None:
        reads = [int(v, 16) for v in re.findall(rb"Y2Q_SAMPLE_READ ([0-9a-f]+)", cap.log)]
        offsets = sample_offsets or [0x34, 0x24, 0x58, 0x78, 0x60, 0x80, 0x30, 0x20]
        assert reads == offsets[:sample_case[2]], reads
    events = [s for s in trace.read_text().splitlines() if s.startswith("ufs_")]
    if swap_input:
        wire.check_writes(case, events)
        events = [line for line in events if not line.startswith(("ufs_mmio_write ", "ufs_mmio_read "))]
    command = "ufs_process_uiccmd uiccmd 0x16, ucmdarg1 0x0, ucmdarg2 0x0, ucmdarg3 0x0"
    expected_events = [command] if case in ("link","uic-fault") else []
    if local_get and case == "native-get":
        expected_events = ["ufs_process_uiccmd uiccmd 0x1, ucmdarg1 0x410000, ucmdarg2 0x0, ucmdarg3 0x0"]
    if nop_mode is not None and case not in ("absent", "board-power", "wrong-build"):
        expected_events = [command]  # The emulated previous owner started the link.
        if case in ("owned", "swapped", "nop-stop", "late-stop", "hce-stuck"):
            expected_events += [name+" UTRLDBR slot 0" for name in
                                ("ufs_process_db", "ufs_process_req", "ufs_exec_nop_cmd")]
        if owned:
            wire.check_terminal(case, cap.log)
        elif swap_input:
            run = int(case != "stopped")
            before = re.search(rb"Y2Q_SWAP_BEGIN run=(\w+) hce=1 hcs=(\w+) is=(\w+) cnr=(\w+)", cap.log)
            after = re.search(rb"Y2Q_SWAP_END run=(\w+) hce=1 hcs=(\w+) is=(\w+) cnr=(\w+) db=0 original=1 intact=1", cap.log)
            assert before and after
            assert before.groups()[:3] == after.groups()[:3] == (str(run).encode(), b"f", b"400")
            assert before[4] == b"0" and after[4] == (b"1" if case == "swapped" else b"0")
        else:
            end_state = f"Y2Q_NOP_END run={int(nop_mode != 3)} doorbell=0 hce=1".encode()
            assert end_state in cap.log
    assert events == expected_events, events
    result=dict(case=case,state=state,trace=events,media_commands=0)
    (out/"result.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("case",choices=("model","link","absent","wrong-build","board-power","uic-fault",*BUSY_CASES))
    p.add_argument("--output",type=Path)
    p.add_argument("--busy-report", action="store_true", help="use the first-busy-register candidate")
    args=p.parse_args()
    if args.busy_report:
        from build_ufs_busy_h0 import EXP, OUT
        import ufs_busy_wire as wire
    elif args.case in BUSY_CASES:
        p.error("busy register fixtures require --busy-report")
    if args.case=="model":
        model(args.busy_report)
    else:
        run(args.case, args.output or EXP/("vm-"+args.case))
