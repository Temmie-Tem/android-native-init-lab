"""Read-only inventory for the transition from an attended USB1 study.

Only reads reviewed local records. No execution, admission decision, approval
input or conversion of an attended candidate to a session candidate.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from attended import ROOT, m4, tasks, read, require, verify, pin
from s22plus_native_target_io_v3 import health_projection


def inventory(study):
    version = m4.BRIDGE[study]
    image = m4.image_for(ROOT, version)
    require(m4.registered_v2(version) and not tasks.session_image(image)
            and not m4.is_session(version), "different execution family")
    m4.binding(ROOT, image, artifact_bytes=True)
    delivery = read(verify(image["qualification"]))
    qualification = read(verify(delivery["qualification"]))
    result = dict(study=study, scope=version.scope, device_authority=False,
                  session_registered=False, candidate=version.ap, delivery=version.seal,
                  vm_cases=len(qualification["records"]), hardware="NOT_PREPARED")
    owner = ROOT / version.owner / "task-1"
    if not owner.exists():
        return result
    task = read(owner / "task.json")
    require(task["N"] == image and task["recovery_mode"] == "attended"
            and task["operation_budget"] == 1, "unbound study")
    result["task"] = pin(owner / "task.json")["sha256"]
    if not (owner / "closed.json").exists():
        result["hardware"] = "NO_CLOSURE"
        return result
    closed = read(owner / "closed.json")
    operation = owner / "operation-0001"
    require(closed["task"] == pin(owner / "task.json")
            and closed["operation"] == pin(operation / "operation.json")
            and closed["current_android_terminal"] == pin(operation / "terminal.json"), "wrong owner")
    terminal = read(verify(closed["current_android_terminal"]))
    health = read(verify(read(verify(terminal["terminal_result"]))["health"]))
    require(closed["terminal_state"] == terminal["terminal_state"] == "ANDROID_CLOSED_HEALTHY"
            and terminal["research_closed"] is True and health["rooted_android_health"] is True
            and health == health_projection(health["captures"], task["target"], task["A"])
            and closed["original_A_transfers_total"] == closed["original_N_transfers_total"] == 1,
            "no healthy closure")
    main = terminal["mainline"]
    require(main["original_a_return_proved"] is True and main["replay_authorized"] is False,
            "incomplete recovery")
    result.update(hardware=closed["terminal_state"], recorded_outcome=closed["scientific_status"],
                  automatic_restore=main.get("automatic_original_a_dispatched"),
                  download_observed=main.get("automatic_download_arrival_observed"),
                  physical_trigger_proved=main.get("automatic_recovery_trigger_proved"))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True, choices=tuple(m4.BRIDGE))
    print(json.dumps(inventory(parser.parse_args().study), sort_keys=True))
