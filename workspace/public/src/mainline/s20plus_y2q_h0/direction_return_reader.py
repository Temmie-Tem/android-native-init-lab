"""Reduce retained TLD3 records to distinct, independently witnessed GPIO pairs."""
import hashlib
from pathlib import Path
import re
import shlex
import sys
import types

HERE = Path(__file__).resolve().parent
FILTER = HERE / "direction-return-filter.awk"
STAGES = ("fixed_anchor",)
MAX_STDOUT = 1152
PREVIOUS_KEY = "fe77191f9a37bcfd1300201a1fc5af52"


def load(name, pin):
    path = HERE / name
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("changed direction dependency " + name)
    module = types.ModuleType(path.stem)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


gpio = load("gpio_return_reader.py", "52b3807da86a64b578a545e3b993396318d281ec56e99a918e40354ff12b93ad")
previous = sys.modules.get("tlmm_gpio_h0")
try:
    sys.modules["tlmm_gpio_h0"] = gpio.offline
    direction = load("tlmm_direction_h0.py", "be85e89e91852bb6fb9ce6111b5b308f01876a779ce53457ef89e12f9be3bea4")
finally:
    if previous is None:
        del sys.modules["tlmm_gpio_h0"]
    else:
        sys.modules["tlmm_gpio_h0"] = previous
frames = direction.frames
offline = gpio.offline


def pair_for(seq):
    index = (seq - 1) // 2
    pin = direction.READ_ORDER[index]
    tile = next(tile for end, tile in direction.TILE_RUNS if pin <= end)
    last = pin if seq % 2 == 0 else (direction.READ_ORDER[index-1] if index else None)
    return dict(sequence=seq, before_gpio=pin, returned_gpio=last, tile=tile,
                ctl_offset=0xb8000 if pin == 180 else pin * 4096)


def program():
    common = gpio.retained("tlmm-return-filter.awk", "9c7c65e8aef2604e802f82927535e96a5291df7b5e0991761251869515628410").decode("ascii")
    pins = " ".join(map(str, direction.READ_ORDER))
    tiles = " ".join(str(direction.TILES.index(pair_for(seq)["tile"]))
                     for seq in range(1, 2*len(direction.READ_ORDER), 2))
    setup = f'BEGIN {{lines=split("{pins}",pins); split("{tiles}",tiles); previous_key="{PREVIOUS_KEY}"}}\n'
    return (common[:common.index("# Presence across authenticated slots")] + setup + FILTER.read_text("ascii")
            + common[common.index("BEGIN {reserved_zeros"):common.index("END {")]
            + "END {if(bad || total!=expected)exit 3; if(!invalid)flush(1); report()}\n")


def shell(nonce, boot):
    template = gpio.legacy.original
    script = template.shell(nonce, boot)
    first, second = template.frames(nonce).values()
    old = f"-v first={first.hex()} -v second={second.hex()} " + shlex.quote(template.FILTER.read_text("ascii"))
    if nonce == PREVIOUS_KEY or script.count(old) != 1:
        raise ValueError("direction build or stock template differs")
    return script.replace(old, f"-v key={nonce} " + shlex.quote(program()))


def parse(rc, out, err):
    if rc or err or len(out) > MAX_STDOUT:
        raise ValueError("incomplete direction scan")
    statuses = {b"DIR3,invalid\n": "invalid_snapshot", b"y2q_log_missing\n": "missing",
                b"y2q_log_unreadable\n": "unreadable"}
    if out in statuses:
        return {"state": statuses[out]}
    if not re.fullmatch(rb"DIR3(?:,(?:0|[1-9][0-9]{0,6})){6},(?:[0-9a-f]{3})*\n", out):
        raise ValueError("unknown direction summary")
    fields = out[:-1].split(b",")
    size, windows, previous, milestones, slots, ignored = map(int, fields[1:7])
    seqs = [int(fields[7][i:i+3], 16) for i in range(0, len(fields[7]), 3)]
    if not (240*(windows+previous) <= size <= 2097136 and windows+previous <= 256
            and milestones+slots+ignored <= 4*windows and slots <= 2*windows
            and bool(seqs) == bool(slots) and len(seqs) <= slots and seqs == sorted(set(seqs))
            and all(1 <= s <= 2*len(direction.READ_ORDER) for s in seqs)):
        raise ValueError("inconsistent direction counts")
    odd = sum(s % 2 for s in seqs)
    even = len(seqs)-odd
    if max(odd, even) > windows or slots > windows*(bool(odd)+bool(even)):
        raise ValueError("direction witnesses exceed available slot positions")
    state = ("insufficient_bytes" if size != 2097136 else ("complete" if windows else "no_record"))
    return dict(state=state, size=size, windows=windows, previous_windows=previous, milestone_slots=milestones,
                direction_slots=slots, ignored=ignored, pairs=[pair_for(s) for s in seqs] if state=="complete" else [])
