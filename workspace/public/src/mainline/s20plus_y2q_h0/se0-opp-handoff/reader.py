"""Boot-only early handoff and later OPP checkpoint reduction."""
import hashlib
from pathlib import Path
import re
import shlex
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tlmm_return_reader import load

PARENT = HERE.parent / "se0-opp-boot"
late = load(PARENT / "reader.py",
    "bea9db4679b965d0fe3a4222d25ba9cfa4dce198c24887bc10aa1ae7c5a8e988")
SCAN_SHA = "037d42e96799187d349ff6eabc3ca8ff92f4161d66f64fa30ed42100c2ea8c8c"
STAGES = ("prebranch", "primary-entry")
TAGS = (b"Y2QEPRE1", b"Y2QEENT1")
MAX_STDOUT = 640


def replace_once(code, old, new):
    if code.count(old) != 1:
        raise ValueError("retained scanner composition changed")
    return code.replace(old, new, 1)


def early_frames(nonce):
    if not re.fullmatch(r"[0-9a-f]{32}", nonce):
        raise ValueError("invalid handoff build identifier")
    key = bytes.fromhex(nonce)
    frames = {}
    for stage, tag in zip(STAGES, TAGS, strict=True):
        data = tag + key
        frames[stage] = data + hashlib.blake2s(data, digest_size=16, key=key).digest()
    return frames


def program():
    if hashlib.sha256((PARENT / "scan.awk").read_bytes()).hexdigest() != SCAN_SHA:
        raise ValueError("retained stock scanner changed")
    scan = late.program()
    point = 'function flush(final,    limit,i,n,anchor) {'
    scan = replace_once(scan, point, (HERE / "early-scan.awk").read_text("ascii") + "\n" + point)
    scan = replace_once(scan, "limit=length(buf)-(final?0:318)",
                        "limit=length(buf)-(final?0:318)\n    scan_early(limit)")
    scan = replace_once(scan, 'printf "OB1,%d,%d,%d,%d",total,windows,bad_anchor,torn',
               'printf "OH1,%d,%d,%d,%d,%d,%d",total,windows,bad_anchor,torn,prebranch,entry')
    return replace_once(scan, 'print "OB1,overflow"', 'print "OH1,overflow"')


def shell(nonce, boot):
    script = late.shell(nonce, boot)
    return replace_once(script, shlex.quote(late.program()), shlex.quote(program()))


def parse(rc, out, err):
    if rc or err or len(out) > MAX_STDOUT:
        raise ValueError("incomplete combined stage read")
    if out in (b"OH1,overflow\n", b"y2q_log_missing\n", b"y2q_log_unreadable\n"):
        return late.parse(rc, out.replace(b"OH1,overflow", b"OB1,overflow"), err)
    row = re.fullmatch(rb"OH1((?:,(?:0|[1-9][0-9]{0,6})){4}),(0|[1-9][0-9]{0,2}),(0|[1-9][0-9]{0,2})((?:,[^,\n]+){0,12})\n", out)
    if not row:
        raise ValueError("invalid combined stage summary")
    counts = tuple(map(int, (row[2], row[3])))
    facts = late.parse(rc, b"OB1" + row[1] + row[4] + b"\n", err)
    total = int(row[1].split(b",")[1])
    if sum(counts) > 256 or 40 * sum(counts) > total:
        raise ValueError("early-stage record counts exceed the input")
    if facts["state"] == "insufficient_bytes":
        return facts
    facts["early"] = dict(zip(STAGES, counts, strict=True))
    if any(counts) and facts["state"] != "observed":
        facts["state"] = "early_observed"
    return facts
