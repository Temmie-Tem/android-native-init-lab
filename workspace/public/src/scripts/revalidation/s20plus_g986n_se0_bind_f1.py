#!/usr/bin/env python3
"""One attended SE0 platform-device creation and driver-binding observation."""
import hashlib
import json
from pathlib import Path
import sys
from types import FunctionType

import s20plus_g986n_mainline_stage_f1 as stage

ACTIVE = True
SCRIPT = Path(__file__).resolve()
PREVIOUS=SCRIPT.with_name("s20plus_g986n_se0_observe_f1.py")
PREVIOUS_SHA="f8dc039569012f8de0276567b4b1a4106a1d70ede351663334a69e027d91d988"
prior=stage.load(PREVIOUS,"_s20_se0_predecessor",PREVIOUS_SHA)
cable,base,owner,nonce,require=prior.cable,prior.base,prior.owner,prior.nonce,prior.require
PROFILE="s20plus-g986n-se0-bind-f1"
PREFIX="S20PLUS-G986N-SE0-BIND-F1-APPROVE:"
HEADING="## S20+ attended SE0 creation and pre-probe binding\n"
RUN_ROOT=prior.RUN_ROOT.with_name(PROFILE)
LAST=prior.RUN_ROOT/"run-1796259072678206163"
EXP=prior.EXP.with_name("s20plus-y2q-se0-bind-observed-20261203")
SOURCE=prior.SOURCE.with_name("se0-bind")
PINS=SOURCE/"qualification.json"
PINS_SHA="91f110f222433ea9b028b0721836271d84647c1f69c37fe1a3963e71d0991bb2"
pins=json.loads(base.pinned(PINS,PINS_SHA))
wire=stage.load(SOURCE/"wire.py","_s20_se0_bind_wire",pins["source"]["wire.py"])


def calibrated_identity():
    records={n:json.loads(base.pinned(LAST/n,h)) for n,h in pins["previous"].items()}
    end,health,back,candidate=(records[n] for n in ("terminal.json","final-health.json","rollback-result.json","candidate-result.json"))
    require({v["version"] for v in records.values()}=={prior.PROFILE}
            and len({v["binding_sha256"] for v in records.values()})==1
            and end["verdict"]=="SE0_OBSERVED_ORIGINAL_RETURNED" and end["experiment_pass"] is True
            and end["candidate_attempts"]==end["rollback_attempts"]==1
            and end["candidate_replay_permitted"] is end["rollback_replay_permitted"] is False
            and back["classification"]==candidate["classification"]=="odin_transfer_completed"
            and back["receipt"]["ap"]["sha256"]==nonce.live.parent.ORIGINAL
            and candidate["receipt"]["ap"]["sha256"]==prior.pins["candidate"]
            and back["replay_permitted"] is candidate["replay_permitted"] is False
            and health["resident_boot_healthy"] is health["rollback_outcome_proved"] is health["rollback_transfer_completed"] is True
            and health["health"]["target"]==owner.TARGET,"previous SE0 closure differs")
    ticket=LAST.with_name(LAST.name.replace("run-","ticket-"))
    first=json.loads(base.pinned(ticket/"first-observed-return.json",pins["first_return"]))
    accepted=json.loads(base.pinned(ticket/"accepted.json",pins["previous_accepted"]))
    scan=json.loads(base.pinned(LAST/"mainline-return-evidence.json",pins["previous_scan"]))
    require(first==dict(binding_sha256=accepted["grant_sha256"],boot_sha256=health["health"]["boot_id_sha256"])
            and scan["state"]=="observation_gap","previous first-return evidence differs")
    return base.source_fields(health["health"])


def review():
    result=prior.review()
    text=base.view.read_file(owner.CONTRACT).decode()
    require(text.count(prior.HEADING)==1,"missing parent SE0 scope")
    section=text.split(prior.HEADING,1)[1].split("\n## ",1)[0]
    result["inherited_target_sections"][prior.HEADING.strip()]=hashlib.sha256(section.encode()).hexdigest()
    details=base.view.read_file(stage.ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md")
    key=b"   The S20+ SE0 platform binding observation on "
    require(details.count(key)==1 and hashlib.sha256(details[details.index(key):].split(b"\n\n",1)[0]).hexdigest()
            ==pins["common"],"exact binding scope missing")
    files={PREVIOUS:PREVIOUS_SHA,PINS:PINS_SHA,stage.ROOT/"tests/test_s20plus_se0_bind.py":pins["test"],
           **{SOURCE/n:h for n,h in pins["source"].items()}}
    for path,digest in files.items():
        base.pinned(path,digest);result["frozen"][str(path)]=digest
    result["schema"]="s20plus_attended_se0_binding_v1"
    return result


def pair():
    return cable.adapted(cable.old_pair,[('"acm-nonce-h0"','"se0-binding-h0"')])()


def scope():
    return dict(prior.scope(),passive_acm="one Y2QC query, G2 OF device creation and bind record",
                se0_words_per_sample=3,i2c_device_opens=0)


def verdict(classification,claim,rollback):
    require(claim=="NO_PROOF" and rollback is True,"original return unproved")
    run=stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    record=nonce.proof(run,classification=="odin_transfer_completed")["roundtrip"]
    state=record["comparison"]["state"] if record["state"]=="matched" else "binding_no_proof"
    return state.upper()+"_ORIGINAL_RETURNED",state=="binding_observed"


def _configure_runtime(module):
    prior._configure_runtime(module)


def bind():
    # Reuse the exact previous owner's wiring. Keep the previous review's own
    # hardware section, files and pins available with their original identities.
    bindings=dict(vars(prior))
    for name in ("ACTIVE","SCRIPT","HEADING","PROFILE","PREFIX","RUN_ROOT","EXP","LAST","SOURCE","pins",
                 "wire","review","calibrated_identity","pair","scope","verdict","_configure_runtime"):
        bindings[name]=globals()[name]
    FunctionType(prior.bind.__code__,bindings)()
    owner.ACTIVATION=RUN_ROOT/"activation-binding.json"
    stage.APPROVAL="S20PLUS-G986N-SE0-BIND-BOUND:"
    stage.CONFIRM="S20PLUS-G986N-SE0-BIND-ARRIVAL:"


if __name__=="__main__":
    nonce.ACTIVE,nonce.bind=ACTIVE,bind
    if len(sys.argv)==3 and sys.argv[1]=="--await-chat":
        bind()
        cable.await_chat(Path(sys.argv[2]))
    else:
        nonce.main(sys.argv[1:])
