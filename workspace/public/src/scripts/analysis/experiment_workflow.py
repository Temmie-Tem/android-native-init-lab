#!/usr/bin/env python3
"""Read-only planning and retrospective aid. No device calls or workflow transitions.

Use the target's actual runner for all decisions about eligibility or recovery.
This command only summarizes local records. Never consume its output as a gate.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[5]
SRC = ROOT / "workspace/public/src"
TARGETS = {
    "s22plus": ("GOAL.md", "S22PLUS_FYG8_TARGET_CONTRACT.md"),
    "s20plus": ("GOAL_S20PLUS.md", "S20PLUS_G986N_TARGET_CONTRACT.md"),
    "a90": ("GOAL_A90.md", "A90_TARGET_CONTRACT.md"),
}
CHECKS = {
    "docs": "Check sources, links and bound-file impact. No image build for prose.",
    "decoder": "Recheck retained raw input with a positive and a contradictory case.",
    "candidate": "Identify one changed variable, a discriminating observation and a stop condition.",
    "control": "Map changed authority, transport, recovery and proof consumers before independent review.",
    "handoff": "Reconcile owner, consumed effects, recovery and the unresolved question before selecting work.",
}


def require(value, message):
    if not value:
        raise ValueError(message)


def local(path, parent):
    require(path.is_absolute() and path.is_relative_to(parent) and ".." not in path.parts
            and path.resolve(strict=True) == path, "unexpected local evidence path")
    return path


def digest(path, limit=128 << 20):
    require(path.is_file() and path.stat().st_size <= limit, "missing or oversized file")
    return sha256(path.read_bytes()).hexdigest()


def session_issue(status):
    """Never interpret 'no visible conflict' as proof of non-consumption."""
    if status["open_effect"] is not None or status["unclosed_dispatches"]:
        return "Reconcile the original owner and recovery first. Never reissue."
    if (status["schema"] != "s22plus-autonomous-cycle-status-v1" or
            status["unclosed_dispatches"] != [] or status["log_torn_lines"] != 0):
        return "Resolve incomplete or incompatible session records."
    lease = status["lease"]
    if lease["state"] != "FREE" or lease["owner"] is not None:
        return "Check the existing lease and worker. Age alone cannot transfer ownership."
    if (status["session_contract"] != "ADOPTED" or status["w3_qualification"] != "QUALIFIED"
            or status["adapter_wired"] is not True or status["grant"]["valid"] is not True):
        return "Stay offline and reconcile the session, contract and runner."
    if type(status["remaining_runs_today"]) is not int or status["remaining_runs_today"] <= 0:
        return "Stay offline. Check the existing daily limit."
    latest = status["last_closed"] or {}
    if latest.get("terminal_state") != "ANDROID_CLOSED_HEALTHY" or status["precondition"]["ok"] is not True:
        return "Reconcile the previous closure and health evidence."
    return None


def profile(cycle, owner, m4, seconds, board):
    """Screen the sustained family only, using the actual V1 constants and parser."""
    from mainline.s22plus_soak_h0.twelve import plan
    from mainline.s22plus_wdt_h0.session import sustain
    durations = sorted(set(cycle.SUSTAIN_INIT.values()).intersection(sustain.DURATIONS.values()))
    if board is not None:
        import s22plus_autonomous_inspect_v1 as decoder
        parent = cycle.ROOT / "workspace/private/outputs"
        board = local(board.absolute(), parent)
        require(board.relative_to(parent).parts[0].startswith("s22plus-") and
                board.parts[-2:] == ("build", "board"), "select the exact S22+ board directory")
        meta = cycle.records.read(local(board / "build.json", board))
        require(meta["target"] == "SM-S906N/g0q/FYG8" and meta["vm"] is False, "wrong board")
        image = local(board / "init.cpio.gz", board)
        archive = cycle.records.read_bytes(image, maximum=128 << 20)
        require(sha256(archive).hexdigest() == meta["initramfs"], "archive changed")
        entries, _ = decoder.initramfs_entries(archive)
        rows = [dict(entry, origin="initramfs") for entry in entries]
        observed = {e["name"]: sha256(e["data"]).hexdigest() for e in rows}
        require(len(observed) == len(rows) and all(observed[k] == v for k, v in meta["components"].items()),
                "duplicate or inconsistent archive member")
        names = [k for k, v in cycle.SUSTAIN_MEMBERS.items() if observed.get(k) != v]
        if observed.get("init") not in cycle.SUSTAIN_INIT:
            names.insert(0, "init")
        match = cycle.sustained_profile(rows)
        declared = plan.Plan("full").seconds if meta["cpu"] == "soak12-full" else sustain.DURATIONS.get(meta["cpu"])
        require(type(declared) is int and meta["panel_window"] == declared + 32,
                "unknown sustained profile")
        require(seconds is None or seconds == declared, "proposed duration differs from board")
        seconds = declared
    else:
        names, match = [], None
    require(type(seconds) is int and seconds > 0, "positive service duration required")
    issues = []
    if seconds not in durations:
        issues.append("duration outside the current sustained profiles")
    if seconds >= owner.SERVICE_END // owner.SECOND or seconds >= m4.WATCHDOG_SECONDS:
        issues.append("workload alone reaches a current deadline")
    if board is not None and (names or match != seconds):
        issues.append("sustained component combination differs")
    proposed = {}
    if seconds == plan.Plan("full").seconds:
        proposed = dict(progress_capacity=plan.MAX_STEPS, http_capacity=plan.LAN_LIMIT,
                        host_stop_s=plan.HOST_STOP, operation_s=plan.BUDGET)
        if plan.MAX_STEPS > owner.SESSION_MAX_STEPS or plan.LAN_LIMIT > owner.LAN_LIMIT:
            issues.append("proposed progress or HTTP capacity exceeds the current owner")
    return dict(seconds=seconds, proposed=proposed, current_durations=durations, differences=names, issues=issues,
                checked="local initramfs only" if board else "duration only",
                host_stop_s=owner.SERVICE_END // owner.SECOND, operation_s=m4.WATCHDOG_SECONDS,
                progress_capacity=owner.SESSION_MAX_STEPS, http_capacity=owner.LAN_LIMIT)


def pin_impact(cycle, paths):
    """Direct references in two current S22+ reviews and the operator runbook."""
    root = cycle.ROOT
    bindings = root / "workspace/public/src/device-action/bindings"
    selector = bindings / "s22plus_approved_terminal_persistent_current.json"
    receipt = cycle.records.read(local(selector, bindings))["review"]
    terminal = local(Path(receipt["path"]), bindings)
    require(digest(terminal) == receipt["sha256"] and terminal.stat().st_size == receipt["size"],
            "terminal selection differs")
    tables = {"terminal": terminal, "session": bindings / "s22plus_mainline_autonomous_session_v1_review.json"}
    refs = defaultdict(set)
    refs[selector].add("terminal selector")
    refs[root / cycle.RUNBOOK].add("operator grant")
    for label, table in tables.items():
        refs[table].add(label + " review")
        for item in cycle.records.read(local(table, bindings))["sources"]:
            source = local(root / item["path"], root)
            require(digest(source) == item["sha256"], "bound source drift")
            refs[source].add(label)
    answers = []
    for name in paths:
        path = Path(name)
        require(not path.is_absolute() and ".." not in path.parts and
                not path.is_relative_to("workspace/private") and (root / path).resolve() == root / path, "use a direct repository path")
        answers.append(dict(path=str(path), references=sorted(refs[root / path])))
    return answers


def summarize(rows, attempts):
    """Count preparation calls, actual dispatch records and outcomes separately."""
    runs, prepares = defaultdict(dict), defaultdict(list)
    reviews = Counter()
    for row in rows:
        step, result, key = row["step"], row["result"], row["run_id"]
        if step == "review":
            reviews[row["detail"]["verdict"] if result == "RECORDED" else result] += 1
        if (step, result) not in {("run-start", "STARTED"), ("prepare", "PREPARED"),
                                  ("dispatch", "STARTED"), ("close", "CLOSED_HEALTHY")}:
            continue
        require(key and step not in runs[key], "missing or duplicate run stage")
        runs[key][step] = row
        if step == "prepare":
            prepares[row["detail"]["task"]].append(key)
    paired = 0
    outcomes = Counter()
    for key, run in runs.items():
        if "dispatch" not in run:
            require("close" not in run, "close without dispatch")
            continue
        require("close" in run, "unclosed dispatch in history")
        task = run["prepare"]["detail"]["task"]
        require(run["dispatch"]["detail"]["task"] == task and
                run["run-start"]["unix"] <= run["prepare"]["unix"] <= run["dispatch"]["unix"]
                <= run["close"]["unix"], "inconsistent run")
        outcomes[run["close"]["detail"]["scientific_status"]] += 1
        paired += any("dispatch" not in runs[other] and
                      runs[other]["prepare"]["unix"] < run["prepare"]["unix"] and
                      runs[other]["run-start"]["detail"] == run["run-start"]["detail"]
                      for other in prepares[task])
    failures = Counter()
    vm_seconds = 0
    identities = set()
    for q in attempts:
        identities.add((q["candidate"], q["manifest"]["sha256"], q["ap"]["sha256"]))
        failed = next((a for a in q["steps"] if a["result"] != "PASS"), None)
        require((failed is None) == (q["status"] == "PASS"), "inconsistent attempt")
        if failed:
            failures[failed["name"]] += 1
            for s in q["steps"]:
                if s is failed:
                    break
                if s["cls"] == "vm" and failed["cls"] == "odin":
                    vm_seconds += s["seconds"]
    return dict(rows=len(rows), preparations=sum(map(len, prepares.values())), task_paths=len(prepares),
                dispatched=sum(outcomes.values()), paired_preparations=paired, closed_labels=dict(outcomes),
                review_events=dict(reviews), qualifications=len(attempts), distinct_inputs=len(identities),
                first_failed_stage=dict(failures), vm_seconds_before_odin_failure=round(vm_seconds, 3))


def history(cycle, instance):
    rows, torn = instance.log_rows()
    require(rows and not torn, "incomplete log")
    attempts, seen = [], set()
    for event in rows:
        if event["step"] != "qualify":
            continue
        detail = event["detail"]
        name, n = detail["candidate"], detail["attempt"]
        require(re.fullmatch(r"s22plus-[A-Za-z0-9._-]+", name) and type(n) is int and n > 0 and
                (name, n) not in seen, "invalid attempt reference")
        seen.add((name, n))
        path = instance.outputs / name / "cycle-qualify" / f"attempt-{n:04d}.json"
        q = cycle.records.read(local(path, instance.outputs))
        require((q["schema"], q["candidate"], q["attempt"], q["status"]) ==
                (cycle.QUALIFY_SCHEMA, name, n, event["result"]), "attempt mismatch")
        attempts.append(q)
    return summarize(rows, attempts)


def endurance_next(rows):
    """VM bookkeeping is never a device qualification or a recovery signal."""
    guests = [r for r in rows if r["kind"] == "vm"]
    require(guests and any(r["kind"] == "board" for r in rows), "empty endurance inventory")
    for row in guests:
        if row["state"] not in {"RUNNING", "UNUSED", "VERIFIED"}:
            return "Reconcile the existing VM records for " + row["name"] + ". Never reissue."
    if any(row["state"] == "RUNNING" for row in guests):
        return "Observe the existing isolated VM. Preserve its owner and original evidence."
    for row in sorted(guests, key=lambda item: item["seconds"]):
        if row["state"] == "UNUSED":
            return "Check the isolated VM inputs for " + row["name"] + ". Keep physical execution separate."
    return "Replay the VM evidence and review the unresolved live owner and recovery requirements."


def endurance_inventory(cycle):
    from mainline.s22plus_soak_h0.twelve import endurance, registry
    import s22plus_mainline_m4_v1 as m4
    from mainline.s22plus_wdt_h0 import watchdog_owner as owner
    rows = []
    for name in registry.catalog():
        data = registry.match(name, inspect_ap=False)
        kind, seconds = data["kind"], data["seconds"]
        row = dict(name=name, kind=kind, seconds=seconds, modules=len(data["modules"]))
        if kind == "vm":
            row.update(endurance.status(name), case=data["case"])
        else:
            screen = profile(cycle, owner, m4, seconds, registry.location(name, kind))
            row.update(state="H0_TUPLE_ONLY", v1_differences=screen["differences"], v1_issues=screen["issues"])
        rows.append(row)
    return dict(packages=rows, next_check=endurance_next(rows),
                checked="Local tuple hashes and recorded VM state only. No AP unpack, proof replay or live admission.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, choices=TARGETS)
    parser.add_argument("--change", choices=CHECKS, default="handoff")
    parser.add_argument("--sustain-seconds", type=int, help="proposed V1 CPU duration")
    parser.add_argument("--board", type=Path, help="S22+ sustained build/board under private outputs")
    parser.add_argument("--campaign", help="read a local archived S22+ campaign checkpoint")
    parser.add_argument("--endurance", action="store_true", help="S22+ offline registry and VM handoff")
    parser.add_argument("--history", action="store_true", help="aggregate local S22+ cycle events")
    parser.add_argument("--impact", nargs="+", help="repository paths to check for direct S22+ bindings")
    args = parser.parse_args()
    goal, contract = TARGETS[args.target]
    info = dict(target=args.target, goal=goal, contract="docs/operations/targets/" + contract,
                advisory_only=True, device_authority=False, device_actions=0)
    try:
        require((ROOT / goal).is_file() and (ROOT / info["contract"]).is_file(), "missing target routing")
        if args.target != "s22plus":
            require(not (args.campaign is not None or args.endurance or args.history or args.impact or
                         args.board or args.sustain_seconds is not None),
                    "S22+ options on another target")
            info.update(scope="document routing only, no target state inspected", next_check=CHECKS[args.change])
        else:
            sys.path[:0] = [str(SRC / "scripts/revalidation"), str(SRC)]
            import s22plus_autonomous_cycle_v1 as cycle
            instance = cycle.Cycle()
            require(cycle.ROOT == ROOT, "wrong checkout")
            status = instance.status()
            issue = session_issue(status)
            if not issue:
                # The runner's last_closed() scans all task directories by mtime.
                # A matching pathname is still not proof of a session or its owner.
                path = local(Path(status["last_closed"]["path"]), instance.outputs)
                if not path.parent.parent.name.startswith(cycle.OWNER_PREFIX):
                    issue = "Resolve the latest closure against the selected S22+ owner."
            info.update(as_of=status["time"], session_issue=issue,
                        limitations="Status hint only. Operator hold, worker liveness, closure identity, "
                                    "consumption and live eligibility are not established.")
            if args.impact:
                info["direct_bindings"] = pin_impact(cycle, args.impact)
                if not issue and any(item["references"] for item in info["direct_bindings"]):
                    issue = "Assess the listed bindings before editing. Preserve the current grant and worker."
            if args.campaign is not None:
                require(not (args.endurance or args.board or args.sustain_seconds is not None), "one profile view")
                sys.path[:0] = [str(SRC / "scripts/host_tools"),
                                str(SRC.parents[1] / "private/outputs/s22plus-mainline-loader-h0-20261028-1/python-deps")]
                from s22plus_platform import campaign
                view = campaign.status(args.campaign)
                info["campaign"] = view
                issue = issue or {
                    "RUNNING": "Observe the existing host analysis.",
                    "STOP_REQUESTED": "Keep this host campaign stopped until explicitly resumed.",
                    "CHECKPOINT": "Resume only this host analysis from its saved prefix.",
                    "RECORDED": "Verify the archived evidence before using the results. Keep the handset held."
                }[view["state"]]
            if args.endurance:
                require(not args.board and args.sustain_seconds is None, "use one profile view")
                sys.path.extend([str(SRC / "scripts/host_tools"),
                                 str(SRC.parents[1] / "private/outputs/s22plus-mainline-loader-h0-20261028-1/python-deps")])
                info["endurance"] = endurance_inventory(cycle)
                issue = issue or info["endurance"]["next_check"]
            if args.history:
                info["events"] = history(cycle, instance)
            if args.board or args.sustain_seconds is not None:
                import s22plus_mainline_m4_v1 as m4
                from mainline.s22plus_wdt_h0 import watchdog_owner as owner
                report = profile(cycle, owner, m4, args.sustain_seconds, args.board)
                info["profile"] = report
                if not issue and args.board and (args.board.parent.parent / "session-release.json").exists():
                    issue = "Prior registration exists. Reconcile original owner and consumption. Never reissue."
                if report["issues"] and not issue:
                    issue = "Document the first unsupported capability before further candidate work."
            info["next_check"] = issue or CHECKS[args.change]
    except Exception as error:
        info["next_check"] = "Resolve incomplete local inputs. Do not infer permission or absence of an effect."
        info["error"] = type(error).__name__
        print(json.dumps(info, indent=2))
        return 2
    print(json.dumps(info, indent=2))
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
