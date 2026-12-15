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

BASE = ROOT/"workspace/private/outputs/s22plus-v2-pilot-attended-h0-20261216-1"
TASK = BASE/"task-1"
SEAL = "ee5dea22ebdf6c78824b46ba4bcaa5b2effb263de3de734f092756006c9b66cb"
AP = "1651d9e3cdf196ceb5f63466e78531974cadef8f91e001d5414cade3eaa88433"


def registration():
    version = getattr(m4, "V2_PILOT", None)
    require(version is not None, "V2 pilot is not selected by the active controller")
    require(version.ap == AP and version.seal == SEAL and ROOT/version.owner == BASE and
            version.scope == "S22PLUS_FYG8_V2_ATTENDED_PILOT_01", "wrong release")
    verify_bridge(ROOT)
    return version


def prepare():
    from s22plus_autonomous_cycle_v1 import H0Backend
    version = registration()
    require_no_f1_owner(ROOT)
    require(not BASE.exists() and not BASE.is_symlink(), "owner directory already exists")
    previous = ROOT/version.previous_owner/"task-1"
    image = m4.image_for(ROOT, version)
    m4.binding(ROOT, image, artifact_bytes=True)
    m4.verify_predecessor(ROOT, BASE, pin(previous/"closed.json"), version)
    tasks.capability(ROOT, image=image)
    require(not tasks.session_image(image) and tasks.task_seconds(image,tasks.profile) == 2100,
            "unexpected approval mode")
    BASE.mkdir(mode=0o700)
    publish(BASE/"candidate.json", image)
    receipt = tasks.prepare(ROOT, TASK, BASE/"candidate.json", previous/"task.json")
    H0Backend(ROOT).connector_preparation(BASE, receipt, previous/"closed.json")
    (BASE/"v2-journal").mkdir(mode=0o700)
    return inspect()


def inspect(*, readiness=False):
    version = registration()
    require_no_f1_owner(ROOT)
    bound = entry.bundle(ROOT, BASE, current=True)
    task = read(verify(bound["task"]))
    require(task["recovery_mode"] == "attended" and task["operations"] == ["mainline-ram"] and
            task["seconds"] == 2100 and task["operation_budget"] == 1 and tasks.needs_properties(task)
            and task["N"] == m4.image_for(ROOT, version) and
            all(not (BASE/path).exists() for path in ("session-approval.json", "operator-approval.json",
                "task-1/grant.json", "task-1/operation-0001")), "not a fresh attended task")
    status = dict(state="PREPARED_NOT_AUTHORIZED", authority=False, task=bound["task"]["sha256"])
    if readiness:
        rows = Journal(TASK/"journal").rows()
        require(rows and rows[-1]["event"] == "readiness-complete", "need completed foreground D0")
        result = tasks.validate_readiness(task, rows[-1]["data"]["result"], bound["task"], fresh=True)
        properties = read(verify(result["session_properties"]))
        health = read(verify(result["health"]))
        require(health["rooted_android_health"] is True and len(health["captures"]) == 7 and
                tasks.target.session_precondition(properties), "foreground checks failed")
        status.update(state="NEEDS_EXACT_ATTENDED_APPROVAL", health_checks=7,
                      battery_deci_c=properties["battery_temp_decic"],
                      proposal=read(TASK/"proposal.json")["approval"])
    return status


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "inspect", "verify-readiness"))
    mode = parser.parse_args().mode
    result = prepare() if mode == "prepare" else inspect(readiness=mode == "verify-readiness")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
