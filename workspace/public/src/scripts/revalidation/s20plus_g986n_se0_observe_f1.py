#!/usr/bin/env python3
"""Attended SE0 trace on the S20+ cable-comparison transport."""
import hashlib
import json
from pathlib import Path
import sys

import s20plus_g986n_mainline_stage_f1 as stage

ACTIVE = True
SCRIPT = Path(__file__).resolve()
PREVIOUS = SCRIPT.with_name("s20plus_g986n_cable_compare_f1.py")
PREVIOUS_SHA = "6913f18fe628d34580cc7c2f240759285937ae30b9a191eadbca1eaeca9d8ba5"
cable = stage.load(PREVIOUS,"_s20_se0_cable",PREVIOUS_SHA)
base,owner,nonce,require = cable.base,cable.owner,cable.nonce,cable.require
SOURCE = cable.SOURCE.with_name("se0-observe")
PINS = SOURCE/"qualification.json"
PINS_SHA = "b16386e44e173cc15adbed29a1a4b22fc30454b8ac0549191000dfecaa31e460"
pins = json.loads(base.pinned(PINS,PINS_SHA))
OLD_HEADING,OLD_PROFILE = cable.HEADING,cable.PROFILE
LAST = cable.RUN_ROOT/"run-1796257000718255183"
EXP = cable.EXP.with_name("s20plus-y2q-se0-timed-20261203")
PROFILE = "s20plus-g986n-se0-observe-f1"
RUN_ROOT = cable.RUN_ROOT.with_name(PROFILE)
PREFIX = "S20PLUS-G986N-SE0-OBSERVE-F1-APPROVE:"
HEADING = "## S20+ attended SE0 probe observation\n"
prior_pins = cable.pins
wire = stage.load(SOURCE/"wire.py","_s20_se0_wire",pins["source"]["wire.py"])


def calibrated_identity():
    data={n:json.loads(base.pinned(LAST/n,h)) for n,h in pins["previous"].items()}
    end,health,orig,candidate=(data[n] for n in ("terminal.json","final-health.json","rollback-result.json","candidate-result.json"))
    require({v["version"] for v in data.values()}=={OLD_PROFILE}
            and len({v["binding_sha256"] for v in data.values()})==1
            and end["verdict"]=="PARTIAL_CABLE_COMPARISON_ORIGINAL_RETURNED"
            and end["candidate_attempts"]==end["rollback_attempts"]==1
            and end["candidate_replay_permitted"] is end["rollback_replay_permitted"] is False
            and orig["classification"]==candidate["classification"]=="odin_transfer_completed"
            and orig["receipt"]["ap"]["sha256"]==nonce.live.parent.ORIGINAL
            and candidate["receipt"]["ap"]["sha256"]=="a89ef3f1c2786a8cb5b40e43c3011da541a87c7c835168a7711a30afd52d34d0"
            and candidate["replay_permitted"] is orig["replay_permitted"] is False
            and health["resident_boot_healthy"] is health["rollback_outcome_proved"] is health["rollback_transfer_completed"] is True
            and health["health"]["target"]==owner.TARGET,"previous cable owner closure differs")
    return base.source_fields(health["health"])


def review():
    result=cable.old_review()
    target=base.view.read_file(owner.CONTRACT).decode()
    for heading in (OLD_HEADING,cable.old_heading):
        require(target.count(heading)==1,"missing inherited cable scope")
        section=target.split(heading,1)[1].split("\n## ",1)[0]
        result["inherited_target_sections"][heading.strip()]=hashlib.sha256(section.encode()).hexdigest()
    common=base.view.read_file(stage.ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md")
    head=b"   The S20+ SE0 probe observation on "
    require(common.count(head)==1 and hashlib.sha256(common[common.index(head):].split(b"\n\n",1)[0]).hexdigest()
            ==pins["common"],"SE0 hardware scope differs")
    files={PREVIOUS:PREVIOUS_SHA,PINS:PINS_SHA,cable.UI_SOURCE:cable.UI_SHA,
           Path(cable.hook.__file__):prior_pins["observer"],
           Path(cable.postcheck.__file__):prior_pins["source"]["postcheck.py"],
           **{SOURCE/n:h for n,h in pins["source"].items()},
           **{SCRIPT.with_name(n):h for n,h in prior_pins["adapters"].items()}}
    for path,digest in files.items():
        base.pinned(path,digest)
        result["frozen"][str(path)]=digest
    result["schema"]="s20plus_attended_se0_observation_v1"
    return result


def pair():
    return cable.adapted(cable.old_pair,[('"acm-nonce-h0"','"se0-observation-h0"')])()


def scope():
    return dict(cable.old_scope(),candidate_host_commands=1,phone_end_replug="one confirmed phone-end replug",
                passive_acm="one Y2QC query, G1 probe result",reply_bytes=256,se0_snapshots_max=2,
                max_power_samples=0,max_control1_reads=0,host_download_commands=0)


def verdict(classification,claim,rollback):
    require(claim=="NO_PROOF" and rollback is True,"original return unproved")
    run=stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    result=nonce.proof(run,classification=="odin_transfer_completed")["roundtrip"]
    state=result["comparison"]["state"] if result["state"]=="matched" else "se0_no_proof"
    return state.upper()+"_ORIGINAL_RETURNED",state=="se0_observed"


def _configure_runtime(module):
    cable._configure_runtime(module)


def bind():
    for name in ("ACTIVE","SCRIPT","HEADING","PROFILE","PREFIX","RUN_ROOT","EXP","LAST","wire",
                 "review","calibrated_identity","pair","scope","verdict"):
        setattr(cable,name,globals()[name])
    candidate=EXP/"candidate"
    cable.BUILD,cable.WIRE=SOURCE/"build.py",SOURCE/"wire.py"
    cable.HEADER,cable.INIT_ELF=candidate/"build-id.h",candidate/"ramfs/init"
    cable.BOARD,cable.INITRD=candidate/"handoff/bound-board.dtb",candidate/"handoff/bound-initrd.gz"
    cable.PAIR,cable.STAGE,cable.QUAL=EXP/"packaged/pair.json",candidate/"stage.json",EXP/"physical-preparation/qualification.json"
    cable.TEST=cable.READER_TEST=stage.ROOT/"tests/test_s20plus_se0_observe.py"
    cable.CANDIDATE,cable.RAW=pins["candidate"],pins["raw"]
    cable.SOURCE_PINS={LAST/n:h for n,h in pins["previous"].items()}
    cable.pins=dict(prior_pins,artifacts=pins["artifacts"],source=pins["source"])
    cable.bind()
    owner.ACTIVATION=RUN_ROOT/"activation-se0.json"
    stage._configure_runtime=_configure_runtime
    stage.APPROVAL="S20PLUS-G986N-SE0-BOUND:"
    stage.CONFIRM="S20PLUS-G986N-SE0-ARRIVAL:"


if __name__=="__main__":
    nonce.ACTIVE,nonce.bind=ACTIVE,bind
    if len(sys.argv)==3 and sys.argv[1]=="--await-chat":
        bind()
        cable.await_chat(Path(sys.argv[2]))
    else:
        nonce.main(sys.argv[1:])
