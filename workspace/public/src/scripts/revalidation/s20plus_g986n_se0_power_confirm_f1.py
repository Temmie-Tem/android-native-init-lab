#!/usr/bin/env python3
"""Fresh attended G3 observation with a longer phone-end replug confirmation."""
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import sys
from types import FunctionType

import s20plus_g986n_mainline_stage_f1 as stage

ACTIVE = True
SCRIPT = Path(__file__).resolve()
PREVIOUS = SCRIPT.with_name("s20plus_g986n_se0_power_f1.py")
PREVIOUS_SHA = "4c6d513458d941200ca6392a73e6965b3b08f0669f076760643ed42f1863cdd0"
prior = stage.load(PREVIOUS, "_s20_g3_confirmation_parent", PREVIOUS_SHA)
base, cable, owner, nonce, require = prior.base, prior.cable, prior.owner, prior.nonce, prior.require
PROFILE = "s20plus-g986n-se0-power-confirm-f1"
PREFIX = "S20PLUS-G986N-SE0-POWER-CONFIRM-F1-APPROVE:"
HEADING = "## S20+ attended G3 confirmation follow-up\n"
RUN_ROOT = prior.RUN_ROOT.with_name(PROFILE)
LAST = prior.RUN_ROOT / "run-1796262013285334528"
EXP = prior.EXP.with_name("s20plus-y2q-se0-power-confirm-20261203")
SOURCE = prior.SOURCE
PINS = SOURCE.with_name("se0-power-confirm") / "qualification.json"
PINS_SHA = "3153f42adc2d3a1df4373143a88d7462a9094cbf68c80c5e16d6f92d69fe08c8"
pins = json.loads(base.pinned(PINS, PINS_SHA))
window = stage.load(PINS.parent / "confirmation.py", "_s20_g3_window", pins["confirmation"])
wire, pair, verdict = prior.wire, prior.pair, prior.verdict

def calibrated_identity():
    def saved(folder, name):
        return json.loads(base.pinned(folder / name, pins["closure"][name]))
    ticket = LAST.with_name(LAST.name.replace("run-", "ticket-"))
    end = saved(LAST, "terminal.json")
    health = saved(LAST, "final-health.json")
    require(end["version"] == prior.PROFILE and end["verdict"] == "POWER_NO_PROOF_ORIGINAL_RETURNED"
            and end["experiment_pass"] is False and end["candidate_attempts"] == end["rollback_attempts"] == 1
            and end["candidate_replay_permitted"] is end["rollback_replay_permitted"] is False,
            "previous G3 closure differs")
    for name, digest in (("candidate-result.json", prior.pins["candidate"]),
                         ("rollback-result.json", nonce.live.parent.ORIGINAL)):
        rec = saved(LAST, name)
        require(rec["version"] == end["version"] and rec["binding_sha256"] == end["binding_sha256"]
                and rec["classification"] == "odin_transfer_completed" and rec["replay_permitted"] is False
                and rec["receipt"]["ap"]["sha256"] == digest, "previous transfer differs")
    require(health["version"] == end["version"] and health["binding_sha256"] == end["binding_sha256"]
            and health["resident_boot_healthy"] is health["rollback_outcome_proved"] is health["rollback_transfer_completed"] is True
            and health["health"]["target"] == owner.TARGET, "previous original health differs")
    require(saved(ticket, "first-observed-return.json") == dict(binding_sha256=saved(ticket, "accepted.json")["grant_sha256"],
                boot_sha256=health["health"]["boot_id_sha256"]), "first original return differs")
    raw = saved(ticket, "acm-raw.json")
    shown, closed = (saved(ticket, n) for n in ("replug-shown.json", "replug-prompt-closed.json"))
    require(shown["run"] == closed["run"] == str(LAST) and shown["at_unix"] < closed["at_unix"]
            and raw["binding_sha256"] == end["binding_sha256"] and raw["state"] == "not_seen" and raw["size"] == 0
            and not any(os.path.lexists(ticket / n) for n in ("replug-operator-confirmed.json","cable-return.json",
                                                               "nonce-intent.json","nonce-raw.json")),
            "previous no-query result differs")
    return base.source_fields(health["health"])

def review():
    result = prior.review()
    contract = base.view.read_file(owner.CONTRACT).decode()
    require(contract.count(prior.HEADING) == 1, "missing G3 parent")
    section = contract.split(prior.HEADING, 1)[1].split("\n## ", 1)[0]
    result["inherited_target_sections"][prior.HEADING.strip()] = hashlib.sha256(section.encode()).hexdigest()
    details = base.view.read_file(stage.ROOT / "docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md")
    heading = b"   The S20+ G3 confirmation follow-up on "
    require(details.count(heading) == 1 and hashlib.sha256(details[details.index(heading):].split(b"\n\n", 1)[0]).hexdigest()
            == pins["common"], "G3 confirmation scope differs")
    files = {PREVIOUS:PREVIOUS_SHA, PINS:PINS_SHA, PINS.parent/"confirmation.py":pins["confirmation"], stage.ROOT / "tests/test_s20plus_g3_confirmation.py":pins["test"]}
    for path, digest in files.items():
        base.pinned(path, digest)
        result["frozen"][str(path)] = digest
    result["schema"] = "s20plus_attended_g3_confirmation_v1"
    return result

def scope():
    return dict(prior.scope(), confirmation_seconds=55)

original_edge = cable.hook.edge_evidence

def _configure_runtime(module):
    prior._configure_runtime(module)

def bind():
    env = dict(vars(prior))
    for name in ("ACTIVE", "SCRIPT", "HEADING", "PROFILE", "PREFIX", "RUN_ROOT", "EXP", "LAST", "SOURCE",
                 "pins", "review", "calibrated_identity", "scope", "_configure_runtime"):
        env[name] = globals()[name]
    FunctionType(prior.bind.__code__, env)()
    cable.ui.desktop_popup = partial(window.popup, notice=nonce.replug.notice)
    cable.hook.edge_evidence = partial(window.within_window, original_edge)
    owner.ACTIVATION = RUN_ROOT / "activation-confirmation.json"
    stage.APPROVAL = "S20PLUS-G986N-SE0-POWER-CONFIRM-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-SE0-POWER-CONFIRM-ARRIVAL:"

if __name__ == "__main__":
    nonce.ACTIVE, nonce.bind = ACTIVE, bind
    if len(sys.argv) == 3 and sys.argv[1] == "--await-chat":
        bind()
        cable.await_chat(Path(sys.argv[2]))
    else:
        nonce.main(sys.argv[1:])
