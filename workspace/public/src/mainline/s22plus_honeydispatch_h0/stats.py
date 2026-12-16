"""Reduce host timings and guest samples. Latencies include non-2xx responses."""
from collections import Counter
import json
import math
from pathlib import Path
import sys


def percentile(xs, p):
    return sorted(xs)[math.ceil(len(xs) * p / 100) - 1]


def traffic(rows):
    return {"n": len(rows), "status": dict(Counter(str(r["status"]) for r in rows)),
            "ms": [round(percentile([r["ms"] for r in rows], p), 1) for p in (50, 95, 99)],
            "max_late_ms": round(1000 * max(r["late"] for r in rows), 1)}


def usage(samples):
    a, b = samples[0], samples[-1]
    busy = [y - x for x, y in zip(a["cpu"], b["cpu"])]
    result = {"samples": len(samples), "seconds": round(b["t"] - a["t"], 2),
              "default_routes": max(x["defaults"] for x in samples),
              "cpu_pct": round(100 * (1 - (busy[3] + busy[4]) / sum(busy)), 2),
              "load1_peak": max(x["load"][0] for x in samples),
              "disk_delta": b["disk"] - a["disk"], "services": {}, "paths": {}}
    for name in a["svc"]:
        series = [(x["t"], x["svc"][name]) for x in samples if x["svc"][name]]
        if not series:
            continue
        (t0, first), (t1, last) = series[0], series[-1]
        cpu = None
        if t1 > t0 and first["pids"][:1] == last["pids"][:1] and first["pids"]:
            cpu = round((last["cpu"] - first["cpu"]) / (t1 - t0) / 10000, 3)
        result["services"][name] = dict(samples=len(series), cpu_pct=cpu,
                                        **{k: max(v[k] for _, v in series) for k in ("rss", "fds", "oom")})
    for path in a["sizes"]:
        series = [s["sizes"][path] for s in samples]
        result["paths"][path] = {"end": series[-1][1], "delta": series[-1][1] - series[0][1],
                                 "peak": list(map(max, zip(*series)))}
    return result


def report(w):
    rows = [json.loads(x) for x in (w / "load.jsonl").read_text().splitlines()]
    samples = [json.loads(x) for x in (w / "samples.jsonl").read_text().splitlines()]
    times = {(p, k): float(t) for p, k, t in
             (line.split() for line in (w / "phases").read_text().splitlines())}
    summary = {}
    for p in "ABC":
        if (p, "begin") not in times:
            continue
        data = [r for r in rows if r["phase"] == p]
        start, end = times[p, "begin"], times.get((p, "end"), samples[-1]["t"])
        left, right = (min(range(len(samples)), key=lambda i: abs(samples[i]["t"] - t))
                       for t in (start, end))
        if right <= left or not data:
            continue
        window = samples[left:right+1]
        prior = {"A": None, "B": "A", "C": "B"}[p]
        boundary = w / ("boundary-" + p)
        if boundary.exists():
            first = (json.loads((w / ("boundary-" + prior)).read_text().splitlines()[2])
                     if prior else samples[0])
            last = json.loads(boundary.read_text().splitlines()[2])
            window = [first] + [x for x in samples if first["t"] < x["t"] < last["t"]] + [last]
        summary[p] = {"total": traffic(data), "duration": end - start,
                      "kinds": {k: traffic([r for r in data if r["kind"] == k])
                                for k in sorted(set(r["kind"] for r in data))},
                      **usage(window)}
    return summary


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
