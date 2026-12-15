"""Read-only, hash-rooted native receipts. No imports from the retired runner."""
from dataclasses import dataclass
import math
from pathlib import Path
from lab.files import direct, encode, load, read, require, sha
import sensors

TARGET = "SM-S906N/g0q/S906NKSS7FYG8"
HEALTHY = "ANDROID_CLOSED_HEALTHY"
ROOTS = Path(__file__).with_name("anchors.json")
DURATIONS = {25: 180, 26: 360, 27: 360, 28: 360, 31: 360, 32: 610}
EVENTS = ("live_session_start candidate_flash_start candidate_flash_done candidate_boot_ready "
          "rollback_flash_start rollback_flash_done rollback_boot_ready live_session_end").split()


def pinned(ref, limit=2 << 20, inside=None):
    require(set(ref) == {"path", "size", "sha256"} and type(ref["size"]) is int, "invalid pin")
    path = direct(Path(ref["path"]))
    require(inside is None or path.is_relative_to(inside), "foreign owner")
    body = load(path, limit)
    require(len(body) == ref["size"] and sha(body) == ref["sha256"], "pin drift: "+path.name)
    return body


def record(ref, root):
    pinned(ref, inside=root)
    return read(Path(ref["path"]))


def anchor(root, refs):
    for name, digest in refs.items():
        require(sha(load(root/name)) == digest, "reference changed: "+Path(name).name)


def capture(ref, d, index, name):
    require(ref in index, "capture absent from closure")
    cap = record(ref, d)
    require(cap["name"] == name and cap["returncode"] == 0 and cap["timed_out"] is False
            and cap["output_exceeded"] is False and not cap["producer_error_type"], "capture failed")
    for stream in ("stderr", "stdout"):
        ref_stream = cap[stream]
        fn = ref_stream["name"]
        require(Path(fn).name == fn, "nested capture")
        f = direct(Path(ref["path"]).parent/fn)
        data = load(f) if ref_stream["size"] else b""
        require(f.is_file() and f.stat().st_size == ref_stream["size"] == len(data)
                and sha(data) == ref_stream["sha256"], "capture bytes changed")
    return data


def timeline(events, no_proof):
    times = [e["seconds"] for e in events]
    require([e["event"] for e in events] == EVENTS, "timeline sequence")
    unproved = events[3].get("status") == "NOT_PROVED"
    require(unproved == no_proof == (times[3] is None), "candidate boot evidence mismatch")
    ordered = times[:3]+times[4:7] if unproved else times[:7]
    require(
            all(type(s) in (int, float) and math.isfinite(s) for s in ordered+times[7:]) and
            times[0] == 0 and all(a < b for a, b in zip(ordered, ordered[1:])) and
            times[6] <= times[7] and events[-1]["status"] == "DURABLE_SESSION_CLOSE",
            "missing or unordered closure")
    return round((times[6]-times[4])*1000)


def transfers(d, op, index):
    for role, file in (("N", "install-native-first.json"), ("A", "recover-android.json")):
        r = read(d/file)
        launch = record(r["launch"], d)
        require(r["completed"] is True and r["action"] == "transfer" and
                r["role"] == launch["role"] == role and launch["ap"] == op[role]["ap"]
                and launch["member"] == op[role]["member"], "transfer identity")
        raw = capture(r["raw"], d, index, "odin")
        require(raw.count(b"boot.img.lz4") == 1 and raw.endswith(b"(100%)\rClose Connection\n"),
                "incomplete transfer")


def check_health(d, terminal, op, task, index):
    result = record(terminal["terminal_result"], d)
    require(result["action"] == "health", "missing health")
    health = record(result["health"], d)
    require(health["target"] == task["lane"]["target"] == TARGET and
            health["rooted_android_health"] is True and
            health["partition_sha256"] == op["A"]["partition_sha256"] and
            len(health["captures"]) == 7 and
            all(health[k+"_sha256"] == sha(task["target"][k].encode()) for k in ("serial", "topology")),
            "original Android or target mismatch")
    for i, ref in enumerate(health["captures"]):
        require(capture(ref, d, index, f"{i:02d}-health"), "empty health evidence")


def measurement(d, terminal, op, seconds, table):
    w = d/"io-mainline-evidence/watchdog"
    main = terminal["mainline"]
    obs = main["observation"]
    proof = record(obs["receipt"], d)["proof"]
    require(encode(proof) == encode(obs["proof"]) and proof["variant"] == "SESSION"
            and proof["status"] == main["status"] == "AUTHENTICATED_SESSION_CANDIDATE"
            and main["watchdog_permits_consumed"] == 1, "owner receipt")
    owner, consumed, done = [read(w/(x+".json")) for x in ("owner", "consumed", "done")]
    frame = record(proof["idle_report"], w)
    stamps = proof["progress_acknowledgements"]
    require(owner["operation"] == terminal["operation_record"] and owner["grant"] == op["grant"]
            and owner["runner_task"] == op["task"] and owner["lan_seconds"] == seconds and
            owner["task"] == consumed["task"] and owner["image"] == consumed["image"] and
            consumed["boot"] == proof["permitted_boot"] == main["watchdog_permitted_boot"]
            and consumed["context"] == frame["context"] and
            done["steps"] == frame["steps"] == len(stamps) and
            consumed["at"] < stamps[0] < stamps[-1] < frame["at"] < done["at"], "sensor owner")
    for i, stamp in enumerate(stamps):
        require(read(w/f"step-{i:02x}.json") == dict(step=i, at=stamp, decision="CONT")
                and (not i or stamp > stamps[i-1]), "watchdog step")
    return sensors.decode(bytes.fromhex(frame["raw"]), seconds, len(stamps), table)


@dataclass(frozen=True)
class Historical:
    task_sha256: str
    original: dict
    binding: dict
    result: dict


def replay(outputs, number, table):
    refs = read(ROOTS)["history"][str(number)]
    q = outputs/f"s22plus-autonomous-run-h0-20261214-{number}/task-1"
    d = q/"operation-0001"
    anchor(q, refs)
    closed = read(q/"closed.json")
    end = record(closed["current_android_terminal"], d)
    op = record(end["operation_record"], d)
    task = record(closed["task"], q)
    main = end["mainline"]
    require(closed["terminal_state"] == end["terminal_state"] == HEALTHY and
            end["operation"] == "mainline-ram" and end["terminal_step"] == "recovery-health" and
            closed["recovered"] is end["recovered"] is end["research_closed"] is True and
            main["original_a_return_proved"] is True and main["replay_authorized"] is False and
            closed["original_A_transfers_total"] == closed["original_N_transfers_total"] == 1 and
            op["grant"] == end["grant"] == closed["grant"] and op["task"] == closed["task"] and
            end["operation_sha256"] == end["operation_record"]["sha256"] and
            all(task[k] == op[k] for k in ("A", "N")), "owner or terminal mismatch")
    delta = timeline(record(closed["canonical_timeline"], q)["events"], closed["scientific_status"] == "NO_PROOF")
    index = [x["receipt"] for x in record(closed["raw_captures"], q)["captures"]]
    transfers(d, op, index)
    check_health(d, end, op, task, index)
    result = dict(source="HISTORICAL_ONLY", ordinal=number, closure=refs["closed.json"],
                  android_healthy=True, return_ms=delta, health_captures=7,
                  a_dispatched_automatically=main.get("automatic_original_a_dispatched") is True,
                  science=closed["scientific_status"], measurement=None)
    if number in DURATIONS:
        result["measurement"] = measurement(d, end, op, DURATIONS[number], table)
    return Historical(closed["task"]["sha256"], op["A"],
                      dict(target=task["target"], lane=task["lane"]), result)
