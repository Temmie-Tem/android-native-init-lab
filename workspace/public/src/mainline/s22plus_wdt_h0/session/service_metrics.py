"""Descriptive reductions of decoded CPU service records. No device or control API.

Pass the offline service-CASE.json and bench-CASE.json from the same closed
run. The caller separately checks the closure, the signed observation, and
the five SSH bodies. These statistics neither check nor grant authority.
"""
import json
import math
from pathlib import Path
import statistics
import sys


def distribution(xs):
    ordered = sorted(xs)
    if not ordered or not all(math.isfinite(x) and x > 0 for x in xs):
        raise ValueError("missing or invalid time")
    return dict(n=len(xs), min=ordered[0], median=statistics.median(xs),
                p95=ordered[math.ceil(.95*len(xs))-1], max=ordered[-1])


def rate(rows):
    """Use the earlier boundary only for time. Counters are per interval."""
    elapsed = rows[-1]['elapsed_ms'] - rows[0]['elapsed_ms']
    if elapsed <= 0:
        raise ValueError("invalid CPU interval")
    chunks = sum(sum(row['chunks']) for row in rows[1:])
    return 131072 * chunks / elapsed / 1000  # millions of iterations per second


def reduce_run(service, bench):
    cpu = service['performance']['cpu']
    case = cpu['case']
    if bench['profile'] != case or bench['cpu'] != cpu:
        raise ValueError("mismatched inputs")
    if service['terminal'] != 'ANDROID_CLOSED_HEALTHY' or cpu['status'] != 'MEASURED':
        raise ValueError("no complete measurement")
    seconds = {'service48':48, 'service52':52, 'little52':52}[case]
    web = cpu['http_us']
    ssh = [row['ssh_ms'] for row in bench['rows']]
    tcp = [row['tcp_ms'] for row in bench['rows']]
    if len(web) != 78 or len(ssh) != 5 or None in ssh + tcp:
        raise ValueError("incomplete service observations")
    # t=10 baseline, t=12 start, then every 2s up to join and one cooldown.
    window = cpu['samples'][1:-1]
    if len(window) != 1 + seconds//2:
        raise ValueError("unexpected sample count")
    early, late = rate(window[:5]), rate(window[-5:])
    # Last eight *interval peaks* cover 16s. Fit vs the actual end times.
    tail = window[-8:]
    slope = statistics.linear_regression(
        [row['elapsed_ms']/1000 for row in tail],
        [row['peak_deci_c']/10 for row in tail]).slope
    # Requests start at 1.6s, 2.6s, ..., 78.6s. Slot 11 is at 12.6s.
    # Keep the off-load tails separate since the warm tail is not a baseline.
    active = web[11:11+seconds]
    lower = [sum(row['khz'][j][2] < limit[3] for row in window)
             for j,limit in enumerate(cpu['limits_khz'])]
    return dict(case=case, owner=service['owner'], closure=service['closure_digest'],
                elapsed_s=(window[-1]['elapsed_ms']-window[0]['elapsed_ms'])/1000,
                work_mps=round(rate(window),3), first8_mps=round(early,3), last8_mps=round(late,3),
                drift_pct=round((late/early-1)*100,3), peak_c=max(cpu['sensor_peaks_deci_c'])/10,
                entry_c=window[0]['peak_deci_c']/10, last16_c_per_10s=round(10*slope,3),
                lower_ceiling_samples=lower, irq_delta=cpu['irq_delta'], busy_ms=cpu['busy_ms'],
                battery_c=bench['temperature_C'], max_scan_gap_ms=cpu['max_gap_ms'],
                http_all_us=distribution(web), http_active_us=distribution(active),
                http_first8_us=distribution(active[:8]), http_last8_us=distribution(active[-8:]),
                http_before_us=distribution(web[:11]), http_after_us=distribution(web[11+seconds:]),
                ssh_ms=distribution(ssh), tcp_ms=distribution(tcp))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit("usage: service_metrics.py service-CASE.json bench-CASE.json")
    print(json.dumps(reduce_run(*(json.loads(Path(p).read_bytes()) for p in sys.argv[1:])),indent=2))
