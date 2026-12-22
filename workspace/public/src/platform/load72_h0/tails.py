"""Reconcile the two retained FYG8 station captures. Print aggregates only."""
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median
import sys
import uuid

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / d) for d in ("base_v2", "soak12h")]
import battery
import classify
import probe

RUNS = ("s22plus-bv2-12h-attended-h0-20261219-2", "s22plus-bv2-acm-12h-attended-h0-20261219-1")


def recover(station):
    """Compare every overlapping window with U bytes, without retrieving any old key."""
    trace = (station / "trace.jsonl").read_bytes()
    ring = probe.Ring(1)
    offset = pulls = copies = size = 0
    for line in trace.splitlines(keepends=True):
        offset += len(line)
        event = json.loads(line)
        if event.get("end") != "U" or event["error"]:
            continue
        reply = battery.decode(base64.b64decode(event["raw"], validate=True), None, None)
        if not ring.boot:
            ring.boot = reply[0]
        ring.accept("U", reply)
        path = station / f"usb-tail-{ring.seen:08d}.json"
        data = path.read_bytes()
        tail = json.loads(data)
        probe.check(not ring.reset and tail["schema"] == "BV21_USB_TAIL" and
                    tail["boot"] == str(uuid.UUID(bytes=ring.boot)) and
                    tail["last_sequence"] == ring.seen and tail["prefix_bytes"] == offset and
                    tail["prefix_sha256"] == hashlib.sha256(trace[:offset]).hexdigest() and
                    tail["rows"] == json.loads(json.dumps(ring.rows[-probe.LIMIT:])), "USB tail drift")
        pulls += 1
        size += len(data)
        copies += len(tail["rows"])
    probe.check(len(list(station.glob("usb-tail-*.json"))) == pulls == 145 and
                len(ring.rows) == 1441, "coverage")
    classify.validate_rows(ring.rows)
    print("pulls, copies, trace bytes, tail bytes", pulls, copies, len(trace), size)
    return ring.rows


def describe(rows):
    for key in ("slab", "available", "cpu", "skin", "battery", "soc", "voltage_uv", "current",
                "rssi", "bitrate", "processes", "omitted", "disconnect", "renew", "errors", "brcm"):
        v = [r[key] for r in rows]
        print(key, "start/min/median/max/end", v[0], min(v), median(v), max(v), v[-1])
    print("status", Counter(r["charger_status"] for r in rows))
    print("current +/0/-", Counter((r["current"] > 0) - (r["current"] < 0) for r in rows))
    print("sum RSS KiB endpoints", [sum(k for _, k in r["rss"]) for r in (rows[0], rows[-1])])
    print("slab KiB by seq 1+120h", [r["slab"] for r in rows[::120]])
    print("slab KiB by seq 120h", [r["slab"] for r in rows[119::120]])
    print("4h gains KiB", [rows[i+480]["slab"]-rows[i]["slab"] for i in range(0, 1440, 480)])
    print("hour  slab delta KiB   peak zone mC   battery mC   RSSI median dBm")
    for h in range(12):
        part = rows[120*h:120*(h+1)+1]
        print(h+1, part[-1]["slab"] - part[0]["slab"], max(r["cpu"] for r in part),
              max(r["battery"] for r in part), median(r["rssi"] for r in part))
    print("slab downsteps", sum(r["slab"] < left["slab"] for left, r in zip(rows, rows[1:])))
    print("elapsed ms", rows[-1]["elapsed"] - rows[0]["elapsed"])


if __name__ == "__main__":
    for run in RUNS:
        print(run)
        describe(recover(Path(sys.argv[1]) / run))
