"""H0 replay. Project recorded progress intervals, never send a sensor request.

The timestamps on acknowledgements belong to the host. Only successive gaps
are used as simulated inputs. They do not measure actual guest read jitter.
"""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[5]
SRC = ROOT / "workspace/public/src"
sys.path[:0] = [str(SRC), str(SRC/"scripts/revalidation"), str(SRC/"scripts/host_tools")]
from s22plus_native_records_v3 import pin, verify, read
from mainline.s22plus_wdt_h0.session.sustain import measurement

NS = 10**9
HISTORICAL = {
    31: ("lan360", "db245e6f6c7e7e1c384db0b439f34cd441c1d1fc55bfe2a6a556d2a92667e19e"),
    32: ("lan610", "e5e5c30cf6a8cef2388a527171bfb854b9428101bf0fa8835960f770f7447f08"),
}


def choose(now, last, slot):
    """Times relative to first modeled sample. Only evaluate on a fresh ACK."""
    if not 1 <= slot <= 540 or not 0 <= last < now:
        raise ValueError("Invalid sample sequence")
    target = slot * 60 * NS
    if now - last >= 65*NS or now > target + 3*NS:
        raise ValueError("Missed sample window")
    return now >= max(last + 55*NS, target - 2500_000_000)


def project(gaps, rotation):
    if not gaps or not 0 <= rotation < len(gaps):
        raise ValueError("Missing interval source")
    t = 0
    absolute = [0]
    fixed = [0]
    for i in range(12*540):
        gap = gaps[(i + rotation) % len(gaps)]
        if not 0 < gap < 8*NS:
            raise ValueError("Lost control")
        t += gap
        if (i+1) % 12 == 0:
            fixed.append(t)
        if len(absolute) <= 540 and choose(t, absolute[-1], len(absolute)):
            absolute.append(t)
    if len(absolute) != 541:
        raise ValueError("Incomplete schedule")
    return fixed, absolute


def guarded_stamp(ack, prior_read, slot, latency):
    """Model only. Evaluate on a fresh ACK and recheck the actual read start.

    The modeled shift allows 1 s of scheduling latency. There is no blocking
    wait in a live watchdog owner here. A device port must preserve service
    and worker deadlines while waiting for the sensor to become eligible.
    """
    if not 1 <= slot <= 540 or not 0 <= prior_read < ack or latency < 0:
        raise ValueError("Invalid stamp")
    target = slot*60*NS
    if ack < target-3_500_000_000:
        return None
    due = max(ack, prior_read + 55*NS)
    start = due + latency
    if (start-ack >= 2*NS or start-prior_read >= 65*NS or start > target+3*NS):
        raise ValueError("Expired sensor window")
    return start, due-ack


def stress(gaps, legacy, rotation, jitter_ms, parity):
    """Alternate an extra delay on even or odd samples after the first."""
    now = last = count = max_hold = 0
    shortest, longest = 65*NS, 0
    for j in range(12*540):
        delta = gaps[(rotation+j) % len(gaps)]
        if not 0 < delta < 8*NS:
            raise ValueError("Missing progress")
        now += delta
        slot = count+1
        delay = jitter_ms*1_000_000 if slot%2 == parity else 0
        sample = guarded_stamp(now, last, slot, delay)
        if sample is None:
            continue
        start, hold = sample
        shortest = min(shortest, start-last)
        longest = max(longest, start-last)
        max_hold = max(max_hold, hold)
        last = start
        count += 1
        if count == 540:
            break
    if count != 540:
        raise ValueError("Missing modeled sample")
    shifted = [t+(jitter_ms*1_000_000 if i and i%2 == parity else 0)
               for i,t in enumerate(legacy)]
    early = any(b-a < 55*NS for a,b in zip(shifted, shifted[1:]))
    return early, shortest, longest, max_hold


def summarize(owner):
    profile, digest = HISTORICAL[owner]
    folder = ROOT/"workspace/private/outputs"/f"s22plus-autonomous-run-h0-20261214-{owner}"
    path = folder/"task-1/closed.json"
    if pin(path)["sha256"] != digest:
        raise ValueError("Historical closure differs")
    closed = read(path)
    proof = read(verify(closed["current_android_terminal"]))["mainline"]["observation"]["proof"]
    report = read(verify(proof["idle_report"]))
    times = proof["progress_acknowledgements"]
    m = measurement(bytes.fromhex(report["raw"]), profile, report["steps"])
    if (closed["terminal_state"] != "ANDROID_CLOSED_HEALTHY" or
            proof["session_end"] != "DISARMED" or len(times)!=report["steps"] or
            m["status"] != "MEASURED"):
        raise ValueError("Unconfirmed measurement")
    readings = m["battery"]
    drift = readings[-1]["begin_ms"] - readings[0]["begin_ms"] - 60000*(len(readings)-1)
    gaps = [v-u for u,v in zip(times,times[1:])]
    fixed, proposed, lost, errors, periods = [], [], [], [], []
    jitter = {delay: [] for delay in (100,250,500,1000)}
    for i in range(len(gaps)):
        old, new = project(gaps, i)
        for delay,rows in jitter.items():
            for parity in (0,1):
                rows.append(stress(gaps,new,i,delay,parity))
        fixed.append(old[-1]-32400*NS)
        lost.append(sum(t>32442*NS for t in old))
        proposed.append(new[-1]-32400*NS)
        errors.extend(abs(t-k*60*NS) for k,t in enumerate(new))
        periods.extend(b-a for a,b in zip(new,new[1:]))
    def seconds(xs):
        return [round(f(xs)/NS, 6) for f in (min,max)]
    stress_rows = [
        dict(latency_ms=delay, projections=len(rows),
             ack_only_early=sum(row[0] for row in rows),
             guarded_min_s=round(min(row[1] for row in rows)/NS,6),
             guarded_max_s=round(max(row[2] for row in rows)/NS,6),
             hold_max_ms=round(max(row[3] for row in rows)/1e6,3))
        for delay,rows in jitter.items()]
    return dict(owner=owner, observed_ms_late=drift, rotations=len(gaps), stress=stress_rows,
                projected_fixed_final_delay_s=seconds(fixed),
                projected_fixed_slots_after_service=[min(lost),max(lost)],
                projected_proposal_final_delay_s=seconds(proposed),
                projected_proposal_peak_absolute_error_s=round(max(errors)/NS,6),
                projected_proposal_period_s=seconds(periods))


if __name__ == "__main__":
    print(json.dumps(dict(source="closed host ACK intervals, cyclic projection only",
                          hardware=False, rows=[summarize(o) for o in HISTORICAL]), indent=2))
