#!/usr/bin/env python3
"""One attended S20+ observation of RSC, RPMhPD and the SE0 consumer."""
import hashlib
import json
from pathlib import Path
import sys
from types import FunctionType

import s20plus_g986n_mainline_stage_f1 as stage

ACTIVE = True
SCRIPT = Path(__file__).resolve()
PREVIOUS = SCRIPT.with_name("s20plus_g986n_se0_bind_f1.py")
PREVIOUS_SHA = "61d9cd20aec319f2d3e93675146e6d2cb64444dd665b97b19f2911077c5403af"
prior = stage.load(PREVIOUS, "_s20_se0_power_parent", PREVIOUS_SHA)
base, cable, owner, nonce, require = prior.base, prior.cable, prior.owner, prior.nonce, prior.require
PROFILE = "s20plus-g986n-se0-power-f1"
PREFIX = "S20PLUS-G986N-SE0-POWER-F1-APPROVE:"
HEADING = "## S20+ attended RSC and RPMhPD observation for SE0\n"
RUN_ROOT = prior.RUN_ROOT.with_name(PROFILE)
LAST = prior.RUN_ROOT / "run-1796260222784052700"
EXP = prior.EXP.with_name("s20plus-y2q-se0-power-observed-20261203")
SOURCE = prior.SOURCE.with_name("se0-power")
PINS = SOURCE / "qualification.json"
PINS_SHA = "5de06bdd7d257ccf2dc66b37c6f9c3e4dd120c9a2e3ef91efad4570806c8e806"
pins = json.loads(base.pinned(PINS, PINS_SHA))
wire = stage.load(SOURCE / "wire.py", "_s20_power_wire", pins["source"]["wire.py"])

def calibrated_identity():
    records = {n: json.loads(base.pinned(LAST / n, h)) for n, h in pins["previous"].items()}
    end, health, candidate, original = (records[n] for n in (
        "terminal.json", "final-health.json", "candidate-result.json", "rollback-result.json"))
    require(all(v["version"] == prior.PROFILE and v["binding_sha256"] == end["binding_sha256"]
                for v in records.values()), "previous owner binding differs")
    require(end["verdict"] == "BINDING_OBSERVED_ORIGINAL_RETURNED" and end["experiment_pass"] is True
            and end["candidate_attempts"] == end["rollback_attempts"] == 1
            and end["candidate_replay_permitted"] is end["rollback_replay_permitted"] is False,
            "previous SE0 terminal differs")
    for record, digest in ((candidate, prior.pins["candidate"]), (original, nonce.live.parent.ORIGINAL)):
        require(record["classification"] == "odin_transfer_completed" and record["replay_permitted"] is False
                and record["receipt"]["ap"]["sha256"] == digest, "previous transfer differs")
    require(health["resident_boot_healthy"] is health["rollback_outcome_proved"] is health["rollback_transfer_completed"] is True
            and health["health"]["target"] == owner.TARGET, "previous restoration unproved")
    ticket = LAST.with_name(LAST.name.replace("run-", "ticket-"))
    first = json.loads(base.pinned(ticket / "first-observed-return.json", pins["first_return"]))
    accepted = json.loads(base.pinned(ticket / "accepted.json", pins["previous_accepted"]))
    require(first == dict(binding_sha256=accepted["grant_sha256"], boot_sha256=health["health"]["boot_id_sha256"]),
            "previous first return differs")
    return base.source_fields(health["health"])

def review():
    result = prior.review()
    contract = base.view.read_file(owner.CONTRACT).decode()
    require(contract.count(prior.HEADING) == 1, "missing parent SE0 binding scope")
    inherited = contract.split(prior.HEADING, 1)[1].split("\n## ", 1)[0]
    result["inherited_target_sections"][prior.HEADING.strip()] = hashlib.sha256(inherited.encode()).hexdigest()
    details = base.view.read_file(stage.ROOT / "docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md")
    heading = b"   The S20+ RSC and RPMhPD observation on "
    require(details.count(heading) == 1 and hashlib.sha256(details[details.index(heading):].split(b"\n\n", 1)[0]).hexdigest()
            == pins["common"], "power observation scope differs")
    files = {PREVIOUS: PREVIOUS_SHA, PINS: PINS_SHA,
             stage.ROOT / "tests/test_s20plus_se0_power.py": pins["test"],
             **{SOURCE / n: h for n, h in pins["source"].items()}}
    for path, digest in files.items():
        base.pinned(path, digest)
        result["frozen"][str(path)] = digest
    result["schema"] = "s20plus_attended_se0_power_v1"
    return result

def pair():
    return cable.adapted(cable.old_pair, [('"acm-nonce-h0"', '"se0-power-h0"')])()

def scope():
    return dict(prior.scope(), passive_acm="one Y2QC query, G3 RSC RPMhPD and SE0 RAM receipts", se0_words_per_sample=6)

def verdict(classification, claim, rollback):
    require(claim == "NO_PROOF" and rollback is True, "original return unproved")
    run = stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    record = nonce.proof(run, classification == "odin_transfer_completed")["roundtrip"]
    state = record["comparison"]["state"] if record["state"] == "matched" else "power_no_proof"
    return state.upper() + "_ORIGINAL_RETURNED", state == "power_observed"

def _configure_runtime(module):
    prior._configure_runtime(module)

def bind():
    # Populate the same reviewed transport directly with the new profile inputs.
    configure = prior.prior.bind
    env = dict(configure.__globals__, _configure_runtime=_configure_runtime)
    for name in ("ACTIVE", "SCRIPT", "HEADING", "PROFILE", "PREFIX", "RUN_ROOT", "EXP", "LAST", "SOURCE",
                 "pins", "wire", "review", "calibrated_identity", "pair", "scope", "verdict"):
        env[name] = globals()[name]
    FunctionType(configure.__code__, env)()
    owner.ACTIVATION = RUN_ROOT / "activation-power.json"
    stage.APPROVAL = "S20PLUS-G986N-SE0-POWER-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-SE0-POWER-ARRIVAL:"

if __name__ == "__main__":
    nonce.ACTIVE, nonce.bind = ACTIVE, bind
    if len(sys.argv) == 3 and sys.argv[1] == "--await-chat":
        bind()
        cable.await_chat(Path(sys.argv[2]))
    else:
        nonce.main(sys.argv[1:])
