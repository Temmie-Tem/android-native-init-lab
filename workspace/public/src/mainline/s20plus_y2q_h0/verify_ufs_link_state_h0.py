"""H0 only: observe the retained registers or query a simulated local UniPro mailbox over virtual ACM."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

import build_ufs_run_sample_h0 as previous
import verify_acm_nonce_h0 as usb
from acm_nonce_h0 import build_id
from ufs_link_wire import request

EXP = previous.EXP.with_name("s20plus-y2q-ufs-link-state-h0-20261202")
HEADER = Path(__file__).parent / "ufs-link/vm-local-mib.h"
ATTRIBUTES = (0x41, 0x1571, 0x1568, 0x1583, 0x1560, 0x1580, 0x41)
FIELDS = ("tx0_fsm_before", "pa_pwrmode", "tx_gear", "rx_gear",
          "active_tx_lanes", "active_rx_lanes", "tx0_fsm_after")
RUN_SAMPLE = (1, 0x10f, 0x400, 0)
H8 = (1, 0x11, 1, 1, 2, 2, 1)
OTHER = (4, 0x11, 4, 3, 1, 2, 4)


def model():
    src = previous.OUT / "linux-6.18"
    obj = EXP / "model"
    obj.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(previous.EXP / "usb-model-kernel/.config", obj / ".config")
    base = (previous.EXP / "vm-kernel.h").read_text()
    first = base.index("struct y2q_vm_samples {")
    last = base.index("static void y2q_board_attempt", first)
    source = base[:first] + HEADER.read_text() + "\n" + base[last:]
    old = "n = y2q_format_sample(buf, &y2q_report);"
    assert source.count(old) == 1
    overlay = EXP / "vm-mib-kernel.h"
    overlay.write_text(source.replace(old, 'n = mib_line[0] ? sysfs_emit(buf, "%s", mib_line) : y2q_format_sample(buf, &y2q_report);'))
    subprocess.run(["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
                    "--unshare-net", "--bind", EXP, EXP, "--ro-bind", previous.EXP / "udc-fixture.c",
                    src / "drivers/usb/gadget/udc/core.c", "--ro-bind", overlay, src / "kernel/y2q-ufs.h",
                    "--", "make", "-s", "-C", src, f"O={obj}", "ARCH=arm64", "CROSS_COMPILE=aarch64-linux-gnu-",
                    "-j14", "olddefconfig", "Image"], check=True)


# Local mailbox reply words, injected fault, AHIT, initial IS, second passive epoch, expected result.
CASES = {
    "passive-h8": (H8, 0, 0, 0x400, RUN_SAMPLE, "p"),
    "passive-other": (OTHER, 0, 0, 0x400, RUN_SAMPLE, "p"),
    "enter-indication": (H8, 0, 0x64, 0x400, (1, 0x10f, 0x440, 0x64), "p"),
    "both-indications": (OTHER, 0, 0x64, 0x400, (1, 0x10f, 0x460, 0x64), "p"),
    "guard-changed": (OTHER, 0, 0, 0x400, (0, 8, 0, 0), "p"),
    "local-h8": (H8, 0, 0, 0x400, None, "mib"),
    "local-asymmetric": (OTHER, 0, 0, 0x400, None, "mib"),
    "local-transition": (H8[:-1] + (4,), 0, 0, 0x400, None, "mib"),
    "sticky-completion": (OTHER, 1, 0, 0x400, None, ("baseline", 0)),
    "new-timeout": (OTHER, 2, 0, 0x400, None, ("completion", 1)),
    "unsupported": (OTHER, 3, 0, 0x400, None, ("result", 1)),
    "uic-error": (OTHER, 4, 0, 0x400, None, ("completion", 1)),
    "external-run-change": (OTHER, 5, 0, 0x400, None, ("result", 1)),
    "auto-h8-enabled": (OTHER, 0, 0x64, 0x400, None, ("guard", 0)),
    "prior-error": (OTHER, 0, 0, 0x404, None, ("baseline", 0)),
}


def decode(frame, serial, nonce):
    prefix = b"\nY2Q7 R " + build_id(serial) + b" " + nonce + b" "
    if not re.fullmatch(rb"[0-9a-f]{32}", nonce) or not frame.startswith(prefix):
        raise ValueError("unbound reply")
    body = frame[len(prefix):]
    for key, count in ((b"p 0", 8), (b"mib 7", 7)):
        if re.fullmatch(key + rb"( [0-9a-f]{8}){" + str(count).encode() + rb"}\n", body):
            values = [int(word, 16) for word in body.split()[2:]]
            if key == b"p 0":
                return dict(kind="p", before=values[:4], after=values[4:], uic_commands=0)
            return dict(kind="mib", uic_commands=7, **dict(zip(FIELDS, values)))
    stop = re.fullmatch(rb"skip (baseline|guard|completion|result) ([0-7])\n", body)
    if stop:
        reason, issued = stop[1].decode(), int(stop[2])
        if issued in (range(7) if reason in ("guard", "baseline") else range(1, 8)):
            return dict(kind="skip", reason=reason, uic_commands=issued)
    raise ValueError("malformed model report")


def verify(case):
    values, fault, ahit, initial_is, second, expected = CASES[case]
    out = EXP / case
    out.mkdir()
    usb.EXP = previous.EXP
    rd, serial = usb.test_ramdisk(out)
    dt = usb.fixture(out, anchor=True)
    subprocess.run(["fdtput", "-ts", dt, "/", "compatible", "samsung,y2q", "linux,dummy-virt",
                    "lab,y2q-pci-model"], check=True)
    for name, cells in (("lab,y2q-mib", (*values, fault, ahit, initial_is)), ("lab,y2q-passive-window", second)):
        if cells is not None:
            subprocess.run(["fdtput", "-tx", dt, "/", name, *(f"{cell:x}" for cell in cells)], check=True)
    cmd = usb.vm.qemu() + ["-serial", "stdio", "-kernel", EXP/"model/arch/arm64/boot/Image", "-dtb", dt,
            "-initrd", rd, "-append", "console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
            "-device", f"loader,file={usb.REFERENCE/'seed.ram'},addr={usb.vm.BASE-usb.vm.GUARD:#x},force-raw=on",
            "-device", "ufs,id=h0,addr=02.0,serial=h0"]
    for event in ("ufs_process_uiccmd", "ufs_process_db", "ufs_process_req", "ufs_exec_scsi_cmd",
                  "ufs_exec_query_cmd", "ufs_exec_nop_cmd"):
        cmd.extend(["-trace", "enable="+event])
    nonce, req = request(serial)
    with (out/"qemu.stderr").open("wb") as err, subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                                 stderr=err, env=usb.vm.ENV) as guest:
        cap = usb.Capture(guest)
        try:
            cap.wait(lambda: usb.acm(bytes(cap.rx),serial,serial[4:]) is not None, 25)
            assert b"H0_ATTR speed=480" in cap.log
            cap.send(req)
            cap.wait(lambda: b"stage=REPLY_COMPLETE" in cap.log, 8)
            cap.wait(lambda: re.search(rb"\nY2Q7 R [^\n]+\n", cap.rx), 4)
            frame, = re.findall(rb"\nY2Q7 R [^\n]+\n", cap.rx)
        finally:
            guest.terminate()
            guest.wait(timeout=5)
            (out/"console.log").write_bytes(cap.log)
            (out/"acm.bin").write_bytes(cap.rx)
    result = decode(frame, serial, nonce)
    writes = [(int(a,16),int(b,16)) for a,b in re.findall(rb"Y2Q_MIB_WRITE (\w+) (\w+)",cap.log)]
    issued = result["uic_commands"]
    if second:
        assert result == dict(kind="p", before=[1,0x10f,initial_is,ahit], after=list(second), uic_commands=0)
    elif expected == "mib":
        assert result == dict(kind="mib", uic_commands=7, **dict(zip(FIELDS, values)))
    else:
        assert (result["reason"], issued) == expected
    wanted = []
    for attr in ATTRIBUTES[:issued]:
        wanted += [(0x20,0x400), (0x94,attr<<16), (0x98,0), (0x9c,0), (0x90,1)]
    if case == "sticky-completion":
        wanted.append((0x20,0x400))
    assert writes == wanted, writes
    assert not any(line.startswith("ufs_") for line in (out/"qemu.stderr").read_text().splitlines())
    for bad in (frame[:-1], frame+frame, frame.replace(nonce,b"X"*32), frame.replace(serial[4:].encode(),b"Z"*32)):
        try:
            decode(bad,serial,nonce)
        except ValueError:
            continue
        raise AssertionError("accepted corrupted model frame")
    (out/"request.bin").write_bytes(req)
    (out/"reply.bin").write_bytes(frame)
    (out/"result.json").write_text(json.dumps(dict(report=result, writes=writes, media_commands=0),indent=2)+"\n")
    print(case, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("model", *CASES))
    case = parser.parse_args().case
    if case == "model":
        model()
    else:
        verify(case)
