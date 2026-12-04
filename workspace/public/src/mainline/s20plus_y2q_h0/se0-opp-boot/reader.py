"""First original Android boot, fixed-size S20+ reserved RAM summaries."""
import hashlib
from pathlib import Path
import re
import shlex
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import tlmm_return_reader as retained

SIZE = 2097136
MAX_STDOUT = 640
STAGES = (
    "basic-enter", "deferred-open", "deferred-return", "basic-return", "initramfs-ready",
    "pid1", "rpmhpd-probe", "provider", "cx-vote", "rpmhpd-sync", "se0-attach", "se0-probe",
    "dwc3-glue", "dwc3-core", "dwc3-phy-init", "dwc3-phy-power",
    "mounts", "udc-wait", "gadget", "udc-bind", "state-5s", "state-25s", "configured",
    "usb-suppliers", "usb-gdsc",
)
ALWAYS_OK = sum(1 << i for i in (0, 1, 2, 3, 4, 5, 22))
SINGLE = ALWAYS_OK | (1 << 20) | (1 << 21)
MASK = (1 << len(STAGES)) - 1


def program():
    legacy = retained.FILTER.read_bytes()
    if hashlib.sha256(legacy).hexdigest() != "9c7c65e8aef2604e802f82927535e96a5291df7b5e0991761251869515628410":
        raise ValueError("stock scanner dependency changed")
    code = legacy.decode("ascii")
    prefix = code[:code.index("function little")]
    rows = code[code.index("{\n    # A bounded cache"):code.index("\nEND {")]
    return prefix + (HERE / "scan.awk").read_text("ascii") + rows + '\nEND { finish_scan() }\n'


def shell(nonce, boot):
    original = retained.shell(nonce, boot)
    previous = shlex.quote(retained.FILTER.read_text("ascii"))
    if original.count(previous) != 1:
        raise ValueError("stock original Android scan bracket changed")
    return original.replace(previous, shlex.quote(program()))


def event_names(mask):
    return [name for i, name in enumerate(STAGES) if mask & (1 << i)]


def sample(hex_data, slot):
    seq, entered, returned, ok, last = struct.unpack("<5I", bytes.fromhex(hex_data))
    stage = last >> 16
    if stage >= len(STAGES):
        raise ValueError("unknown checkpoint")
    bit = 1 << stage
    rc = struct.unpack("<h", struct.pack("<H", last & 65535))[0]
    entering = rc == 32767
    if not (1 <= seq <= 96 and (seq - 1) % 2 == slot and
            entered <= MASK and returned <= MASK and ok <= MASK and
            not entered & SINGLE and not ok & ~returned and not returned & ~(entered | SINGLE) and
            (returned & ALWAYS_OK) == (ok & ALWAYS_OK) and
            (entered | returned) and
            (entering and entered & bit or not entering and -4095 <= rc <= 0 and
             returned & bit and (rc != 0 or ok & bit))):
        raise ValueError("inconsistent checkpoint fields")
    if stage in (0, 1, 2, 3, 4, 5, 22) and rc != 0:
        raise ValueError("invalid milestone")
    return dict(sequence=seq, entered=event_names(entered), returned=event_names(returned),
                succeeded=event_names(ok), last_stage=STAGES[stage], last_result=None if entering else rc)


def parse(rc, out, err):
    if rc or err or len(out) > MAX_STDOUT:
        raise ValueError("incomplete stock checkpoint scan")
    if out in (b"y2q_log_missing\n", b"y2q_log_unreadable\n"):
        return {"state": out.strip().decode().removeprefix("y2q_log_")}
    if out == b"OB1,overflow\n":
        return {"state": "ambiguous"}
    match = re.fullmatch(rb"OB1(?:,(0|[1-9][0-9]{0,6})){4}((?:,[1-9][0-9]{0,2}[EF][01][0-9a-f]{40}){0,12})\n", out)
    if not match:
        raise ValueError("invalid checkpoint summary format")
    _, total, windows, rejected, torn, *rows = out[:-1].decode("ascii").split(",")
    total, windows, rejected, torn = map(int, (total, windows, rejected, torn))
    if not (0 <= total <= SIZE and windows + rejected <= 256 and 160 * windows <= total
            and len(rows) + torn <= 2 * windows):
        raise ValueError("invalid checkpoint scan counts")
    observations = []
    used = set()
    for row in rows:
        raw_window, epoch, raw_slot, data = re.fullmatch(r"(\d+)([EF])([01])([0-9a-f]+)", row).groups()
        window, slot = int(raw_window), int(raw_slot)
        if not 1 <= window <= windows or (window, slot) in used:
            raise ValueError("invalid checkpoint window or slot")
        used.add((window, slot))
        observations.append(dict(window=window, slot=slot, epoch="random" if epoch == "E" else "run-only",
                                 **sample(data, slot)))
    if total != SIZE:
        return {"state": "insufficient_bytes"}
    return dict(state="observed" if observations else "anchor_only" if windows else
                "invalid_snapshot" if rejected else "no_record", size=total, windows=windows,
                rejected_anchors=rejected, torn_slots=torn, observations=observations)
