"""Prepare the single reviewed FYG8 V2 task or rederive receipts. No device transport."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[6]
SRC = ROOT/"workspace/public/src"
sys.path[:0] = [str(SRC), str(SRC/"scripts/revalidation"), str(SRC/"scripts/host_tools")]
import s22plus_mainline_m4_v1 as m4
import s22plus_mainline_task_v1 as tasks
import s22plus_mainline_terminal_v1 as entry
from consumed_candidate_registry_v1 import require_no_f1_owner
from s22plus_approved_terminal_tasks_v1 import verify_bridge
from s22plus_native_records_v3 import Journal, pin, publish, read, require, verify

def registration(study):
    version = {"pilot":m4.V2_PILOT,"loss":m4.V2_LOSS,**m4.V2_DATA}.get(study)
    require(version is not None and version in m4.V2_ATTENDED, "unregistered V2 study")
    if study == m4.attended_registry.BV2_ID:
        require(not m4.attended_registry.pending_bv2(ROOT)["missing"], "pending BV2-30M")
    elif version in m4.SOAK.values():
        require(version.previous and m4.attended_registry.soak_adopted(ROOT),
                "pending SK02 adoption or run 1 closure")
    verify_bridge(ROOT)
    base = ROOT/version.owner
    require(base.parent == ROOT/"workspace/private/outputs" and base.resolve()==base, "indirect V2 owner")
    return version, base


def expected_seconds(version):
    if version in m4.BV2.values():
        return m4.attended_registry.BV2_GRANT
    return m4.attended_registry.SOAK_GRANT if version in m4.SOAK.values() else 2100


def prepare(study="pilot"):
    from s22plus_autonomous_cycle_v1 import H0Backend
    version, base = registration(study)
    folder = base/"task-1"
    require_no_f1_owner(ROOT)
    require(not base.exists() and not base.is_symlink(), "owner directory already exists")
    previous = ROOT/version.previous_owner/"task-1"
    image = m4.image_for(ROOT, version)
    m4.binding(ROOT, image, artifact_bytes=True)
    m4.verify_predecessor(ROOT, base, pin(previous/"closed.json"), version)
    tasks.capability(ROOT, image=image)
    require(not tasks.session_image(image) and tasks.task_seconds(image,tasks.profile) ==
            expected_seconds(version),
            "unexpected approval mode")
    base.mkdir(mode=0o700)
    publish(base/"candidate.json", image)
    receipt = tasks.prepare(ROOT, folder, base/"candidate.json", previous/"task.json")
    H0Backend(ROOT).connector_preparation(base, receipt, previous/"closed.json")
    (base/"v2-journal").mkdir(mode=0o700)
    return inspect(study)


def inspect(study="pilot", *, readiness=False):
    version, base = registration(study)
    folder = base/"task-1"
    require_no_f1_owner(ROOT)
    bound = entry.bundle(ROOT, base, current=True)
    task = read(verify(bound["task"]))
    require(task["recovery_mode"] == "attended" and task["operations"] == ["mainline-ram"] and
            task["seconds"] == expected_seconds(version)
            and task["operation_budget"] == 1 and tasks.needs_properties(task)
            and task["N"] == m4.image_for(ROOT, version) and
            all(not (base/path).exists() for path in ("session-approval.json", "operator-approval.json",
                "task-1/grant.json", "task-1/operation-0001")), "not a fresh attended task")
    status = dict(state="PREPARED_NOT_AUTHORIZED", authority=False, task=bound["task"]["sha256"])
    if readiness:
        rows = Journal(folder/"journal").rows()
        require(rows and rows[-1]["event"] == "readiness-complete", "need completed foreground D0")
        result = tasks.validate_readiness(task, rows[-1]["data"]["result"], bound["task"], fresh=True)
        properties = read(verify(result["session_properties"]))
        health = read(verify(result["health"]))
        require(health["rooted_android_health"] is True and len(health["captures"]) == 7 and
                tasks.target.session_precondition(properties), "foreground checks failed")
        status.update(state="NEEDS_EXACT_ATTENDED_APPROVAL", health_checks=7,
                      battery_deci_c=properties["battery_temp_decic"],
                      proposal=read(folder/"proposal.json")["approval"])
    return status


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "inspect", "verify-readiness"))
    choices = ("pilot","loss",*m4.V2_DATA)
    if not m4.BV2:
        choices += (m4.attended_registry.BV2_ID,)
    if not m4.SOAK:
        choices += (m4.attended_registry.SOAK_ID,)
    if not m4.LINK02:
        choices += (m4.attended_registry.LINK02_ID,)
    parser.add_argument("--study", choices=choices, default="pilot")
    args = parser.parse_args()
    mode = args.mode
    if args.study == m4.attended_registry.BV2_ID:
        held = m4.attended_registry.pending_bv2(ROOT)
        if held["missing"]:
            print(json.dumps(held, sort_keys=True))
            raise SystemExit(2)
    if args.study == m4.attended_registry.SOAK_ID:
        held = m4.attended_registry.pending_soak(m4.LINK02, m4.LISTENER)
        if held["missing"]:
            print(json.dumps(held, sort_keys=True))
            raise SystemExit(2)
    if args.study == m4.attended_registry.LINK02_ID and not m4.LINK02:
        m4.catalog_current()
        print(json.dumps(dict(study=args.study, state="PENDING_QUALIFICATION", authority=False,
                              reason="missing sealed USB1 delivery"), sort_keys=True))
        raise SystemExit(2)
    result = prepare(args.study) if mode == "prepare" else inspect(args.study, readiness=mode == "verify-readiness")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
