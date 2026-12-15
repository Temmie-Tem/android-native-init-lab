"""Read an anchored, closed FYG8 cohort and independently reduce its raw evidence.

Never import archived source. The stored review closes over the old owner. The
current read-only proof decoder must reproduce its signed observation exactly.
"""
import ast
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import re

import s22plus_autonomous_cycle_v1 as cycle
import s22plus_mainline_m4_v1 as m4
import s22plus_autonomous_inspect_v1 as decode
from s22plus_native_records_v3 import canonical, pin, read, read_bytes, verify
from mainline.s22plus_wdt_h0 import watchdog_owner as owner
from mainline.s22plus_wdt_h0.session import cpu_report, idle_report, service_metrics, sustain

HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "reference.json"
TARGET = "SM-S906N/g0q/FYG8"
AUTH = "AUTHENTICATED_SESSION_CANDIDATE"
HEALTHY = "ANDROID_CLOSED_HEALTHY"
OWNER_PATH = "workspace/public/src/mainline/s22plus_wdt_h0/watchdog_owner.py"
LIMIT = 128 << 20
OPTIONS = ("idle_mode", "performance", "cpu", "panel_window", "panel_power")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def identity(value):
    return digest(canonical(value))


def reference():
    data = read(REFERENCE)
    need(data["schema"] == "s22plus-offline-reference-v1" and data["target"] == TARGET,
         "unrecognized reference")
    return data


def bound(receipt, path, maximum=2 << 20):
    need(receipt["path"] == str(path) and verify(receipt, maximum=maximum) == path,
         "misplaced receipt")
    return path


def single(rows, step, result):
    items = [r for r in rows if r["step"] == step and r["result"] == result]
    need(len(items) == 1, "duplicate or absent lifecycle stage")
    return items[0]


def cohort():
    """Use the sealed historical interval, independent of later ledger growth."""
    repo = cycle.Cycle()
    rows, torn = repo.log_rows()
    need(not torn, "torn cycle log")
    expected = reference()["archive"]
    events = defaultdict(list)
    for r in rows:
        events[r["run_id"]].append(r)
    cases, roots, anchors, selected = [], set(), [], set()
    for r in rows:
        if (r["step"], r["result"]) != ("dispatch", "STARTED") or not (
                expected["first"] <= r["unix"] <= expected["last"]):
            continue
        selected.add(r["run_id"])
        group = events[r["run_id"]]
        start, prep, transfer, close = (single(group, *a) for a in (
            ("run-start", "STARTED"), ("prepare", "PREPARED"), ("dispatch", "STARTED"),
            ("close", "CLOSED_HEALTHY")))
        need(start["unix"] < prep["unix"] < transfer["unix"] < close["unix"] and
             prep["detail"]["task"] == transfer["detail"]["task"], "unpaired dispatch")
        task = Path(transfer["detail"]["task"])
        root = task.parent
        closed = root / "closed.json"
        need(task.name == "task.json" and root.parent.parent == repo.outputs and
             re.fullmatch(r"s22plus-autonomous-run-h0-[0-9]{8}-[0-9]+/task-1", str(root.relative_to(repo.outputs)))
             and root not in roots and close["detail"]["closed"] == str(closed), "wrong owner")
        roots.add(root)
        seal = pin(closed)["sha256"]
        anchors.append(seal)
        candidate = start["detail"]["candidate"]
        attempt = start["detail"]["qualification"]
        need(re.fullmatch(r"s22plus-session-[a-z0-9-]+", candidate) and
             type(attempt) is int and attempt > 0, "invalid candidate")
        prior = [x["result"] for x in group if x["step"] == "close" and x["unix"] < close["unix"]]
        cases.append(dict(index=len(cases)+1, root=root, seal=seal, base=repo.outputs/candidate,
                          attempt=attempt, prior=prior, label=close["detail"]["scientific_status"],
                          markers=[x["result"] for x in group if x["step"] == "observe"]))
    need(anchors and identity(anchors) == expected["closures_sha256"], "cohort does not match frozen closures")
    check_lifecycle(rows, selected, expected["lifecycle_sha256"])
    for case in cases:
        case["registration"] = pin(case["base"] / m4.SESSION_REGISTRATION)["sha256"]
    need(identity([c["registration"] for c in cases]) == expected["registrations_sha256"],
         "historical registrations changed")
    return cases


def check_lifecycle(rows, selected, expected):
    need(identity([r for r in rows if r["run_id"] in selected]) == expected,
         "dispatch, observation or early closure history changed")


def registration(case, delivery):
    base = case["base"]
    need(pin(base / m4.SESSION_REGISTRATION)["sha256"] == case["registration"], "registration changed")
    release = m4.registration(delivery)
    attempt = base / "cycle-qualify" / f"attempt-{case['attempt']:04d}.json"
    need(release["owner"] == str(case["root"].parent.relative_to(cycle.ROOT)), "wrong release owner")
    bound(release["denylist_review"], base / "denylist-review.json")
    q = read(bound(release["qualification"], attempt))
    need(release["ap"] == q["ap"]["sha256"] and release["delivery"] == delivery,
         "registration receipt mismatch")
    return q


def source_profile(root, closed, catalog):
    """Bind the retained review, including its actual owner source, never today's review."""
    snapshot = read(bound(closed["source_snapshot"], root / "source-snapshot.json"))
    need(snapshot["task"] == closed["task"] and snapshot["review"] == closed["source_binding"],
         "incorrect source snapshot")
    records = {}
    for pair in snapshot["sources"]:
        original, copy = pair["original"], pair["retained"]
        key = Path(original["path"]).relative_to(cycle.ROOT)
        need(".." not in key.parts and str(key) not in records and
             dict(copy, path=original["path"]) == original, "misbound source")
        records[str(key)] = bound(copy, root / "source-snapshot" / key)
    review_key = str(Path(snapshot["review"]["path"]).relative_to(cycle.ROOT))
    review = read(records.pop(review_key))
    expected = {r["path"]: r for r in review["sources"]}
    need(review["verdict"] == "PASS_GO" and len(expected) == len(review["sources"]) and
         expected.keys() == records.keys(), "reviewed set differs")
    for path, file in records.items():
        need(dict(pin(file), path=path) == expected[path], "retained review mismatch")
    source = read_bytes(records[OWNER_PATH])
    version = digest(source)
    need(version in catalog["consumers"], "unrecognized historical consumer")
    # Read declarations as data. Never import or eval an old module.
    values = {s.targets[0].id: ast.unparse(s.value) for s in ast.parse(source).body
              if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)}
    need(values.get("SESSION_MAX_STEPS") == "256" and values.get("SERVICE_END") == "780 * SECOND",
         "unknown historical timing")
    kind = ("prefix" if "LAN_PREFIX" in values else "paced" if b"min_period_ns=interval" in source
            else "legacy" if "LAN_BYTES" in values else "local")
    need(kind == catalog["consumers"][version] and
         (kind == "local" or values.get("LAN_LIMIT") == "65536"), "undeclared host variant")
    return version, kind


def guest(board, runtime, catalog):
    info = read(board / "build.json")
    need(info["vm"] is False and info["target"] == TARGET and
         set(runtime) == set(info["components"]) | {"kernel", "dtb", "initramfs"} and
         runtime["kernel"] == info["kernel"] and runtime["dtb"] == info["board_dtb"], "wrong carrier")
    ram = read_bytes(board / "init.cpio.gz", maximum=LIMIT)
    need(digest(ram) == runtime["initramfs"] == info["initramfs"], "changed archive")
    entries, _ = decode.initramfs_entries(ram)
    members = {e["name"]: digest(e["data"]) for e in entries}
    need(len(members) == len(entries) and
         all(members[k] == v == runtime[k] for k, v in info["components"].items()), "component mismatch")
    key = identity(dict({k: v for k, v in runtime.items() if k != "initramfs"}, lease=members.get("network/lease")))
    need(key in catalog["guests"], "unknown analysis tuple")
    spec = catalog["guests"][key]
    need({k: info[k] for k in OPTIONS if k in info} == {k: v for k, v in spec.items() if k != "family"},
         "declared guest options changed")
    return key, spec


def resolve(case):
    root, base = case["root"], case["base"]
    closed_file = root / "closed.json"
    need(pin(closed_file)["sha256"] == case["seal"], "closure changed")
    cl = read(closed_file)
    task = read(bound(cl["task"], root / "task.json"))
    op = root / "operation-0001"
    request = read(bound(cl["operation"], op / "operation.json"))
    terminal = read(bound(cl["current_android_terminal"], op / "terminal.json"))["mainline"]
    need(cl["schema"] == "s22plus-comparison-task-closed-v1" and
         task["schema"] == "s22plus-mainline-task-v1" and request["schema"] == "s22plus-native-session-v3"
         and request["task"] == cl["task"] and request["grant"] == cl["grant"] and
         request["N"] == task["N"] and task["review"] == cl["source_binding"] and
         task["operations"] == ["mainline-ram"] and task["seconds"] == 2100, "not the retained operation")
    need(cl["terminal_state"] == HEALTHY and cl["original_A_transfers_total"] == cl["original_N_transfers_total"] == 1
         and terminal["original_a_return_proved"] is True and terminal["replay_authorized"] is False and
         cl["scientific_status"] == case["label"] == terminal["status"], "ambiguous closure")
    catalog = reference()
    version, kind = source_profile(root, cl, catalog)
    d = read(bound(task["N"]["qualification"], base / "delivery.json"))
    q = registration(case, task["N"]["qualification"])
    manifest = base / "cycle-candidate.json"
    bundle = read(manifest)
    ap = base / "build/board/AP.tar.md5"
    for what, path in (("manifest", manifest), ("ap", ap)):
        ref = q[what]
        need(cycle.ROOT / ref["path"] == path and
             digest(read_bytes(path, maximum=LIMIT)) == ref["sha256"], "qualification input drift")
    need(q["schema"] == cycle.QUALIFY_SCHEMA and q["status"] == "PASS" and
         q["attempt"] == case["attempt"] and q["candidate"] == bundle["candidate_id"] == base.name and
         q["ap"]["sha256"] == task["N"]["ap"]["sha256"] == bundle["ap_sha256"] and
         d["ap"] == task["N"]["ap"] and d["ap"]["path"] == str(ap) and
         d["runtime_sources"] == task["N"]["runtime_sources"] and owner.variant_of(d) == "SESSION",
         "product or historical candidate differs")
    runtime = {k: v["sha256"] for k, v in d["runtime_sources"].items()}
    key, spec = guest(base / "build/board", runtime, catalog)
    need(owner._idle_mode(d) == spec.get("idle_mode") and owner._performance(d) == spec.get("performance")
         and owner._lan_profile(d) == sustain.DURATIONS.get(spec.get("cpu")), "existing reader differs")
    evidence = op / "io-mainline-evidence"
    folder = evidence / owner.FOLDER
    meta = read(folder / "owner.json")
    need(meta["runner_task"] == cl["task"] and meta["grant"] == cl["grant"] and
         meta["image"] == runtime["initramfs"] and meta["variant"] == "SESSION", "different boot owner")
    result = dict(index=case["index"], profile=spec, composition=key, init=runtime["init"],
                  task=cl["task"]["sha256"], operation=cl["operation"]["sha256"], closure=case["seal"],
                  ap=q["ap"]["sha256"], qualification=identity(q), registration=case["registration"],
                  delivery=task["N"]["qualification"]["sha256"], producer=version, host_variant=kind,
                  initial_close=case["prior"], terminal=HEALTHY, label=case["label"],
                  auto_transfer=terminal.get("automatic_original_a_dispatched") is True,
                  auto_recovery=cl["automatic_recovery_proved"], markers=case["markers"])
    if result["label"] == "NO_PROOF":
        need(terminal.get("observation") is None and not any((folder / f).exists() for f in
             ("consumed.json", "done.json", "idle.json", "lan-intent.json")), "conflicting negative")
        return dict(result, claims={"session": "NO_PROOF"}, proof="NO_OBSERVATION")
    need(result["label"] == AUTH, "unrecognized session label")
    observation = terminal["observation"]
    saved = read(bound(observation["receipt"], evidence / "m4-result.json"))
    proof = owner.proof(None, request, d, evidence)
    need(canonical(saved["proof"]) == canonical(proof) == canonical(observation["proof"]) and
         proof["status"] == AUTH and proof["session_end"] == "DISARMED", "archived proof differs")
    claims = measurements(folder, spec, proof, kind)
    return dict(result, proof="REPRODUCED", boot=digest(proof["permitted_boot"].encode()),
                evidence=observation["receipt"]["sha256"], claims=claims)


def lan_claim(folder, cpu, kind, pins):
    """Failed requests are evidence of a stop, never completed throughput."""
    need(set(pins) == {"lan-intent.json", "lan-result.json"}, "missing LAN evidence")
    req, res = (read(bound(pins[f], folder / f)) for f in ("lan-intent.json", "lan-result.json"))
    permit = read(folder / "consumed.json")
    seconds = sustain.DURATIONS[cpu["case"]]
    size = sustain._body_bytes(req, res, seconds)
    expected = digest(permit["boot"].encode() + b"\n" + b"Z" * (size-37))
    need(req["context"] == res["context"] == permit["context"] and
         req["image"] == permit["image"] and req["step"] == res["step"] == cpu["first_step"]+1 and
         req["expected"] == expected and req["seconds"] == seconds, "wrong LAN identity")
    need(kind in ("legacy", "paced", "prefix") and
         all(("min_period_ns" in r) == (kind != "legacy") and
             ("response_bytes" in r) == (kind == "prefix") for r in (req, res)), "wrong host protocol")
    if kind != "legacy":
        need(req["min_period_ns"] == res["min_period_ns"] == (250000000 if seconds > 180 else 0),
             "incorrect pacing")
    result = dict(response_bytes=size, min_period_ns=req.get("min_period_ns"), records=identity(pins))
    if res["status"] == "INCOMPLETE":
        need(res["error"] == "TimeoutError" and "samples" not in res and
             type(res["count"]) is int and 0 <= res["count"] < 65536, "invalid failed series")
        return dict(result, status="INCOMPLETE", reason="TimeoutError")
    summary = sustain.lan(folder, cpu)
    bins = summary["mbps_per_10s"]
    need(len(bins) == summary["seconds"]//10 >= 12, "invalid observation window")
    return dict(result, status="MEASURED", samples=res["samples"]["sha256"],
                worst_10s=min(bins), first_60s=round(sum(bins[:6])/6, 4),
                last_60s=round(sum(bins[-6:])/6, 4),
                **{k: summary[k] for k in ("seconds", "mbps", "p95_ms", "requests")})


def window_check(active):
    """Descriptive sensitivity only. Slots start at 1, ties use earlier slots first."""
    need(len(active) == 52 and all(type(n) is int and n > 0 for n in active), "wrong HTTP window")
    worst = sorted(range(len(active)), key=lambda i: (-active[i], i))
    top = sorted(i+1 for i in worst[:3])
    leave_out = [service_metrics.distribution(active[:i] + active[i+5:])["p95"] for i in range(48)]
    return dict(worst_slots=top, third_tied=active[worst[2]] == active[worst[3]],
                span_s=top[-1]-top[0], leave5_min_us=min(leave_out), leave5_max_us=max(leave_out),
                windows=len(leave_out))


def measurements(folder, spec, proof, kind):
    from mainline.s22plus_root_handoff_h0 import panel_off
    from mainline.s22plus_wdt_h0.session import panel_power
    claims = {"session": proof["session_end"]}
    if "panel_report" in proof:
        data = bytes.fromhex(read(bound(proof["panel_report"], folder / "panel-r4.json"))["raw"])
        if "panel_power" in spec:
            result = panel_power.decode(data, spec["panel_power"])
            claims["resource_profile_status"] = result["status"]
            panel = result["panel"]
        else:
            panel = panel_off.decode(data, 1)
        claims["panel_commands"] = panel.get("outcome", "UNCONFIRMED")
        claims["panel_visual"] = "NOT_IN_MACHINE_EVIDENCE"
    if "idle_report" not in proof:
        need(not spec.get("idle_mode"), "missing sample")
        return claims
    frame = read(bound(proof["idle_report"], folder / "idle.json"))
    raw, steps = bytes.fromhex(frame["raw"]), frame["steps"]
    case = spec.get("cpu")
    if case in sustain.DURATIONS:
        cpu = sustain.measurement(raw, case, steps)
        claims["cpu"] = {k: cpu[k] for k in ("status", "elapsed_s", "peak_c", "mean_mps", "drift_pct")}
        claims["lan"] = lan_claim(folder, cpu, kind, proof["lan_observations"])
    elif case:
        result = cpu_report.measurement(raw, case, steps)
        cpu = result["cpu"]
        claims["cpu"] = {k: cpu[k] for k in ("status", "error", "stop_ms", "governor_calls", "restores")}
        if cpu["status"] == "MEASURED" and "http_us" in cpu:
            seconds = {"service48": 48, "service52": 52, "little52": 52}[case]
            window = cpu["samples"][1:-1]
            need(len(window) == 1+seconds//2 and len(cpu["http_us"]) == 78, "incomplete service")
            active = cpu["http_us"][11:11+seconds]
            web = service_metrics.distribution(active)
            if seconds == 52:
                claims["tail"] = window_check(active)
            claims["cpu"].update(mean_mps=round(service_metrics.rate(window), 3), seconds=seconds)
            claims["http_local"] = dict(scope="unix_socket", p95_us=web["p95"], max_us=web["max"],
                                        median_us=web["median"], requests=web["n"])
    else:
        if spec.get("performance"):
            result = idle_report.decode_performance(raw, spec["performance"], steps)
            claims["performance"] = result["status"]
            result = result["idle"]
        else:
            result = idle_report.decode(raw, spec["idle_mode"], steps)
        claims["idle"] = {k: result[k] for k in ("status", "deep_cpus", "deep_core_time_percent", "rejected")
                          if k in result}
    return claims
