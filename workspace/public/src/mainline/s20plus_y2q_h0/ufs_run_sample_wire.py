"""Decode the one-shot UFSHCI sample from the matching S20+ RAM PID 1."""
import re

from acm_nonce_h0 import build_id
from ufs_link_wire import request

STOPS = {b"no-controller", b"register-failed", b"unbound", b"power", b"clocks",
         b"resource", b"version", b"hce-off"}


def response(frame, serial, nonce):
    if not re.fullmatch(rb"[0-9a-f]{32}", nonce):
        raise ValueError("invalid challenge")
    prefix = b"\nY2Q7 R " + build_id(serial) + b" " + nonce + b" "
    if not frame.startswith(prefix):
        raise ValueError("different build or challenge")
    payload = frame[len(prefix):]
    sample = re.fullmatch(rb"sample 0 00000001 ([0-9a-f]{8}) ([0-9a-f]{8}) ([0-9a-f]{8})\n", payload)
    if sample:
        task, hcs, intr = (int(field, 16) for field in sample.groups())
        return dict(state="sample", sent=0, utrlrsr=1, utmrlrsr=task, hcs=hcs, interrupt=intr)
    gate = re.fullmatch(rb"gate 0 (IE|UTRLDBR|UTMRLDBR|UTRLRSR) ([0-9a-f]{8})\n", payload)
    if gate:
        reg, value = gate[1].decode(), int(gate[2], 16)
        if (reg == "UTRLRSR" and value != 1) or (reg != "UTRLRSR" and value != 0):
            return dict(state="gate", sent=0, register=reg, value=value)
    state, sep, tail = payload.partition(b" ")
    if state in STOPS and sep and tail == b"0\n":
        return dict(state=state.decode(), sent=0)
    raise ValueError("invalid or incomplete UFS run sample")


def indications(report):
    """Decode sampled bits only. Interrupts do not establish event order."""
    if report["state"] != "sample":
        return None
    hcs, intr = report["hcs"], report["interrupt"]
    return {
        "task_list_run": bool(report["utmrlrsr"] & 1),
        "device_present": bool(hcs & 1),
        "transfer_list_ready": bool(hcs & 2),
        "task_list_ready": bool(hcs & 4),
        "uic_command_ready": bool(hcs & 8),
        "host_error": bool(hcs & 0x10),
        "device_error": bool(hcs & 0x20),
        "power_change_status": (hcs >> 8) & 7,
        "uic_error_pending": bool(intr & 4),
        "hibern8_exit_pending": bool(intr & 0x20),
        "hibern8_enter_pending": bool(intr & 0x40),
        "link_lost_pending": bool(intr & 0x80),
        "link_startup_pending": bool(intr & 0x100),
        "uic_completion_pending": bool(intr & 0x400),
    }
