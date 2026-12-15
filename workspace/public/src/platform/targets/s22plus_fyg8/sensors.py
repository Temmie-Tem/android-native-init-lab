"""Decode the native owner’s final L1 frame. Trust and provenance live in the caller."""
import base64
import re
import struct
from lab.files import require, sha

CAL_SHA = "4596230590d7827d39938643f89e4a9f13212870af9874a2e357dc1ce20f35e8"
MODES = {180: 8, 360: 9, 610: 10}


def calibration(blob):
    require(sha(blob) == CAL_SHA, "wrong FYG8 calibration")
    pairs = re.findall(rb"^\{(-?\d+),(-?\d+)\},$", blob, re.M)
    result = {int(x): int(y) for x, y in pairs}
    require(len(result) == len(pairs) > 1000 and result[25762] == 245, "calibration format")
    return result


def decode(wire, seconds, steps, table):
    """One mode, one complete frame. Stopped/truncated observations are never measurements."""
    require(type(seconds) is int and seconds in MODES and type(steps) is int and 1 < steps <= 154,
            "duration or watchdog count")
    require(len(wire) == 2745 and wire.startswith(b"I1 1 L1 ") and wire.endswith(b"\n"), "L1 envelope")
    frame = base64.b64decode(wire[8:-1], validate=True)
    require(len(frame) == 2052 and base64.b64encode(frame) == wire[8:-1], "L1 canonical length")
    start, stopped, end, window, *busy = struct.unpack_from("<12I", frame)
    mode, error, zones, scans, gap, rows, mask, count = struct.unpack_from("<8H", frame, 48)
    first, meter_error, checks = struct.unpack_from("<3H", frame, 134)
    require((mode, error, zones, scans, rows, mask, count, stopped, meter_error, checks) ==
            (MODES[seconds], 0, 17, 5*(seconds+6)+1, 1+seconds//10, 15, 1+seconds//60, 0, 0, seconds),
            "stopped or incomplete frame")
    require(60000 <= window < 105000 and abs(start-window-16000) < 500 and
            abs(end-start-seconds*1000) < 500 and end < 749000 and
            0 < gap < 750 and 0 < first < steps-seconds//5-1 and
            all(0 < ms <= seconds*1000+1000 for ms in busy[:4]) and not any(busy[4:]),
            "load, timestamps or freshness")
    limits = list(struct.iter_unpack("<4H", frame[64:88]))
    peaks = struct.unpack_from("<17H", frame, 88)
    require(all(1000 <= lo <= floor <= cap <= hi <= 40000 for lo, hi, floor, cap in limits)
            and all(10 <= v < 700 for v in peaks), "frequency bounds or thermal stop")
    gauge = []
    for x, y, adc, temp in struct.iter_unpack("<IIii", frame[140:140+16*count]):
        require(window <= x <= y <= x+3000 and y <= end and table.get(adc) == temp and
                0 < temp < (380 if gauge else 350), "gauge conversion or cutoff")
        require((55000 <= x-gauge[-1]["begin_ms"] <= 65000) if gauge else y <= start,
                "gauge order")
        gauge.append(dict(begin_ms=x, end_ms=y, processed=adc, deci_c=temp))
    require(end-gauge[-1]["end_ms"] <= 66000 and not any(frame[140+16*count:316])
            and not any(frame[316+28*rows:]), "stale gauge or extra records")
    samples = []
    for i, (ms, work, peak, *khz) in enumerate(struct.iter_unpack("<II10H", frame[316:316+28*rows])):
        require(abs(ms-start-i*10000) < 500 and 10 <= peak < (700 if i else 450)
                and all(1000 <= x <= 40000 for x in khz)
                and all(khz[3*j+2] <= limits[j][1] for j in range(3)), "sample timing or units")
        if i:
            require(0 < work-samples[-1]["blocks"] <= 200000, "load stalled")
        samples.append(dict(ms=ms, blocks=work, peak_deci_c=peak,
                            policies_khz=[[100*x for x in khz[j:j+3]] for j in (0, 3, 6)]))
    require(end <= samples[-1]["ms"] < end+500 and
            max(s["peak_deci_c"] for s in samples) == max(peaks), "end or thermal disagreement")
    return dict(frame_sha256=sha(wire), duration_ms=end-start, scans=scans, max_gap_ms=gap,
                zone_peaks_deci_c=list(peaks), battery=gauge, samples=samples,
                policy_limits_khz=[[100*x for x in p] for p in limits])
