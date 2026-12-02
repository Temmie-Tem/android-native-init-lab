#!/usr/bin/env python3
"""One attended PM8150 read on the S20+ and physical Download return to Magisk."""
from functools import cache
import hashlib
import json
from pathlib import Path
import sys
import types

import s20plus_g986n_mainline_stage_f1 as stage

ACTIVE = True
SCRIPT = Path(__file__).resolve()
PARENT = SCRIPT.with_name("s20plus_g986n_ufs_link_f1.py")
PARENT_SHA = "23f821e3b1a519d293c38fbdc1e5ec9a07ed2a3916ef1e0a6130727b3fdccb5e"


def transport():
    source = stage.view.read_file(PARENT)
    if hashlib.sha256(source).hexdigest() != PARENT_SHA:
        raise ValueError("changed connector transport")
    # Keep the previous source boot, not the new profile name, in the calibration chain.
    for old,new in (
            (b'candidate["version"] == PROFILE', b'candidate["version"] == "s20plus-g986n-ufs-link-f1"'),
            (b'== "PROVED_UFS_H8_WINDOW_ORIGINAL_RETURNED"', b'== "PROVED_UFS_LOCAL_GET_ATTRIBUTES_ORIGINAL_RETURNED"'),
            (b'meta["profile"] == "ufs-local-get-h0"', b'meta["profile"] == "pon-read-only-h0"'),
            (b'find(b"\\\\nY2Q7 ")', b'find(b"\\\\nY2QP ")'),
            (b'q = b"\\\\nY2Q7 L "', b'q = b"\\\\nY2QP L "')):
        if source.count(old) != 1:
            raise ValueError("changed predecessor calibration, package or wire adapter")
        source=source.replace(old,new)
    result=types.ModuleType("_s20_pon_transport")
    result.__file__=str(PARENT)
    exec(compile(source,str(PARENT),"exec"),result.__dict__)
    return result


t = transport()
base, owner, nonce = t.base, t.owner, t.nonce
PROFILE = "s20plus-g986n-pon-preflight-f1"
HEADING = "## S20+ attended PM8150 key configuration observation\n"
PREFIX = "S20PLUS-G986N-PON-READ-F1-APPROVE:"
RUN_ROOT = t.RUN_ROOT.with_name(PROFILE)
LAST = t.RUN_ROOT/"run-1796156527024797989"
EXP = t.EXP.with_name("s20plus-y2q-pon-preflight-h0-20261202")
SRC = nonce.live.SOURCE
WIRE = SRC/"pon_preflight_wire.py"
BUILD = SRC/"build_pon_preflight_h0.py"
TEST = nonce.live.parent.ROOT/"tests/test_s20plus_pon_preflight_f1.py"
QUAL = EXP/"physical-preparation/qualification.json"
H0, PAIR, STAGE = EXP/"qualification.json", EXP/"packaged/pair.json", EXP/"candidate/stage.json"
HEADER, INIT_ELF = EXP/"candidate/build-id.h", EXP/"candidate/ramfs/init"
BOARD, INITRD = EXP/"candidate/handoff/bound-board.dtb", EXP/"candidate/handoff/bound-initrd.gz"
PREDECESSOR = "476e18529640651066ac7265c5cd7e84189b996d3546affc3e1c0cdce351e70f"
CANDIDATE = "70928e8797db0ac0f54196968f4125ec3927e8840e95568caa39dccb31a17641"
RAW = "bbde5d4afd985d3e398913c61a36f0c27354a8dec147d0c3839d352645a22232"
# Generated against the retained artifacts, source inputs and preceding closed run.
# PINS_BEGIN
WIRE_SHA = "ce77621a07e41c75129f37d90805408efe980c613003c12b9f9fe582b61de88d"
BUILD_SHA = "446134e112581315ed129540f95f4f1a93e7ad57ad080d55cf459824408aa26f"
READER_TEST_SHA = "4f0108c43580992b676cdad84d0ad40953850297d307c3cdf6d824afb451a7b9"
QUAL_SHA = "929d18f0e1a7c99083ea6e569aba03be20c0ab258b605d94a4a201154ae5f5ca"
H0_SHA = "4f131fe76c390c7d273d9c7ce03eb7bddccf3347e866763de72888b272b7253d"
PAIR_SHA = "0e39f832423f8a8f9bf4659511506e54508a5c49a6b8a485cd07c43dae643f76"
STAGE_SHA = "0836c89a5b1c457c61522312212e9a7da322c9d45c25ba32d8d960c016798f90"
HEADER_SHA = "b438899250eea4ca5ac6d21715806750fddfae59e0e24962a8d5c5427146535b"
INIT_ELF_SHA = "8cfb24214334c849ef050a34af58a4d38cb90f04da35d9ef0ff7d1a781840283"
BOARD_SHA = "f0beb484c5cf4bf24ddc9155a41825c191a50ba3ea1826567cabb0062b76fef3"
INITRD_SHA = "9d883122d0bf88c80211a9c13c82b93b8b61882e69483d62229baab515f41f82"
SOURCE_PINS = {
    LAST/"terminal.json": "33eb94d626895980d3f28f0207302823cf8a43c5f6fb9fa4ac86ad933f39ff1e",
    LAST/"final-health.json": "9459ed416160a39e4dcfa348e27ee1ed522a4d0b8542da04de1add7cac521dd5",
    LAST/"rollback-result.json": "dd063e9aa6698f8ea8b369ba73d94501d55319796a8f739c865ec955ba8afe62",
    LAST/"candidate-result.json": "d98041a53644647c5aae458ce8d858e0bdd7455f1dde8e548d260e311f1205df",
}
# PINS_END


@cache
def protocol():
    return t.variant(WIRE, WIRE_SHA, "_s20_pon_wire",
                     [(b"from acm_nonce_h0 import build_id", b"")],
                     build_id=t.nonce_protocol().build_id)


def scope():
    result = t.old_scope()
    del result["reply_bytes"]
    result.update(passive_acm="one Y2QP L on verified same-generation ready pair",
                  phone_end_replug="once-if-both-ports-vacant-30-to-under-35s",
                  pmic_observation="fixed Gen2 primary SID0 PON EXT_READL on EE0 observer",
                  observer_command_max=13, pmic_writes=0, ufs_commands=0, media_commands=0,
                  extra_candidate_boots=0, operator="leave cable untouched until cued")
    return result


def verdict(classification, claim, rollback):
    t.require(claim=="NO_PROOF" and rollback is True, "original return unproved")
    run = stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    result = nonce.proof(run, classification=="odin_transfer_completed")["roundtrip"]
    if result.get("state") != "matched":
        return "NO_PROOF_PON_ORIGINAL_RETURNED",False
    if result["link"]["state"]=="snapshot":
        return "OBSERVED_PON_CONFIGURATION_ORIGINAL_RETURNED",True
    return "PON_UNAVAILABLE_ORIGINAL_RETURNED",False


def review():
    record=t.old_review()
    common=base.view.read_file(nonce.live.parent.ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md")
    first=b"   The S20+ attended PM8150 key-configuration observation is separate."
    start=common.find(first)
    end=common.find(b"   For SM-G986N/y2q/G986NKSS8IYC2 only, the operator may adopt one\n",start)
    t.require(common.count(first)==1 and end>start and
              hashlib.sha256(common[start:end]).hexdigest()=="0c22e05049ac1ec982dfaf73273e709bd85b20fcf2438e3bc8c81ed645605498",
              "PON hardware scope missing")
    target=base.view.read_file(owner.CONTRACT).decode()
    inherited=t.OLD_HEADING
    t.require(target.count(inherited)==1, "inherited source section differs")
    section=target.split(inherited,1)[1].split("\n## ",1)[0]
    record["inherited_target_sections"][inherited.strip()]=hashlib.sha256(section.encode()).hexdigest()
    record["frozen"].update({str(PARENT):PARENT_SHA,str(WIRE):WIRE_SHA,str(BUILD):BUILD_SHA,
                             str(H0):H0_SHA,str(QUAL):QUAL_SHA})
    record["schema"]="s20plus_one_attended_pon_observation_v1"
    return record


def _configure_runtime(module):
    t._configure_runtime(module)


def bind():
    for name in ("ACTIVE","SCRIPT","PROFILE","PREFIX","HEADING","RUN_ROOT","EXP","LAST","PAIR","STAGE",
                 "QUAL","H0","WIRE","BUILD","TEST","HEADER","INIT_ELF","BOARD","INITRD","PAIR_SHA","STAGE_SHA",
                 "QUAL_SHA","H0_SHA","WIRE_SHA","BUILD_SHA","READER_TEST_SHA","HEADER_SHA","INIT_ELF_SHA",
                 "BOARD_SHA","INITRD_SHA","CANDIDATE","RAW","SOURCE_PINS","PREDECESSOR",
                 "protocol","scope","verdict","review"):
        setattr(t,name,globals()[name])
    t.READER_TEST=TEST
    t.bind()
    stage._configure_runtime=_configure_runtime
    owner.ACTIVATION=RUN_ROOT/"activation-pon-read.json"
    stage.APPROVAL="S20PLUS-G986N-PON-READ-BOUND:"
    stage.CONFIRM="S20PLUS-G986N-PON-READ-ARRIVAL:"


if __name__=="__main__":
    nonce.ACTIVE,nonce.bind=ACTIVE,bind
    if len(sys.argv)==3 and sys.argv[1]=="--await-chat":
        bind()
        t.chat.await_chat(Path(sys.argv[2]))
    else:
        nonce.main(sys.argv[1:])
