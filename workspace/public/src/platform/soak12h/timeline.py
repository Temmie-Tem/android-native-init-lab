"""Arithmetic only. No control messages, recovery actions or authorization."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mainline/s22plus_soak_h0"))
from twelve.plan import BUDGET, RECOVERY, Plan

WINDOW = Plan("full").limits()
WDT = 32
MEASUREMENT = 43200
PROPOSED_GRANT = 46500


def estimate(remaining, elapsed, start, *, grant=BUDGET):
    """Grant clock and boot clock are different. Bound one late reset.

    The old full-lease check still governs its own task. The proposed
    renewal owner needs independent qualification, including its expiry fence.
    """
    if not all(type(n) is int and n >= 0 for n in (remaining, elapsed, start)):
        raise ValueError("invalid time")
    if type(grant) is not int or grant not in (BUDGET, PROPOSED_GRANT):
        raise ValueError("unknown proposal")
    normal = 240 + 120 + WINDOW["reset"] + 105 + RECOVERY
    late_reset = normal + WDT + 120 + Plan("check").limits()["reset"]
    spare = min(grant-elapsed, remaining)-late_reset
    # Last-minute phase, H/S/U/W, read-only reset reobservation and its timeout.
    stop = start + MEASUREMENT + 5 + 4*2 + 3 + 2
    return dict(normal=normal, late_reset=late_reset, spare=spare, last_exchange=stop,
                fits=60 <= start < 105 and stop < WINDOW["service"] and spare >= 60,
                device_authority=False)
