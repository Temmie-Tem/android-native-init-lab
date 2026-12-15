"""Typed analysis of existing records. No commands, driver flags or device route in a recipe."""
from collections import Counter
import re

from .archive import HERE, TARGET, identity, need, read, reference

DEFAULT = HERE / "studies.json"
# Field, unit, preferred direction. A zero direction denotes a descriptive observation.
METRICS = {
    "work": ("cpu.mean_mps", "Miter/s", 1),
    "http_p95": ("http_local.p95_us", "us", -1),
    "http_median": ("http_local.median_us", "us", -1),
    "http_max": ("http_local.max_us", "us", -1),
    "tail_span": ("tail.span_s", "s", 0),
    "omit5_min": ("tail.leave5_min_us", "us", 0),
    "omit5_max": ("tail.leave5_max_us", "us", 0),
    "cpu_drift": ("cpu.drift_pct", "%", 0),
    "lan_rate": ("lan.mbps", "Mbps", 0),
    "lan_worst_10s": ("lan.worst_10s", "Mbps", 0),
    "lan_first_60s": ("lan.first_60s", "Mbps", 0),
    "lan_last_60s": ("lan.last_60s", "Mbps", 0),
    "residency": ("idle.deep_core_time_percent", "%", 0),
    "idle_rejections": ("idle.rejected", "count", 0),
    "release": ("resource_profile_status", "status", 0),
    "cpu_completion": ("cpu.status", "status", 0),
    "stop_time": ("cpu.stop_ms", "ms", 0),
}
FAMILIES = {
    "service": ("cpu", {"work", "http_p95", "http_median", "http_max",
                        "tail_span", "omit5_min", "omit5_max"}),
    "sustain": ("cpu", {"work", "lan_rate", "cpu_drift", "lan_worst_10s", "lan_first_60s", "lan_last_60s"}),
    "idle": ("idle_mode", {"residency", "idle_rejections"}),
    "display": ("panel_power", {"release"}),
    "dvfs": ("cpu", {"cpu_completion", "stop_time"}),
}
STATES = {"MIXED", "PARTIAL", "NO_EVIDENCE", "PROTECTIVE_STOP", "OBSERVED", "NOT_COMPARABLE"}


def compile_plan(source):
    need(type(source) is dict and set(source) == {"schema", "target", "studies"} and
         source["schema"] == "s22plus-host-study-v1" and source["target"] == TARGET, "host study schema")
    items = source["studies"]
    need(type(items) is list and 0 < len(items) <= 64, "invalid study count")
    guests = reference()["guests"]
    compiled = {}
    for item in items:
        required = {"id", "family", "axis", "arms", "metrics"}
        need(type(item) is dict and set(item) in (required, required | {"when"}), "unexpected study fields")
        name, family = item["id"], item["family"]
        need(type(name) is str and re.fullmatch("[a-z][a-z0-9-]{0,39}", name) and
             name not in compiled and type(family) is str and family in FAMILIES, "study id or family")
        axis, allowed = FAMILIES[family]
        need(axis == item["axis"], "unregistered axis")
        for key in ("arms", "metrics"):
            values = item[key]
            need(type(values) is list and values and all(type(v) is str for v in values) and
                 len(set(values)) == len(values), "duplicate or invalid study value")
        need(set(item["metrics"]) <= allowed, "unknown metric for this family")
        if set(item["metrics"]) & {"tail_span", "omit5_min", "omit5_max"}:
            need(set(item["arms"]) <= {"service52", "little52"}, "tail study needs 52 s")
        groups = {arm: sorted(k for k, g in guests.items() if g["family"] == family and g[axis] == arm)
                  for arm in item["arms"]}
        need(all(groups.values()), "unregistered arm")
        if "when" in item:
            trigger = item["when"]
            need(type(trigger) is dict and set(trigger) == {"id", "state"} and
                 type(trigger["id"]) is str and trigger["id"] in compiled and
                 type(trigger["state"]) is str and trigger["state"] in STATES, "invalid predecessor")
        compiled[name] = dict(item, combinations=groups)
    return list(compiled.values())


def sample(row, metric):
    fields = METRICS[metric][0].split(".")
    value = row["claims"]
    for field in fields:
        if type(value) is not dict or field not in value:
            if row["label"] == "NO_PROOF":
                return None, "NO_PROOF"
            parent = row["claims"].get(fields[0])
            return None, parent.get("status", "MISSING") if isinstance(parent, dict) else "MISSING"
        value = value[field]
    if metric.startswith("lan_") and row["claims"]["lan"]["status"] != "MEASURED":
        return None, "INCOMPLETE"
    if metric == "stop_time" and row["claims"]["cpu"]["status"] != "STOPPED":
        return None, "NOT_STOPPED"
    return value, None


def contrast(item, chosen, metrics):
    # Only this matched 52 s pair supports a descriptive cross-arm delta.
    if item["family"] != "service" or set(item["arms"]) != {"little52", "service52"}:
        return {}, "OBSERVED"
    if len(chosen) != 2 or len({row["producer"] for row in chosen}) != 1:
        return {}, "NOT_COMPARABLE"
    for row in chosen:
        if (row["claims"]["http_local"]["scope"] != "unix_socket" or
                row["claims"]["http_local"]["requests"] != 52 or row["claims"]["cpu"]["seconds"] != 52):
            return {}, "NOT_COMPARABLE"
    changes, preferences = {}, set()
    a, b = item["arms"]
    for name, m in metrics.items():
        if METRICS[name][2] == 0:
            continue
        left, right = (m["values"][arm][0]["value"] for arm in (a, b))
        need(left > 0 and right > 0, "invalid service values")
        changes[name] = round((right/left-1)*100, 3)
        if left != right:
            preferences.add((right-left)*METRICS[name][2] > 0)
    return changes, "MIXED" if len(preferences) == 2 else "OBSERVED"


def evaluate(item, rows, prior):
    trigger = item.get("when")
    if trigger and prior[trigger["id"]]["state"] != trigger["state"]:
        return dict(id=item["id"], state="SKIPPED", when=trigger)
    metrics, selected = {}, {}
    missing = False
    for metric in item["metrics"]:
        values = {a: [] for a in item["arms"]}
        excluded = []
        for arm, keys in item["combinations"].items():
            for row in rows:
                if row["composition"] not in keys:
                    continue
                selected[row["index"]] = row
                value, error = sample(row, metric)
                if error:
                    excluded.append(dict(index=row["index"], reason=error))
                    missing |= error != "NOT_STOPPED"
                    continue
                # Each point retains its host variant and exact record index. Never pool LAN arms.
                entry = dict(index=row["index"], value=value, host=row["host_variant"])
                if metric.startswith("lan_"):
                    lan = row["claims"]["lan"]
                    need(lan["status"] == "MEASURED" and lan["samples"] and lan["seconds"] > 0,
                         "LAN metric without verified coverage")
                    entry.update(bytes_per_response=lan["response_bytes"], period_ns=lan["min_period_ns"],
                                 overlap_s=lan["seconds"])
                values[arm].append(entry)
        metrics[metric] = dict(unit=METRICS[metric][1], values=values, excluded=excluded)
    chosen = list(selected.values())
    changes = {}
    if not any(any(m["values"].values()) for m in metrics.values()):
        state = "NO_EVIDENCE"
    elif any(r["claims"].get("cpu", {}).get("status") == "STOPPED" for r in chosen):
        state = "PROTECTIVE_STOP"
    elif missing or any(not v for m in metrics.values() for v in m["values"].values()):
        state = "PARTIAL"
    else:
        changes, state = contrast(item, chosen, metrics)
    return dict(id=item["id"], state=state, metrics=metrics, arms=item["arms"],
                second_vs_first_pct=changes, evidence=identity(chosen), descriptive_only=True)


def report(rows, outcomes):
    need(all(len({r[key] for r in rows}) == len(rows) for key in ("task", "operation", "ap", "closure")),
         "reused identity")
    boots = [r["boot"] for r in rows if r["proof"] == "REPRODUCED"]
    need(len(set(boots)) == len(boots), "duplicate authenticated boot")
    return dict(closed_runs=len(rows), authenticated_boots=len(boots), no_observation=len(rows)-len(boots),
                initial_interruptions=sum(bool(r["initial_close"]) for r in rows),
                auto_transfers=sum(r["auto_transfer"] for r in rows),
                recovery_proven=sum(r["auto_recovery"] is True for r in rows),
                terminal=dict(Counter(r["terminal"] for r in rows)),
                observations=identity(rows), outcomes=outcomes)


def questions(plan, outcomes):
    """Only queue questions that identify a gap. No device-side procedure or capability."""
    issues = []
    seen = set()
    for item in plan:
        result = outcomes[item["id"]]
        state = result["state"]
        if state == "MIXED":
            reason, change = ("order_effect", "Check the reversed order at matched entry conditions. "
                              "A sign reversal changes the interpretation of the throughput and latency tradeoff.")
        elif state in {"PARTIAL", "NO_EVIDENCE"}:
            reason, change = ("coverage", "Separate unsupported observations by host protocol. "
                              "Only verified continuous overlap would fill a missing LAN window."
                              if item["family"] == "sustain" else "Identify the missing source before comparing arms.")
        elif state == "NOT_COMPARABLE":
            reason, change = "incompatible", "Resolve workload or producer differences before computing a delta."
        elif state == "PROTECTIVE_STOP":
            reason, change = "stop", "Retain the stop. Compare lower existing load records without escalating load."
        else:
            continue
        key = (reason, item["family"])
        if key in seen:
            continue
        seen.add(key)
        issues.append(dict(id=identity([reason, result]), study=item["id"], reason=reason, question=change))
    return issues
