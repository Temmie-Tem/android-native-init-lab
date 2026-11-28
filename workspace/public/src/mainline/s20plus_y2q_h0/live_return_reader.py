"""Device-side reduction of independently authenticated RAM/ACM successor slots."""
import hashlib
from pathlib import Path
import re
import shlex
import types

HERE = Path(__file__).resolve().parent
FILTER = HERE / "live-return-report.awk"
PREVIOUS_KEY = "5e7ad80b2e173bd30afe3f2a1e1be471"
MAX_STDOUT = 256
STAGES = ("fixed_anchor",)


def checked(name, pin):
    raw = (HERE / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("live observer dependency changed: " + name)
    return raw


def load_prior():
    path = HERE / "reserved_return_reader.py"
    module = types.ModuleType("rs4_return")
    module.__file__ = str(path)
    exec(compile(checked(path.name, "7c90b007dce356529a71dde6ce53941e115957565643dca2377c4979cd13eafe"), str(path), "exec"), module.__dict__)
    return module


prior = load_prior()
offline, frames = prior.offline, prior.frames
# Use the packaged candidate's reviewed live decoder without loading build tooling in F1.
code = checked("tlmm_live_h0.py", "d09e4e55af717a7d8abdf6517cd0088d19b425f5763e8b0edc18db83c1de17f8").decode()
exec("def report(value):" + code.split("def report(value):", 1)[1].split("def retained(", 1)[0])


def program():
    template = prior.program()
    if hashlib.sha256(template.encode()).hexdigest() != "8488b4f2e5f75928f53de042335a683fd288eb90468847c88cf50800178f06f7":
        raise ValueError("previous scanner changed")
    template = template.replace("old=(k==previous_key || k==direction_key)",
                                "old=(k==previous_key || k==direction_key || k==rs4)")
    template = template.replace("(old?33554432:268435456)", "(old && k!=rs4?33554432:268435456)")
    a = template.index("            if(!old){")
    b = template.index("\n            }", a)
    template = template[:a] + """            if(!old || k==rs4){
                gstate=int(y/33554432); fstate=and(z,255)
                if(!(gstate in gpio_ok) || !(fstate in flush_ok)){invalid=1;return}
                if(!old){seen_status[256*gstate+fstate]=1;slots++}""" + template[b:]
    a, b = template.index("function report"), template.index("BEGIN {reserved_zeros")
    return f'BEGIN {{rs4="{PREVIOUS_KEY}"}}\n'+template[:a]+FILTER.read_text("ascii")+template[b:]


def shell(nonce, boot):
    if nonce == PREVIOUS_KEY:
        raise ValueError("historical candidate nonce")
    template = prior.shell(nonce, boot)
    old = shlex.quote(prior.program())
    if template.count(old) != 1:
        raise ValueError("stock shell changed")
    return template.replace(old, shlex.quote(program()))


def parse(rc, out, err):
    if rc or err or len(out) > MAX_STDOUT:
        raise ValueError("incomplete live return scan")
    if out == b"RS5,invalid\n":
        return {"state": "invalid_snapshot"}
    if out in (b"y2q_log_missing\n", b"y2q_log_unreadable\n"):
        return prior.parse(rc, out, err)
    if not re.fullmatch(rb"RS5(?:,(?:0|[1-9][0-9]{0,6})){5},(?:[0-9a-f]{3})*\n",out):
        raise ValueError("unknown live return summary")
    fields = out[:-1].split(b",")
    size, old, current, slots, torn = map(int,fields[1:6])
    statuses = [int(fields[6][i:i+3],16) for i in range(0,len(fields[6]),3)]
    if not (240*(current+old) <= size <= 2097136 and old+current <= 256
            and slots+torn <= 4*current and bool(statuses) == bool(slots)
            and len(statuses) <= slots and statuses == sorted(set(statuses))):
        raise ValueError("inconsistent live return counts")
    rows = [report(value) for value in statuses]
    if size != 2097136:
        return {"state":"insufficient_bytes"}
    return dict(state="complete" if current else "no_record",size=size,windows=current,previous_windows=old,
                slots=slots,ignored=torn,slot_reports=rows)
