"""Scan fresh S20+ GPIO boundary milestones and isolate both historical formats."""
import hashlib
from pathlib import Path
import shlex
import types

HERE = Path(__file__).resolve().parent
FILTER = HERE / "reserved-return-filter.awk"
STAGES = ("fixed_anchor",)
PREVIOUS_KEY = "7d2c92216fc4a5bbc9be4efa08ee5720"


def load_direction():
    source = HERE / "direction_return_reader.py"
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != "83a96851a4688a79cda7241e1672b0fa9a308cd225e6cd264ea0764278615711":
        raise ValueError("historical direction reader changed")
    module = types.ModuleType("historical_direction")
    module.__file__ = str(source)
    exec(compile(raw, str(source), "exec"), module.__dict__)
    return module


direction = load_direction()
gpio = direction.gpio
offline = gpio.offline
offline.EVENTS += ("gpio19_returned", "gpio24_before_after19", "gpio24_returned_after19")
frames = offline.frames
MAX_STDOUT = gpio.MAX_STDOUT + 5
# Extend the verified GP2 grammar by one decimal digit for the three new bits.
raw = gpio.retained("gpio_return_reader.py", "52b3807da86a64b578a545e3b993396318d281ec56e99a918e40354ff12b93ad")
parser_source = raw.decode("ascii").split("def parse(rc, out, err):", 1)[1]
if parser_source.count("{0,7}") != 1:
    raise ValueError("GPIO summary grammar changed")
parser_namespace = dict(vars(gpio), MAX_STDOUT=MAX_STDOUT)
exec("def parse(rc, out, err):" + parser_source.replace("{0,7}", "{0,8}"), parser_namespace)
parse_gpio = parser_namespace["parse"]


def program():
    template = direction.program()
    if hashlib.sha256(template.encode("ascii")).hexdigest() != "984e180de33550efd62aaa9d325d5830d41172cba280b31f143a0f019eeab656":
        raise ValueError("historical scanner program changed")
    start = template.index("function observe")
    end = template.index("# Only bytes")
    report = template.index("function report")
    # Preserve the slot ownership test, orphan rejection and bounded input loop.
    legacy = gpio.retained("gpio-return-filter.awk", "ccab3129c9e90f407205e140f7c11e05abca13f696727975d5e05e81229923c0").decode("ascii")
    summary = legacy[legacy.index("function report"):].replace(
        'printf "GP2,%d,', 'printf "RS4,%d,%d,').replace(',total,windows,slots', ',total,previous_windows,windows,slots')
    summary = summary.replace('print "GP2,invalid"', 'print "RS4,invalid"')
    end_report = template.index("BEGIN {reserved_zeros", report)
    return (f'BEGIN {{direction_key="{PREVIOUS_KEY}"}}\n' + template[:start] + FILTER.read_text("ascii")
            + template[end:report] + summary + template[end_report:])


def shell(nonce, boot):
    if nonce in (direction.PREVIOUS_KEY, PREVIOUS_KEY):
        raise ValueError("historical candidate nonce")
    script = direction.shell(nonce, boot)
    old = shlex.quote(direction.program())
    if script.count(old) != 1:
        raise ValueError("unexpected direction shell")
    return script.replace(old, shlex.quote(program()))


def parse(rc, out, err):
    if rc or err or len(out) > MAX_STDOUT:
        raise ValueError("incomplete reservation scan")
    if out == b"RS4,invalid\n":
        return {"state": "invalid_snapshot"}
    if out in (b"y2q_log_missing\n", b"y2q_log_unreadable\n"):
        return gpio.parse(rc, out, err)
    fields = out.split(b",", 3)
    if len(fields) != 4 or fields[0] != b"RS4":
        raise ValueError("unknown reservation summary")
    old = fields[2]
    if not old.isdigit() or len(old) > 3 or str(int(old)).encode() != old:
        raise ValueError("invalid historical window count")
    facts = parse_gpio(0, b",".join((b"GP2", fields[1], fields[3])), b"")
    extra = offline.EVENTS[-3:]
    events = set(facts["worker"])
    if (set(facts["initial"]).intersection(extra)
            or (extra[2] in events and extra[1] not in events)
            or (extra[1] in events and extra[0] not in events)):
        raise ValueError("inconsistent reserved GPIO milestones")
    count = int(old) + facts["windows"]
    if count > 256 or 240*count > facts["size"]:
        raise ValueError("reservation window count exceeds input")
    if facts["size"] != 2097136:
        return {"state": "insufficient_bytes"}
    facts["previous_windows"] = int(old)
    return facts
