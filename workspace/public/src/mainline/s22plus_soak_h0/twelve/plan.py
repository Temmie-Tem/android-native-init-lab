"""Closed offline profiles for the 12-hour S22+ service study. No device entry."""
from dataclasses import dataclass
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
FULL = 43210
DURATIONS = {"check": 180, "edge": 1300, "full": FULL}
HEAD = struct.Struct("<13I46H")
METER = struct.Struct("<IIii")
ROW = struct.Struct("<I10HQ")
MAX_METERS = 1 + FULL//60
MAX_ROWS = 1 + FULL//10
TRACE = HEAD.size + METER.size*MAX_METERS + ROW.size*MAX_ROWS
PAGE = 2048
PAGES = (TRACE+PAGE-1)//PAGE
NS = 10**9
MAX_STEPS = 8700
# Older short VM receipts used 250 ms. A full run at that rate can
# exhaust the 16 MiB lighttpd log mount before the last CPU sample.
LEGACY_NS = NS//4
GET_NS = 400_000_000
LOG_BYTES = 16<<20
LOG_ROW_BUDGET = 112
LOG_RESERVE = 4<<20
LAN_LIMIT = (FULL+18)*NS//GET_NS
BUDGET = 45900
RECOVERY = 680
LAST_RESET = 43425
HOST_STOP = 43380
FALLBACK = 43420
SERVICE_STOP = 43349


@dataclass(frozen=True)
class Plan:
    name: str

    def __post_init__(self):
        if self.name not in DURATIONS:
            raise ValueError("Unknown offline profile")

    @property
    def seconds(self):
        return DURATIONS[self.name]

    @property
    def overlap(self):
        return self.seconds-10

    @property
    def delta(self):
        return max(0,self.seconds-610)

    def limits(self):
        d = self.delta
        return dict(service=749+d, meter=750+d, owner=760+d, host=780+d,
                    seal=805+d, fallback=820+d, reset=825+d)

    def counts(self):
        n = self.seconds
        return dict(rows=1+n//10, scans=5*(n+6)+1, battery=1+n//60,
                    worker_checks=n, central_get_ceiling=self.overlap*NS//GET_NS,
                    raw_get_ceiling=(n+18)*NS//GET_NS, central_max_bytes=self.overlap*NS//GET_NS*65536,
                    request_interval_ns=GET_NS, access_log_budget=(n+18)*NS//GET_NS*LOG_ROW_BUDGET,
                    pages=PAGES, trace_bytes=TRACE, max_steps=MAX_STEPS)


def budget(remaining, elapsed, lease):
    """Model a single first launch and one short, never re-authorized re-entry."""
    if any(type(t) is not int or t<0 for t in (remaining,elapsed,lease)):
        raise ValueError("Invalid time")
    normal=240+120+LAST_RESET+105+RECOVERY
    fault=normal+32+120+825
    spare=min(BUDGET-elapsed,remaining)-fault
    return dict(normal=normal,fault=fault,margin=spare,lease_remaining=lease,
                enough_time=spare>0 and lease>=LAST_RESET,authority=False)
