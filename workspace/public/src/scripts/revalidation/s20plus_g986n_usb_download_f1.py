#!/usr/bin/env python3
"""Attended S20+ untouched-cable USB handshake, one Download request and original return."""
from functools import cache
import hashlib
import json
from pathlib import Path
import sys
import types
from contextvars import ContextVar
import os
import time
import re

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
            (b'candidate["version"] == PROFILE', b'candidate["version"] == "s20plus-g986n-pon-preflight-f1"'),
            (b'== "PROVED_UFS_H8_WINDOW_ORIGINAL_RETURNED"', b'== "OBSERVED_PON_CONFIGURATION_ORIGINAL_RETURNED"'),
            (b'meta["profile"] == "ufs-local-get-h0"', b'meta["profile"] == "usb-commanded-download-h0"'),
            (b'find(b"\\\\nY2Q7 ")', b'find(b"\\\\nY2QD ")'),
            (b'q = b"\\\\nY2Q7 L "', b'q = b"\\\\nY2QD Q "')):
        if source.count(old) != 1:
            raise ValueError("changed predecessor calibration, package or wire adapter")
        source=source.replace(old,new)
    result=types.ModuleType("_s20_pon_transport")
    result.__file__=str(PARENT)
    exec(compile(source,str(PARENT),"exec"),result.__dict__)
    return result


t = transport()
base, owner, nonce = t.base, t.owner, t.nonce
PROFILE = "s20plus-g986n-usb-download-f1"
HEADING = "## S20+ attended untouched-cable ACM and commanded Download\n"
PREFIX = "S20PLUS-G986N-USB-DOWNLOAD-F1-APPROVE:"
RUN_ROOT = t.RUN_ROOT.with_name(PROFILE)
LAST = t.RUN_ROOT.with_name("s20plus-g986n-pon-preflight-f1")/"run-1796222084034079883"
EXP = t.EXP.with_name("s20plus-y2q-usb-download-20261203")
SRC = nonce.live.SOURCE
WIRE = SRC/"usb-control/wire.py"
BUILD = SRC/"usb-control/build.py"
TEST = nonce.live.parent.ROOT/"tests/test_s20plus_usb_download_f1.py"
QUAL = EXP/"physical-preparation/qualification.json"
H0, PAIR, STAGE = EXP/"qualification.json", EXP/"packaged/pair.json", EXP/"candidate/stage.json"
HEADER, INIT_ELF = EXP/"candidate/build-id.h", EXP/"candidate/ramfs/init"
BOARD, INITRD = EXP/"candidate/handoff/bound-board.dtb", EXP/"candidate/handoff/bound-initrd.gz"
PREDECESSOR = "70928e8797db0ac0f54196968f4125ec3927e8840e95568caa39dccb31a17641"
CANDIDATE = "8d2b4572c9a48fb85da511907d88929b876f58a72951bfb535dbac8abe018bf4"
RAW = "e1e21e7641707116b0374e6df5f8c77f886153fa6c8052b34ebe6af864e9987d"
# Generated against the retained artifacts, source inputs and preceding closed run.
WIRE_SHA = "2a63c8c3297b16bce905c24c52b89f67e4e8cf0b0861a48ffce22952c4a7a253"
BUILD_SHA = "5820dd57cae4b22eddab24e44edddef5aa90a86e958e57641ac72f84b4731a6b"
READER_TEST_SHA = "77d326286fb9ce15593295502f3baa3a07d411760be4b654311b5f652de9397c"
QUAL_SHA = "09f08d94d1707ab17d220a383fa8620a0a7f6f7802e2085d6e0404eba5de8a67"
H0_SHA = "b00e822fa614d3127f3826672d81fcd341cd87afb0e7f3703f8c6912bc8a98e2"
PAIR_SHA = "bff001582a5c688a2bc64a102d26c7b65397e942d5b11f2fd18a9cb977100278"
STAGE_SHA = "9113d97a0e33de5871a64d0bc2effd98e2fa7e1ef4bfec4e31cbe3820d402e94"
HEADER_SHA = "996aee91caec52693fc195e647fb0fb854b1de033504df1d05e902cead2f8cbb"
INIT_ELF_SHA = "7648914101f135d73c12e25426be3adb5101180f324b379fe5fff3f413119704"
BOARD_SHA = "5237751d0b422ac5ba93819aecabf106206ef36db13f08a9ca45821b30b81ced"
INITRD_SHA = "a7c87ba9e3bda4e3651eae7e9c87c9c4e9fe42f48c6605cd8ba1e22544af54e8"
KEY_SHA = "b309c66fb91979d3ad9ee120d55582fcfbdbbbe8c36ecd674d3c9adf8ddfcc6f"
CONTROL_SHA = "55b9edf52f5dd7866604536fdf467123c803f5d31ab2b0936130c90cadf40562"
SOURCE_PINS = {
    LAST/"terminal.json": "b40af34003da45086bc92a1a092de75d29f09676e3af1c1b8b15dccf1fc9747d",
    LAST/"final-health.json": "6a110494724ee4f65fedad0e16de9511fc6d4ee4281ad26a790f4835af18c09f",
    LAST/"candidate-result.json": "01f791f854e85299edf9926ca7cb354676786201d3b5c1acaea44bd81f779c5f",
    LAST/"rollback-result.json": "c296a6be06ea2c01f61b0588597f3ef6372806e88458aadc1608513a02a4b269",
}



CONTROL = SCRIPT.with_name("s20plus_g986n_usb_download_exchange.py")
control = stage.load(CONTROL,"_s20_usb_download_exchange",CONTROL_SHA)
ORIGINAL_EXECUTION=ContextVar("usb_original_execution",default=None)
source_view = t.observer_source
original_observer = t.observer
COMMON_SECTION_SHA = '38b58308ace6633a601038c192d841d9045532fc3dd1d0dda252c5b58d3a4eb8'

def return_key():
    raw=base.pinned(EXP/"candidate/return-key.h", KEY_SHA)
    match=re.fullmatch(rb'#define Y2Q_RETURN_KEY "([0-9a-f]{32})"\n',raw)
    t.require(match is not None,"invalid return capability")
    return match[1]

@cache
def protocol():
    return t.variant(WIRE,WIRE_SHA,"_s20_usb_control_wire",[])

def control_source():
    src=source_view()
    anchor=b"                            after = again[1]"
    t.require(src.count(anchor)==1,"USB reply bracket changed")
    return src.replace(anchor,anchor+b"""
                            if before == after and finished(raw, banner):
                                ready=dict(**intent,state="pid1_exact",endpoint_before=before,
                                    endpoint_after=after,verified_us=verified_us,size=len(raw),
                                    stream_sha256=sha(raw),stream_hex=raw.hex())
                                try_return(run,fd,ready,deadline)""")

@cache
def control_observer():
    obs=original_observer()
    obs.offer=lambda run,intent: None  # No request for a cable intervention in this profile.
    def send(run,fd,ready,end):
        try:
            control.dispatch(sys.modules[__name__],obs,run,fd,ready,min(end,time.monotonic()+5))
        except (ValueError,OSError,KeyError,TypeError,owner.Stop,obs.tty_reader.ObserverError):
            pass  # Original recovery remains the existing owner's duty.
    obs.try_return=send
    return obs

def scope():
    result=t.old_scope()
    names=json.loads(base.pinned(STAGE,STAGE_SHA))["initcalls"]
    result.update(candidate_host_commands=2,physical_download_only_after_candidate=False,
        regular_initcalls=len(names), deferred_initcall_index=names.index("deferred_probe_initcall"))
    result.update(passive_acm="one automatic USB2 Q and fresh matching R, then one D",
        phone_end_replug="none", acm_request_max=2, request_bytes=[74,140], reply_bytes="bounded build/host/boot/route",
        device_route="fixed IYC2 MAX77705 bus, one guarded CONTROL1_W(COM_USB) per candidate boot",
        return_request="one checked PM8150 Gen2 reason 0x15 and RESTART2 download",
        ufs_commands=0,media_commands=0,operator="leave cable attached; attend for fallback")
    return result

def proved(run):
    try:
        return control.completed(sys.modules[__name__],control_observer(),run)
    except (OSError,ValueError,KeyError,TypeError,owner.Stop):
        return False

def restore(run, inherited):
    base.accepted(run)
    e=owner.engine
    if (run/"rollback-intent.json").exists() or (run/"terminal.json").exists():
        return inherited(run)
    if not (run/"candidate-observation.json").is_file():
        if not any(os.path.lexists(run/n) for n in ("candidate-claim-intent.json","candidate-intent.json")):
            return inherited(run)
        resumed=e.resume_run(run)
        finished=nonce.live.acm.previous.finish_step(run,resumed)
        if finished is not None: return finished
        t.require((run/"candidate-observation.json").is_file(),"incomplete candidate observation")
        if os.path.lexists(run/"rollback-intent.json"): return inherited(run)
    new_arm=not os.path.lexists(run/"physical-rollback-intent.json")
    if new_arm:
        e.arm_physical_rollback(run)
    arm=e.read_json(run/"physical-rollback-intent.json","bound return")
    if arm["branch"]!="already-download":
        return inherited(run)
    t.require(arm["baseline"] is None and not os.path.lexists(base.ticket_dir(run)/"physical-cue.json"),
              "ambiguous Download arm")
    # The engine can resume an interrupted arm from a fresh exact endpoint. The
    # transfer hook below validates its new generation at the effect in both paths.
    stage.fresh_return_run=run if (new_arm and (run/"physical-rollback-arrival.json").is_file() and
        not os.path.lexists(run/"physical-confirmation-intent.json") and ORIGINAL_EXECUTION.get()==run) else None
    return e.confirm_physical_rollback(run,arm["confirmation_token"])

def install_archive(module):
    # Keep the existing physical branch's full archived validation. For an
    # existing Download the engine records arrival at arm and takes no cue.
    path=Path(module.__file__)
    source=base.pinned(path,"1b4ff7c5175367e12088682afab7e4e49ee497f53ce840e2605c6edcc5c3fe1b").decode()
    start=source.index("def archived_terminal(run):")
    end=source.index("def finish_step",start)
    fn=source[start:end]
    a=fn.index('    cue = ')
    b=fn.index('    # These retained',a)
    alternate="""    automatic = arm['branch']=='already-download'
    if automatic:
        arrival=record('physical-rollback-arrival')
        branch=arrival['branch']
        expect_cut=branch in ('already-download-resumed','reporting-cut-current-arrival')
        require(arm['baseline'] is None and branch in ('already-download-at-arm','already-download-resumed','reporting-cut-current-arrival')
                and not os.path.lexists(base.ticket_dir(run)/'physical-cue.json')
                and os.path.lexists(run/'physical-observation-intent.json') == expect_cut
                and os.path.lexists(run/'physical-resume-observation-intent.json') == (branch=='reporting-cut-current-arrival')
                and e.same_download_session(arrival['endpoint'], record('rollback-intent')['endpoint'])
                and not e.same_download_session(arrival['endpoint'], binding['endpoint'])
                and arrival['endpoint']['topology_sha256']==binding['endpoint']['topology_sha256']
                and e.same_download_session(record('candidate-intent')['endpoint'], binding['endpoint']),
                'automatic Download closure differs')
    else:
"""
    fn=fn[:a]+alternate+"".join("    "+line for line in fn[a:b].splitlines(keepends=True))+fn[b:]
    fn=fn.replace('    optional = {','    if automatic and not expect_cut:\n        required.remove("physical-observation-intent")\n    optional = {')
    exec(compile(fn,str(path),"exec"),vars(module))

def verdict(classification, claim, rollback):
    t.require(claim=="NO_PROOF" and rollback is True,"original return unproved")
    run=stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    arrival=owner.engine.read_json(run/"physical-rollback-arrival.json","Download arrival")
    if classification=="odin_transfer_completed" and arrival["branch"]=="already-download-at-arm" and proved(run):
        return "PROVED_USB_COMMANDED_DOWNLOAD_ORIGINAL_RETURNED",True
    return "NO_PROOF_USB_COMMANDED_DOWNLOAD_ORIGINAL_RETURNED",False


def review():
    record=t.old_review()
    common=base.view.read_file(nonce.live.parent.ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md")
    heading=b"   The S20+ cable-attached Download trial "
    start=common.index(heading)
    stop=common.index(b"\n\n", start)
    t.require(common.count(heading)==1 and hashlib.sha256(common[start:stop]).hexdigest()==COMMON_SECTION_SHA,
              "S20+ USB control scope differs")
    target=base.view.read_file(owner.CONTRACT).decode()
    inherited=t.OLD_HEADING
    t.require(target.count(inherited)==1, "inherited source section differs")
    section=target.split(inherited,1)[1].split("\n## ",1)[0]
    record["inherited_target_sections"][inherited.strip()]=hashlib.sha256(section.encode()).hexdigest()
    record["frozen"].update({str(PARENT):PARENT_SHA,str(WIRE):WIRE_SHA,str(BUILD):BUILD_SHA,
                             str(H0):H0_SHA,str(QUAL):QUAL_SHA})
    record["frozen"].update({str(CONTROL):CONTROL_SHA, str(EXP/"candidate/return-key.h"):KEY_SHA})
    record["schema"]="s20plus_attended_usb_download_v1"
    return record


def has_verified_control_intent(run):
    obs=control_observer()
    ticket=obs.ticket(run)
    try:
        packet, identity=control.prepare_control(sys.modules[__name__],obs,run,obs.saved(ticket/"control-ready.json"))
        receipt=obs.saved(ticket/"download-command-intent.json")
        raw=obs.saved(ticket/"nonce-raw.json")
        grant,_=base.accepted(run)
        return (receipt==dict(**identity,at_us=receipt["at_us"]) and
                raw["verified_us"]<=receipt["at_us"]<grant["expires"]*1000000 and
                len(packet)==receipt["size"])
    except (OSError,KeyError,TypeError,ValueError,owner.Stop):
        return False


def accept_arm_inventory(run, devices):
    if devices:
        t.require(len(devices)==1 and has_verified_control_intent(run),
                  "Download arrived without this run's confirmed USB2 source or expected control intent")


def install_arm(module):
    path=Path(base.__file__)
    source=base.pinned(path,"65921607a5ec5442d9542c3f616642dd6931fb58bba5efb876be4297e86f3676").decode()
    start=source.index("def _configure_runtime(module):")
    fn=source[start:source.index("def parser():",start)]
    old='require(not devices, "Download already present before physical cue")'
    t.require(fn.count(old)==1,"inherited arm guard changed")
    fn=fn.replace(old,'accept_arm_inventory(Path(module._require_live_transaction()["run_dir"]), devices)')
    env=dict(vars(base),accept_arm_inventory=accept_arm_inventory)
    exec(compile(fn,str(path),"exec"),env)
    module.configure_pair=env["_configure_runtime"]


def validate_auto_endpoint(run,prepared,endpoint):
    e=owner.engine
    arm=e.read_json(run/"physical-rollback-intent.json","bound return arm")
    if arm["branch"]!="already-download":return
    arrival=e.read_json(run/"physical-rollback-arrival.json","bound return arrival")
    t.require(arm["baseline"] is None and has_verified_control_intent(run) and
              arrival["branch"] in ("already-download-at-arm","already-download-resumed","reporting-cut-current-arrival") and
              e.same_download_session(arrival["endpoint"],endpoint) and
              endpoint["topology_sha256"]==prepared["binding"]["endpoint"]["topology_sha256"] and
              not e.same_download_session(endpoint,prepared["binding"]["endpoint"]),
              "automatic original transfer lacks exact new-generation Samsung Download")
    e._validate_endpoint(endpoint,"SuperSpeed original return")


def _configure_runtime(module):
    t._configure_runtime(module)
    before=module.engine.rollback_from_arrival
    def rollback(run,prepared,endpoint):
        validate_auto_endpoint(run,prepared,endpoint)
        return before(run,prepared,endpoint)
    module.engine.rollback_from_arrival=rollback


def bind():
    for name in ("ACTIVE","SCRIPT","PROFILE","PREFIX","HEADING","RUN_ROOT","EXP","LAST","PAIR","STAGE",
                 "QUAL","H0","WIRE","BUILD","TEST","HEADER","INIT_ELF","BOARD","INITRD","PAIR_SHA","STAGE_SHA",
                 "QUAL_SHA","H0_SHA","WIRE_SHA","BUILD_SHA","READER_TEST_SHA","HEADER_SHA","INIT_ELF_SHA",
                 "BOARD_SHA","INITRD_SHA","CANDIDATE","RAW","SOURCE_PINS","PREDECESSOR",
                 "protocol","scope","verdict","review"):
        setattr(t,name,globals()[name])
    t.READER_TEST=TEST
    t.observer_source=control_source
    t.observer=control_observer
    t.bind()
    base_restore=nonce.live.acm.previous.recover_pending
    nonce.live.acm.previous.recover_pending=lambda run: restore(run,base_restore)
    install_archive(nonce.live.acm.previous)
    install_arm(nonce.live.acm.previous)
    execute=base.execute
    def first_execution(run,approval):
        token=ORIGINAL_EXECUTION.set(run)
        try: return execute(run,approval)
        finally: ORIGINAL_EXECUTION.reset(token)
    base.execute=first_execution
    stage._configure_runtime=_configure_runtime
    owner.ACTIVATION=RUN_ROOT/"activation-usb-download.json"
    stage.APPROVAL="S20PLUS-G986N-USB-DOWNLOAD-BOUND:"
    stage.CONFIRM="S20PLUS-G986N-USB-DOWNLOAD-ARRIVAL:"


if __name__=="__main__":
    nonce.ACTIVE,nonce.bind=ACTIVE,bind
    if len(sys.argv)==3 and sys.argv[1]=="--await-chat":
        bind()
        t.chat.await_chat(Path(sys.argv[2]))
    else:
        nonce.main(sys.argv[1:])
