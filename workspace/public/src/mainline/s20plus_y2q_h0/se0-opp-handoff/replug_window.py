"""Read only the retained host journal and operator timestamps for one S20+ cable comparison."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[6]
PRIVATE = ROOT / "workspace/private"
RUNS = PRIVATE / "runs/s20plus-g986n-opp-handoff-replug-f1"
EXP = PRIVATE / "analysis/s20plus-y2q-se0-opp-handoff-replug-20261204"
G3 = PRIVATE / "runs/s20plus-g986n-se0-power-confirm-f1/run-1796262845186696738"
PREVIOUS = PRIVATE / "runs/s20plus-g986n-opp-handoff-f1/run-1796370915517676280"
CALIBRATION = PRIVATE / "analysis/s20plus-y2q-se0-power-confirm-20261203/packaged/pair.json"


def load(path):
    return json.loads(path.read_bytes())


def when(value):
    at = datetime.fromisoformat(value)
    if at.tzinfo is None:
        raise ValueError("ambiguous wall time")
    return at.timestamp()


def run_at(run, label):
    return when(load(run / (label + ".json"))["at"])


def journal(start, end, expression):
    vals = subprocess.run(
        ["journalctl", "_TRANSPORT=kernel", "--quiet", "--no-pager", "--since", "@" + str(int(start)),
         "--until", "@" + str(int(end) + 1), "--grep", expression, "-o", "json", "--output-fields=MESSAGE"],
        capture_output=True, timeout=12)
    if vals.returncode not in (0, 1) or vals.stderr or len(vals.stdout) > 128 * 1024:
        raise ValueError("bounded host kernel journal unavailable")
    messages = []
    for line in vals.stdout.splitlines():
        row = json.loads(line)
        at = int(row["__REALTIME_TIMESTAMP"]) / 1e6
        if start <= at <= end:
            messages.append((at, row["MESSAGE"]))
    return messages


def classify(start, end, timestamps, cue=None, confirmed=None):
    if confirmed is not None and (cue is None or not cue <= confirmed <= min(end, cue + 55)):
        raise ValueError("operator completion is outside its cue window")
    if cue is not None and not start + 30 <= cue < end:
        raise ValueError("cue is outside candidate observation")
    phases = {"before_cue": 0, "after_cue_before_confirmation": 0, "after_confirmation": 0}
    for timestamp in timestamps:
        if not start <= timestamp <= end:
            raise ValueError("host event is outside candidate observation")
        if cue is None or timestamp < cue:
            phases["before_cue"] += 1
        elif confirmed is None or timestamp < confirmed:
            phases["after_cue_before_confirmation"] += 1
        else:
            phases["after_confirmation"] += 1
    if phases["before_cue"]:
        state = "candidate_usb_before_replug_cue"
    elif confirmed is None:
        state = "replug_completion_unconfirmed"
    elif phases["after_cue_before_confirmation"] or phases["after_confirmation"]:
        state = "candidate_usb_seen_with_operator_confirmed_replug"
    else:
        state = "no_candidate_usb_after_operator_confirmed_replug"
    return {"state": state, "exact_candidate_usb_counts": phases,
            "operator_completion_confirmed": confirmed is not None}


def stage_for(run, phase, binding):
    path = EXP / "operator" / run.name / (phase + ".json")
    if not path.exists():
        return None
    data = load(path)
    if set(data) != {"at", "binding_sha256", "stage"} or data["binding_sha256"] != binding or data["stage"] != phase:
        raise ValueError("operator evidence is not bound to this run and phase")
    return when(data["at"])


def nonce(path):
    key = load(path)["nonce"]
    if not re.fullmatch("[0-9a-f]{32}", key):
        raise ValueError("invalid candidate build identifier")
    return key


def calibrated_port(topology):
    g3 = load(G3 / "final-health.json")["health"]
    if g3["topology_sha256"] != topology:
        raise ValueError("G3 replug observation used a different physical topology")
    old_hit, = journal(run_at(G3, "candidate-result"), run_at(G3, "candidate-observation"),
                       "SerialNumber: y2q-" + nonce(CALIBRATION) + "$")
    match = re.fullmatch(r"usb ([0-9]+-[0-9.]+): SerialNumber: y2q-[0-9a-f]{32}", old_hit[1])
    if match is None:
        raise ValueError("calibration did not identify a USB port")
    return match[1]


def candidate_source(run):
    run = run.resolve(strict=True)
    if run.parent != RUNS or not re.fullmatch(r"run-[0-9]{19}", run.name):
        raise ValueError("comparison run is outside its owner")
    original = load(PREVIOUS / "final-health.json")["health"]
    prepared = load(run / "prepared.json")
    transfer = load(run / "candidate-result.json")
    key = prepared["binding_sha256"]
    pair = EXP / "packaged/pair.json"
    if (prepared["binding"]["preflight"]["topology_sha256"] != original["topology_sha256"] or
        transfer["binding_sha256"] != key or
        transfer["classification"] != "odin_transfer_completed" or transfer["replay_permitted"] is not False or
        transfer["receipt"]["ap"]["sha256"] != load(pair)["archives"]["candidate"]["ap"]["sha256"]):
        raise ValueError("candidate transfer or original topology differs")
    return run, key, when(transfer["at"]), nonce(pair), calibrated_port(original["topology_sha256"])


def same_port_events(start, end, build, port):
    events = journal(start, end, "SerialNumber: y2q-" + build + "$")
    exact = [at for at, line in events if line == f"usb {port}: SerialNumber: y2q-{build}"]
    return exact, len(events) - len(exact)


def before_cue(run):
    run, key, start, build, port = candidate_source(run)
    end = time.time()
    if not start + 30 <= end <= start + 180 - 55 or stage_for(run, "cue", key) is not None:
        raise ValueError("outside the time for the single replug cue")
    exact, other = same_port_events(start, end, build, port)
    return {"state": "candidate_usb_before_replug_cue" if exact else "no_candidate_usb_before_replug_cue",
            "same_port_build_records": len(exact), "other_port_build_records": other}


def collect(run):
    run, key, start, build, port = candidate_source(run)
    evidence = load(run / "candidate-observation.json")
    if evidence["binding_sha256"] != key:
        raise ValueError("candidate observation is not bound to this run")
    end = when(evidence["at"])
    if end - start < 180:
        raise ValueError("incomplete candidate observation")
    end = start + 180
    exact, other = same_port_events(start, end, build, port)
    fact = classify(start, end, exact, stage_for(run, "cue", key), stage_for(run, "completion", key))
    return dict(fact, duration_seconds=end - start, other_port_build_records=other)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--before-cue", action="store_true")
    args = parser.parse_args()
    command = before_cue if args.before_cue else collect
    print(json.dumps(command(args.run), sort_keys=True))
