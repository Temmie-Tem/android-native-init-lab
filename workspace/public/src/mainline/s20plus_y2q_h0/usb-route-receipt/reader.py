"""Bounded, boot-bracketed S20+ stock reader for independent route receipts."""
import hashlib
from pathlib import Path
import re
import shlex
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import tlmm_return_reader as retained

CAPACITY = 2097136
STAGES = ("", "pid1", "udc-wait", "route-entered", "adapter-open", "chip-identified",
          "before-read", "write-reply", "finished")
OUTCOMES = ("in-progress", "no-adapter", "no-id", "unknown-id", "skip", "no-cc",
            "changed", "no-mailbox", "already-usb", "not-open", "write-uncertain",
            "usb-readback", "readback-unproved")
WRITES = ("no-write-observed", "stage-attempt", "stage-acknowledged", "strobe-attempt",
          "strobe-acknowledged", "opcode-reply")


def observation(data):
    stage, result, has_pre, pre, tx, reply, has_post, post = data
    if not (0 < stage < len(STAGES) and result < len(OUTCOMES) and tx < len(WRITES)
            and has_pre in (0, 1) and has_post in (0, 1)
            and (has_pre or pre == 0) and (has_post or post == 0)
            and (tx == 5 or reply == 0) and (stage == 8) == bool(result)):
        raise ValueError("invalid fields in route receipt")
    before = pre if has_pre else None
    after = post if has_post else None
    if stage == 6:
        valid = has_pre and tx == 0 and after is None
    elif stage == 7 or result in (11, 12):
        valid = before == 63 and tx == 5 and (
            (stage == 7 and after is None) or (result == 11 and after == 9) or
            (result == 12 and after != 9))
    elif result == 10:
        valid = before == 63 and tx < 5 and after is None
    else:
        allowed = {6: before in (None, 63), 8: before == 9,
                   9: before is not None and before not in (9, 63)}
        valid = allowed.get(result, before is None) and tx == 0 and after is None
    if not valid:
        raise ValueError("route producer cannot emit this state")
    return dict(stage=STAGES[stage], outcome=OUTCOMES[result], before=before,
                write_at_sample=WRITES[tx], opcode_reply=reply if tx == 5 else None, after=after)


def program():
    legacy = retained.FILTER.read_bytes()
    if hashlib.sha256(legacy).hexdigest() != "9c7c65e8aef2604e802f82927535e96a5291df7b5e0991761251869515628410":
        raise ValueError("changed bounded stock scanner")
    source = legacy.decode("ascii")
    crypto = source[:source.index("function little")]
    rows = source[source.index("{\n    # A bounded cache"):source.index("\nEND {")]
    return crypto + (HERE / "scan.awk").read_text("ascii") + rows + '\nEND { finish_scan() }\n'


def shell(nonce, boot):
    # Inherit exact original Android identity, boot checks, input and tool digest.
    original = retained.shell(nonce, boot)
    prior = shlex.quote(retained.FILTER.read_text("ascii"))
    if original.count(prior) != 1:
        raise ValueError("changed stock scan bracket")
    return original.replace(prior, shlex.quote(program()))


def parse(rc, out, err):
    if rc or err or len(out) > 256:
        raise ValueError("incomplete stock route scan")
    if out in (b"y2q_log_missing\n", b"y2q_log_unreadable\n"):
        return {"state": out.strip().decode().removeprefix("y2q_log_")}
    if out == b"UR1,overflow\n":
        return {"state": "ambiguous"}
    m = re.fullmatch(rb"UR1,(0|[1-9][0-9]{0,6}),(0|[1-9][0-9]{0,2})((?:,[0-9a-f]{16}){0,12})\n", out)
    if not m:
        raise ValueError("invalid route summary")
    size, ignored = int(m[1]), int(m[2])
    samples = m[3].decode().split(",")[1:]
    if size > CAPACITY or ignored + len(samples) > 256 or len(samples) != len(set(samples)):
        raise ValueError("invalid route counts")
    if size < CAPACITY:
        return {"state": "insufficient_bytes"}
    # Each row covers a single instant. Never join readings across slots or boots.
    return dict(state="observed" if samples else "no_record", size=size,
                unauthenticated=ignored, observations=[observation(bytes.fromhex(s)) for s in samples])
