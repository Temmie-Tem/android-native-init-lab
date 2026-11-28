#!/usr/bin/env python3
"""One attended build-bound nonce exchange on the S20+ candidate ACM."""
from functools import cache
import hashlib
import json
from pathlib import Path
import sys
import types

import s20plus_g986n_mainline_stage_f1 as stage

SCRIPT = Path(__file__).resolve()
ACTIVE = True
PREVIOUS = SCRIPT.with_name("s20plus_g986n_tlmm_connector_f1.py")
PREVIOUS_SHA = "196522b1e815eabf4b1b8a080d4ad74c6853448582990a0286db9598fb396393"
prior = stage.load(PREVIOUS, "_s20_nonce_connector", PREVIOUS_SHA)
replug, live = prior.prior, prior.prior.live
base, owner, require = prior.base, prior.owner, prior.require
OLD_PROFILE, OLD_HEADING = prior.PROFILE, prior.HEADING
PROFILE = "s20plus-g986n-acm-nonce-f1"
PREFIX = "S20PLUS-G986N-ACM-NONCE-F1-APPROVE:"
HEADING = "## S20+ bidirectional USB2 ACM nonce attended trial\n"
RUN_ROOT = prior.RUN_ROOT.with_name(PROFILE)
LAST = prior.RUN_ROOT/"run-1795900863334096537"
EXP = prior.EXP.with_name("s20plus-y2q-acm-nonce-h0-20261129")
PAIR, STAGE = EXP/"packaged/pair.json", EXP/"candidate/stage.json"
QUAL = EXP/"physical-preparation/qualification.json"
HEADER, INIT_ELF = EXP/"candidate/build-id.h", EXP/"candidate/ramfs/init"
BOARD, INITRD = EXP/"candidate/handoff/bound-board.dtb", EXP/"candidate/handoff/bound-initrd.gz"
TEST = READER_TEST = live.parent.ROOT/"tests/test_s20plus_g986n_acm_nonce_f1.py"
BUILD = live.SOURCE/"build_acm_nonce_h0.py"
BUILD_SHA = "de80725a2c2a4dfc34fc3c25aa7f75ad2162f5c4e69179a121ba8c76374aeed6"
WIRE = live.SOURCE/"acm_nonce_h0.py"
WIRE_SHA = "041d9be4cc8151e0a95d9b60748ee563c0c05f3388f48a5061b145dadac556b5"
EXCHANGE = SCRIPT.with_name("s20plus_g986n_nonce_exchange.py")
EXCHANGE_SHA = "a4374712c8929a9c82a6a4b5f87365162a86b146ee4e1e8382342337ca4e9d4a"
exchange = stage.load(EXCHANGE, "_s20_nonce_exchange", EXCHANGE_SHA)
# Artifact pins
PAIR_SHA = "6c17ca61b1e41b617c747e06d1ed2393308d76eebcaec618d9a4a7fc93927196"
STAGE_SHA = "88681959268c94a8fcea4b88a5f4ec23466382d322d1c3bfb4d063e3e5580101"
HEADER_SHA = "c34034d2ca668b70fcae028ce25d27bdbcc9be7196037ee31b83541306c1c195"
INIT_ELF_SHA = "25669e2d4a731589e6b862a2a6cdfcd2bab8e66694a736b3ed78e079aba53d75"
BOARD_SHA = "9b8ea2ea75290134a0af4611f8873c2131246af0f7d3a70d7ced004754245019"
INITRD_SHA = "1ea62cc0ce69eb63f1312956f4a67c69153a83377f096cd04f3efa10b6708b19"
READER_TEST_SHA = "4828c6b1c2fd6a6824bccdecb0215e50a6b584393795bf6e389d53899a204bcc"
QUAL_SHA = "7d15453f5134493491006b0ade79d9771ee5c5133f7f5900ac0ea6c53527b70b"
CANDIDATE = "9be9caa6aa7346aa095dd7914134e8f7b0cd37a2fbc39e1e011164379ddadd13"
RAW = "e2d79f9359539f9e9a276975dd77591fee1bb801763571a2f6887dd20930d5aa"
SOURCE_PINS = {
    LAST / "terminal.json": "85658296a54a04c3badd9078ac4d7fd0e229440ed76af466f1a69bc67bab122b",
    LAST / "final-health.json": "c7763a3d51fd11d5b1811a2c1aedec8ec1b3edc8f443a27cbfe1cc8182635635",
    LAST / "rollback-result.json": "5c5a03266e33b37ca0e7507fec880ae4ecc3f8c7ca3c919c8ac2c99b635345c3",
}
# End artifact pins
old_bind, old_review, old_scope = prior.bind, prior.review, prior.scope
old_observer, old_source = prior.observer, replug.observer_source


def calibrated_identity():
    terminal, final, rollback = [json.loads(base.pinned(LAST/name, SOURCE_PINS[LAST/name]))
                                 for name in ("terminal.json","final-health.json","rollback-result.json")]
    require(terminal["binding_sha256"] == final["binding_sha256"] == rollback["binding_sha256"]
            and terminal["version"] == final["version"] == rollback["version"] == OLD_PROFILE
            and terminal["verdict"] == "OBSERVED_ACM_STATUS_ORIGINAL_RETURNED"
            and terminal["candidate_attempts"] == terminal["rollback_attempts"] == 1
            and terminal["candidate_replay_permitted"] is terminal["rollback_replay_permitted"] is False
            and rollback["classification"] == "odin_transfer_completed" and rollback["replay_permitted"] is False
            and rollback["receipt"]["ap"]["sha256"] == live.parent.ORIGINAL
            and rollback["receipt"]["ap"]["path"] == str(live.parent.ORIGINAL_AP)
            and final["resident_boot_healthy"] is final["rollback_outcome_proved"] is final["rollback_transfer_completed"] is True
            and final["health"]["target"] == owner.TARGET, "prior connector trial closure differs")
    return base.source_fields(final["health"])


def pair():
    data, meta = [json.loads(base.pinned(f,pin)) for f,pin in ((PAIR,PAIR_SHA),(STAGE,STAGE_SHA))]
    key = data["nonce"]
    reader = live.parent.inherited().profile.reader()
    require(data["device_commands"] == 0 and data["clear_frames_absent_from_both_boots"] is True
            and data["target"] == "SM-G986N/y2q/G986NKSS8IYC2" and meta["profile"] == "acm-nonce-h0"
            and meta["nonce"] == key and meta["raw"] == data["raw"] == RAW and key != reader.PREVIOUS_KEY
            and data["offline_reader_sha256"] == live.prior.prior.sha_file(live.SOURCE/"tlmm_live_h0.py")
            and meta["stages"] == {k:hashlib.sha256(v).hexdigest() for k,v in reader.frames(key).items()}
            and base.pinned(HEADER,HEADER_SHA) == f'#define Y2Q_BUILD_ID "{key}"\n'.encode()
            and meta["init_elf"] == INIT_ELF_SHA and meta["initrd"] == INITRD_SHA and meta["board"] == BOARD_SHA,
            "nonce candidate build differs")
    for role,path,pin in (("candidate",PAIR.with_name("AP.tar.md5"),CANDIDATE),
                          ("rollback",live.parent.ORIGINAL_AP,live.parent.ORIGINAL)):
        archive=data["archives"][role]
        require(archive["ap"]["path"]==str(path) and archive["ap"]["sha256"]==pin
                and archive["only_member"]["name"]=="boot.img.lz4" and archive["decoded_boot"]["size"]==67108864,
                "boot archive differs")
    return {**data["archives"], "nonce":key}


def observer_source():
    data = old_source()
    changes = [(b"    fd = os.open(endpoint, os.O_RDONLY |",
                b"    require(time.time() < outer['expires'], 'expired nonce grant at tty open')\n"
                b"    fd = os.open(endpoint, os.O_RDWR |"),
               (b"raw = bounded_read(fd, banner, min(deadline, time.monotonic()+left))",
                b"io_end = min(deadline, time.monotonic()+left)\n"
                b"                    raw = bounded_read(fd, banner, io_end)\n"
                b"                    ask_once(run, intent, fd, chosen, raw, io_end)")]
    for before,after in changes:
        require(data.count(before)==1, "nonce tty handoff or read site differs")
        data=data.replace(before,after)
    return data


@cache
def protocol():
    source = base.pinned(WIRE, WIRE_SHA)
    dep = b"from tlmm_live_h0 import report"
    require(source.count(dep)==1, "nonce field decoder import changed")
    module = types.ModuleType("_s20_nonce_protocol")
    module.report = live.parent.inherited().profile.reader().report
    exec(compile(source.replace(dep,b""),str(WIRE),"exec"),module.__dict__)
    return module


@cache
def observer():
    o = old_observer()
    def ask_once(run, intent, fd, chosen, ready, end):
        exchange.exchange(o, protocol(), run, intent, fd, chosen, ready, end)
    o.ask_once = ask_once
    return o


def proof(run, transfer):
    passive = live.proof(run,transfer)
    t=base.ticket_dir(run)
    raw = base.get(t,"acm-raw") if transfer and (t/"acm-raw.json").is_file() else None
    result = exchange.outcome(observer(),protocol(),run,raw) if transfer else {"state":"transfer_unproved"}
    return dict(**passive,roundtrip=result)


def verdict(classification,claim,rollback):
    require(claim=="NO_PROOF" and rollback is True, "original return is unproved")
    run=stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    result=proof(run,classification=="odin_transfer_completed")["roundtrip"]
    if result["state"]=="matched":
        if result["value"]=="7bb":
            return "PROVED_ACM_NONCE_7BB_ORIGINAL_RETURNED", True
        return "OBSERVED_ACM_NONCE_OTHER_STATE_ORIGINAL_RETURNED",False
    return "NO_PROOF_ACM_NONCE_ORIGINAL_RETURNED",False


def render(result,run):
    if result.get("schema")=="s20plus_g986n_b0_terminal_v1" and result["binding_sha256"] is not None:
        prep=owner.engine.read_json(run/"prepared.json","binding")
        print(json.dumps(dict(status="USB2_NONCE_RESULT",**proof(run,live.acm.candidate_transfer_proved(run,prep)))),flush=True)
    return result


def review():
    record=old_review()
    section=base.view.read_file(owner.CONTRACT).decode().split(OLD_HEADING,1)[1].split("\n## ",1)[0]
    record["inherited_target_sections"][OLD_HEADING.strip()]=hashlib.sha256(section.encode()).hexdigest()
    record["frozen"].update({str(PREVIOUS):PREVIOUS_SHA,str(WIRE):WIRE_SHA,str(EXCHANGE):EXCHANGE_SHA})
    record["schema"]="s20plus_one_usb2_nonce_attended_v1"
    return record


def scope():
    return {**old_scope(), "passive_acm":"same-port-ready-pair-then-one-fixed-nonce",
            "acm_request_max":1,"request_bytes":74,"reply_bytes":78,"reply_stream_max":exchange.MAX_REPLY_STREAM}


def _configure_runtime(module):
    prior._configure_runtime(module)


def bind():
    for name in ("ACTIVE","SCRIPT","PROFILE","PREFIX","HEADING","RUN_ROOT","EXP","LAST","PAIR","STAGE","QUAL",
                 "TEST","READER_TEST","HEADER","INIT_ELF","INITRD","BOARD","PAIR_SHA","STAGE_SHA","QUAL_SHA",
                 "READER_TEST_SHA","HEADER_SHA","INIT_ELF_SHA","INITRD_SHA","BOARD_SHA","CANDIDATE","RAW",
                 "SOURCE_PINS","scope","review","observer"):
        setattr(prior,name,globals()[name])
    replug.calibrated_identity, replug.observer_source = calibrated_identity, observer_source
    live.pair, live.BUILD, live.BUILD_SHA = pair, BUILD, BUILD_SHA
    live.render, live.verdict = render, verdict
    old_bind()
    stage._configure_runtime = _configure_runtime
    stage.APPROVAL = "S20PLUS-G986N-ACM-NONCE-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-ACM-NONCE-ARRIVAL:"


def main(argv):
    prior.ACTIVE, prior.bind = ACTIVE, bind
    prior.main(argv)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception as error:
        if "--validate-host" in sys.argv:
            import traceback
            traceback.print_exc()
        print(json.dumps(dict(status="STOP_ACM_NONCE", error=type(error).__name__,
                              reason=str(error)[:180] if isinstance(error,(owner.Stop,ValueError)) else "")))
        raise SystemExit(2)
