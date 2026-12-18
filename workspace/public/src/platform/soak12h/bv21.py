"""Authenticated BV21 extension for the same SK02 slot policy and trace."""
import hashlib
import sys
from pathlib import Path
import uuid

import classify
import probe
from s22plus_native_records_v3 import publish, require

BASE = Path(__file__).resolve().parents[1]/"base_v2"
sys.path.insert(0, str(BASE))
try:
    import battery
finally:
    sys.path.pop(0)
require(Path(battery.__file__).resolve() == BASE/"battery.py", "wrong BV21 decoder")
MAX_REPLY = battery.MAX_REPLY


def decode(raw, token, key):
    require(type(key) is bytes and len(key)==32, "BV21 requires the per-boot key")
    return battery.decode(raw, token, key)


def validate(rows):
    classify.validate_rows(rows)
    for left,right in zip(rows,rows[1:]):
        require(25000 <= right["gauge_ms"]-left["gauge_ms"] <= 35000,
                "BV21 acquisition time reversed or missing")


def retain(observer):
    # exchange has already fsynced the raw bytes, checked the MAC, cursor
    # and boot, and appended this batch. No new request or lease extension.
    ring = observer.ring
    require(ring.boot == observer.boot and not ring.reset and ring.rows and
            ring.rows[-1]["seq"]==ring.seen, "foreign BV21 head")
    validate(ring.rows)
    prefix = observer.trace.read_bytes()
    require(prefix.endswith(b"\n"), "torn BV21 trace")
    return publish(observer.folder/f"usb-tail-{ring.seen:08d}.json", dict(
        schema="BV21_USB_TAIL", boot=str(uuid.UUID(bytes=ring.boot)),
        last_sequence=ring.seen, prefix_bytes=len(prefix),
        prefix_sha256=hashlib.sha256(prefix).hexdigest(),
        rows=ring.rows[-probe.LIMIT:], panic_reason=None))
