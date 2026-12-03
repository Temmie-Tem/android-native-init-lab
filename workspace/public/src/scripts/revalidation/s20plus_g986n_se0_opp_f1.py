#!/usr/bin/env python3
"""One attended OPP-enabled S20+ SE0 trial, with one gated CONTROL1 observation."""
from functools import partial
import hashlib
import json
from pathlib import Path
import sys
from types import FunctionType

import s20plus_g986n_mainline_stage_f1 as stage

ACTIVE = True
SCRIPT = Path(__file__).resolve()
PREVIOUS = SCRIPT.with_name("s20plus_g986n_se0_power_confirm_f1.py")
PREVIOUS_SHA = "a6ba631173056136cdc6916558e9d50859e87ce5d406d653bb97d295192d0e99"
prior = stage.load(PREVIOUS, "_s20_g4_parent", PREVIOUS_SHA)
base, cable, owner, nonce, require = prior.base, prior.cable, prior.owner, prior.nonce, prior.require
window, original_edge = prior.window, prior.original_edge
PROFILE = "s20plus-g986n-se0-opp-f1"
PREFIX = "S20PLUS-G986N-SE0-OPP-F1-APPROVE:"
HEADING = "## S20+ attended OPP-enabled SE0 and conditional CONTROL1 read\n"
RUN_ROOT = prior.RUN_ROOT.with_name(PROFILE)
LAST = prior.RUN_ROOT / "run-1796262845186696738"
EXP = prior.EXP.with_name("s20plus-y2q-se0-opp-20261203")
SOURCE = prior.SOURCE.with_name("se0-opp")
PINS = SOURCE / "qualification.json"
PINS_SHA = "77264c2bf72e51de7fbc3bcf29bbb7b029c15e691637037c58f98dceaa76a667"
pins = json.loads(base.pinned(PINS, PINS_SHA))
wire = stage.load(SOURCE/"wire.py", "_s20_opp_wire", pins["source"]["wire.py"])

def calibrated_identity():
    def saved(folder, name):
        return json.loads(base.pinned(folder/name, pins["closure"][name]))
    ticket = LAST.with_name(LAST.name.replace("run-", "ticket-"))
    end = saved(LAST, "terminal.json")
    health = saved(LAST, "final-health.json")
    require(end["version"] == prior.PROFILE and end["verdict"] == "POWER_OBSERVED_ORIGINAL_RETURNED"
            and end["experiment_pass"] is True and end["candidate_attempts"] == end["rollback_attempts"] == 1
            and end["candidate_replay_permitted"] is end["rollback_replay_permitted"] is False,
            "previous G3 closure differs")
    for name, digest in (("candidate-result.json",prior.pins["candidate"]),("rollback-result.json",nonce.live.parent.ORIGINAL)):
        rec = saved(LAST,name)
        require(rec["version"] == end["version"] and rec["binding_sha256"] == end["binding_sha256"]
                and rec["classification"] == "odin_transfer_completed" and rec["replay_permitted"] is False
                and rec["receipt"]["ap"]["sha256"] == digest, "previous transfer differs")
    require(health["version"] == end["version"] and health["binding_sha256"] == end["binding_sha256"]
            and health["resident_boot_healthy"] is health["rollback_outcome_proved"] is health["rollback_transfer_completed"] is True
            and health["health"]["target"] == owner.TARGET, "previous original health differs")
    require(saved(ticket,"first-observed-return.json") == dict(binding_sha256=saved(ticket,"accepted.json")["grant_sha256"],
                boot_sha256=health["health"]["boot_id_sha256"]), "previous first return differs")
    intent, raw = saved(ticket,"nonce-intent.json"), saved(ticket,"nonce-raw.json")
    query = bytes.fromhex(intent["request_hex"])
    frame = bytes.fromhex(raw["stream_hex"])
    start = frame.index(b"\nY2QC R ")
    q = prior.wire.Query(*query.split()[2:])
    require(q.packet()==query and raw["written"] == len(query) == 74, "previous G3 request differs")
    proof = q.decode(frame[start:])
    for tag in ("early","at_request"):
        row = proof[tag]
        require(row["rpmhpd"]==dict(phase="register_provider",result=-95) and
                row["binding"]==dict(phase="suppliers",result=-517,supplier="power_controller"),
                "previous comparison point differs")
    return base.source_fields(health["health"])

def review():
    result = prior.review()
    contract = base.view.read_file(owner.CONTRACT).decode()
    require(contract.count(prior.HEADING) == 1, "missing 55-second G3 scope")
    section = contract.split(prior.HEADING,1)[1].split("\n## ",1)[0]
    result["inherited_target_sections"][prior.HEADING.strip()] = hashlib.sha256(section.encode()).hexdigest()
    details = base.view.read_file(stage.ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md")
    heading = b"   The OPP-enabled S20+ SE0 observation on "
    require(details.count(heading)==1 and hashlib.sha256(details[details.index(heading):].split(b"\n\n",1)[0]).hexdigest()
            == pins["common"], "OPP hardware scope differs")
    files = {PREVIOUS:PREVIOUS_SHA, PINS:PINS_SHA,stage.ROOT/"tests/test_s20plus_se0_opp.py":pins["test"],
             **{SOURCE/n:h for n,h in pins["source"].items()}}
    for path,digest in files.items():
        base.pinned(path,digest)
        result["frozen"][str(path)] = digest
    result["schema"] = "s20plus_attended_se0_opp_v1"
    return result

def pair():
    return cable.adapted(cable.old_pair,[('"acm-nonce-h0"','"se0-opp-h0"')])()

def scope():
    return dict(prior.scope(), passive_acm="one Y2QC query and G4 power, adapter and switch read result",
                se0_words_per_sample=7, i2c_device_opens=1, max_control1_reads=1,
                regular_initcalls=pins["regular_initcalls"], deferred_initcall_index=pins["deferred_index"],
                opp="built-in RPMhPD standard power-domain performance and sync-state votes",
                switch_writes=0)

def verdict(classification,claim,rollback):
    require(claim=="NO_PROOF" and rollback is True,"original return unproved")
    run=stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    result=nonce.proof(run,classification=="odin_transfer_completed")["roundtrip"]
    state=result["comparison"]["state"] if result["state"]=="matched" else "opp_no_proof"
    return state.upper()+"_ORIGINAL_RETURNED",state=="opp_observed"

def _configure_runtime(module):
    prior._configure_runtime(module)

def bind():
    configure = prior.prior.bind
    env = dict(configure.__globals__)
    for name in ("ACTIVE","SCRIPT","HEADING","PROFILE","PREFIX","RUN_ROOT","EXP","LAST","SOURCE",
                 "pins","wire","pair","verdict","review","calibrated_identity","scope","_configure_runtime"):
        env[name] = globals()[name]
    FunctionType(configure.__code__,env)()
    cable.ui.desktop_popup = partial(window.popup,notice=nonce.replug.notice)
    cable.hook.edge_evidence = partial(window.within_window,original_edge)
    owner.ACTIVATION = RUN_ROOT/"activation-opp.json"
    stage.APPROVAL = "S20PLUS-G986N-SE0-OPP-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-SE0-OPP-ARRIVAL:"

if __name__=="__main__":
    nonce.ACTIVE,nonce.bind=ACTIVE,bind
    if len(sys.argv)==3 and sys.argv[1]=="--await-chat":
        bind()
        cable.await_chat(Path(sys.argv[2]))
    else:
        nonce.main(sys.argv[1:])
