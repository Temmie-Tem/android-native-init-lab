"""Private H0 diagnostic stream. No BV21 contact or watchdog semantics."""
import hmac
import struct

HEADER = struct.Struct("<4s36s6I")
MAX_SLAB = 128 << 10
HOURS = 72
STEPS = [(1, 0), (2, 0), (0, 1), (0, 2), (1, 2), (2, 2)]
FAULTS = {"zone": 1, "cell": 2, "missing": 3, "stall": 4}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def frames(raw, key, boot, kind):
    check(len(key) == 32 and len(boot) == 36 and any(boot), "binding")
    pos = previous = 0
    index = 0
    while pos < len(raw):
        check(len(raw)-pos >= HEADER.size, "short header")
        magic, identity, seq, stamp, elapsed, slab, cost, size = HEADER.unpack_from(raw, pos)
        end = pos + HEADER.size + size
        check(0 < size <= MAX_SLAB and end+32 <= len(raw), "extent")
        check(hmac.compare_digest(raw[end:end+32], hmac.digest(key, raw[pos:end], "sha256")), "MAC")
        stride = 120 if kind == b"SL72" else 1
        check(magic == kind and identity == boot and stamp >= previous and stamp and
              seq == 1 + index*stride, "stream identity or chronology")
        yield seq, stamp, elapsed, slab, cost, raw[pos+HEADER.size:end]
        pos, previous, index = end+32, stamp, index+1


def caches(data):
    lines = data.splitlines()
    check(data.endswith(b"\n") and len(lines) >= 3 and lines[0] == b"slabinfo - version: 2.1"
          and lines[1].startswith(b"# name "), "slab format")
    result = {}
    for line in lines[2:]:
        f = line.decode("ascii").split()
        check(len(f) == 16 and f[6:8] == [":", "tunables"] and f[11:13] == [":", "slabdata"]
              and f[0] not in result and all(v.isdecimal() for v in f[1:6]+f[8:11]+f[13:]),
              "cache columns or duplicate")
        active, objects, size, per, pages = map(int, f[1:6])
        check(0 < size and per and pages and active <= objects and int(f[13]) <= int(f[14]),
              "cache counts")
        # FYG8 uses 4 KiB pages. SLUB's nominal order can differ from fallback allocations.
        result[f[0]] = (int(f[14])*pages*4, active*size)
    return result


def changes(before, after, delta_kib):
    deltas = []
    for name in before.keys() | after.keys():
        old, used = before.get(name, (0, 0))
        new, now = after.get(name, (0, 0))
        if (old, used) != (new, now):
            deltas.append((name, new-old, now-used))
    deltas.sort(key=lambda d: (-abs(d[1]), -abs(d[2]), d[0]))
    total = sum(d[1] for d in deltas)
    return dict(slab_kib=delta_kib, nominal_kib=total, residual_kib=delta_kib-total,
                top8=deltas[:8], other_kib=sum(d[1] for d in deltas[8:]))


def slab_series(raw, key, boot):
    rows = []
    for seq, stamp, elapsed, slab, cost, data in frames(raw, key, boot, b"SL72"):
        check(seq <= 8641 and 0 <= elapsed-(seq-1)*30000 <= 5000 and slab, "slab schedule")
        current = caches(data)
        row = dict(seq=seq, boot_ms=stamp, slab_kib=slab, caches=len(current), read_us=cost)
        if rows:
            row["hour"] = changes(prev, current, slab-rows[-1]["slab_kib"])
            row["since_start"] = changes(first, current, slab-rows[0]["slab_kib"])
        else:
            first = current
        prev = current
        rows.append(row)
    check(len(rows) == HOURS+1, "incomplete diagnostics")
    return rows


def load_series(raw, key, boot, mode):
    check(mode in ("load", "sustained", *FAULTS), "unknown mode")
    expected = [(1, 2)] if mode in FAULTS else STEPS
    duration = 8000 if mode in FAULTS else 300000 if mode == "sustained" else 4000
    rows = []
    for seq, stamp, elapsed, slab, cost, data in frames(raw, key, boot, b"LD72"):
        check(not slab and not cost and len(data) == 64 and seq <= len(expected), "load shape")
        (direction, count, ms, stop, peak, cell, attempts, whole, worst,
         w0, w1, c0, c1, tail, longest, gauge) = struct.unpack("<16I", data)
        check((direction, count) == expected[seq-1] and ms == duration and
              stamp-elapsed >= (rows[-1]["boot_ms"] if rows else 0) and
              stop == FAULTS.get(mode, 0), "unexpected phase or stop")
        check(0 <= longest < 1000 and bool(count) == bool(longest) and
              all(bool(w) == bool(c) == (i < count) and c <= elapsed
                  for i, (w, c) in enumerate(((w0, c0), (w1, c1)))), "CPU work")
        rate = whole*8*(1 << 20)/(ms*1000)
        if direction:
            check(0 < whole <= attempts <= min(100000, whole+1) and
                  0 < worst < 5000 and tail <= elapsed, "burst continuity")
        else:
            check(not (attempts or whole or worst or tail), "unexpected traffic")
        check(gauge == 0 if mode == "missing" else 0 < gauge <= stamp and stamp-gauge < 750,
              "gauge fixture")
        check(peak == (65000 if mode == "zone" else 40000) and
              cell == (42000 if mode == "cell" else 31000), "thermal fixture")
        if mode == "stall":
            check((attempts, whole) == (5, 4) and 5000 <= tail < 5750, "partial body stop")
        elif stop:
            check(1000 <= elapsed < 1750, "late trip")
        else:
            check(ms <= elapsed < ms+5750 and
                  (not direction or (rate >= 5 and tail < 5000)), "short, late or slow")
        rows.append(dict(boot_ms=stamp, elapsed_ms=elapsed, direction=direction, workers=count,
                         stop=stop, peak_mc=peak, cell_mc=cell, attempts=attempts, whole=whole,
                         mbps=rate if not stop else None, worst_ms=worst, tail_ms=tail,
                         blocks=[w0, w1], cpu_ms=[c0, c1], longest_worker_gap_ms=longest))
    check(len(rows) == len(expected), "incomplete load")
    return rows
