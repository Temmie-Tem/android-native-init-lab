#!/usr/bin/env python3
"""One attended RAM/ACM milestone trial with immediate host Download notification."""
from functools import cache
import hashlib
import os
import time
import json
from pathlib import Path
import sys

import s20plus_g986n_mainline_stage_f1 as stage

SCRIPT = Path(__file__).resolve()
ACTIVE = True
PREVIOUS = SCRIPT.with_name("s20plus_g986n_tlmm_gpio_f1.py")
PREVIOUS_SHA = "b7fb9f14058a86f9bce49dd21e63e87d59e9abfe35957d2bd58940133c06275a"
prior = stage.load(PREVIOUS, "_s20_live_gpio_previous", PREVIOUS_SHA)
base, owner, parent, require = prior.base, prior.owner, prior.parent, prior.require
OLD_REVIEW, OLD_BIND, OLD_HEADING = prior.review, prior.bind, prior.HEADING
OLD_SCOPE = prior.prior.scope
acm = prior.prior.prior.cstage
PREVIOUS_PAIR = prior.EXP.with_name("s20plus-y2q-tlmm-reserved-h0-20261129") / "packaged/pair.json"
PREVIOUS_PAIR_SHA = "b88bebda0898018d4a2655aae43821c5b06feb5b93fb7629f056c5391ca7108d"
PROFILE = "s20plus-g986n-tlmm-live-f1"
HEADING = "## S20+ RAM and live ACM attended trial\n"
PREFIX = "S20PLUS-G986N-TLMM-LIVE-F1-APPROVE:"
RUN_ROOT = prior.RUN_ROOT.with_name(PROFILE)
LAST = prior.RUN_ROOT.with_name("s20plus-g986n-tlmm-reserved-f1") / "run-1795893866079887990"
EXP = prior.EXP.with_name("s20plus-y2q-tlmm-live-h0-20261129")
SOURCE = parent.SOURCE
PAIR, STAGE = EXP / "packaged/pair.json", EXP / "candidate/stage.json"
QUAL = EXP / "physical-preparation/qualification.json"
BUILD, READER = SOURCE / "build_tlmm_live_h0.py", SOURCE / "live_return_reader.py"
FILTER, WRITER = SOURCE / "live-return-report.awk", SOURCE / "tlmm-live-hooks.patch"
TEST = READER_TEST = parent.ROOT / "tests/test_s20plus_g986n_tlmm_live_f1.py"
HEADER, INIT_ELF = EXP / "candidate/build-id.h", EXP / "candidate/ramfs/init"
BOARD, INITRD = EXP / "candidate/handoff/bound-board.dtb", EXP / "candidate/handoff/bound-initrd.gz"
CANDIDATE = "4cde39736a2a422581f1b9f6a3b4d39f2424228e9fc1f5b0a1ef0e1d7dbf37b9"
RAW = "c4bd2f1863a9ec2c71987140374c62966152c18b43e01063278662545f706572"
# PINS
PAIR_SHA = "f350b706f9c461a60900d90fe2254d9eea4744e2d52a9f9ca2432d67a1e1c89a"
STAGE_SHA = "bf79f81eddd734b688832d76b14a14f1975053d5336bd66f17908a1645690a7c"
BUILD_SHA = "522fa9de5de85ad684542eb3185250f63ae883870e4f88820f6f73c1f0325bcf"
READER_SHA = "2aae10eab3f65de964a929f92dbc3cd6797bb809b934adcab9513fb090512299"
FILTER_SHA = "43c3928aec6ab5628acbbec25c40b358d8b5bffcb30cc159fd88c45981f289e5"
WRITER_SHA = "865e44b2140e766b314c113c0ea1de5b6499a278d4a26825d687e75607851e78"
READER_TEST_SHA = "02408084519924c57d397965db913a717f10f7fa062d07c588db2f8aeed29b6f"
HEADER_SHA = "371e44ab9ec18d1571617263a5e9e13dab037e1f2b6f5a05ac6172b91710499e"
INIT_ELF_SHA = "c9376289b592ab68e8ec49ea85b2f01bfe8e4ce880fa3dae7014e4f11a8b1eea"
INITRD_SHA = "96180b7a85cf94149b817893672fb6811a5c90d5921031775ec76d8ff897dd46"
BOARD_SHA = "9b8ea2ea75290134a0af4611f8873c2131246af0f7d3a70d7ced004754245019"
QUAL_SHA = "76e4f331afc359cd15fcd28bfdda36e9eb1197d4c849a4aa6f78346e6f8b61cc"
SOURCE_PINS = {
    LAST / "terminal.json": "dbd142efb1216c740bfdbeb3f7d6130424a5799c938e9eaa47951e965b0d3c3e",
    LAST / "final-health.json": "b6a9dea4eeed7457d21cda0f873ab8e19ceaafb767fbf97c1f5a2da8fda07534",
    LAST / "rollback-result.json": "8925168c403c36004693b06840bd3808e4d500ea48b34edb5e9ec1ff0c67e571",
}


def calibrated_identity():
    records = {p.stem: json.loads(base.pinned(p, pin)) for p, pin in SOURCE_PINS.items()}
    final, terminal, rollback = (records[name] for name in ("final-health", "terminal", "rollback-result"))
    require(final["binding_sha256"] == terminal["binding_sha256"] == rollback["binding_sha256"]
            and final["version"] == terminal["version"] == rollback["version"] == "s20plus-g986n-tlmm-reserved-f1"
            and terminal["verdict"] == "NO_PROOF_GPIO_ORIGINAL_RETURNED"
            and terminal["candidate_attempts"] == terminal["rollback_attempts"] == 1
            and terminal["candidate_replay_permitted"] is terminal["rollback_replay_permitted"] is False
            and rollback["classification"] == "odin_transfer_completed" and rollback["replay_permitted"] is False
            and rollback["receipt"]["ap"]["sha256"] == parent.ORIGINAL
            and rollback["receipt"]["ap"]["path"] == str(parent.ORIGINAL_AP)
            and final["resident_boot_healthy"] is final["rollback_outcome_proved"] is final["rollback_transfer_completed"] is True
            and final["health"]["target"] == owner.TARGET, "previous original Magisk closure differs")
    return base.source_fields(final["health"])


def pair():
    data = json.loads(base.pinned(PAIR, PAIR_SHA))
    meta = json.loads(base.pinned(STAGE, STAGE_SHA))
    nonce = data["nonce"]
    earlier = json.loads(base.pinned(PREVIOUS_PAIR, PREVIOUS_PAIR_SHA))
    probe = parent.inherited().profile.reader()
    require(data["device_commands"] == 0 and data["clear_frames_absent_from_both_boots"] is True
            and data["target"] == "SM-G986N/y2q/G986NKSS8IYC2" and meta["profile"] == "tlmm-live-h0"
            and nonce != earlier["nonce"] == probe.PREVIOUS_KEY
            and meta["nonce"] == nonce and data["raw"] == meta["raw"] == RAW
            and data["offline_reader_sha256"] == prior.prior.sha_file(SOURCE / "tlmm_live_h0.py")
            and meta["stages"] == {k: hashlib.sha256(v).hexdigest() for k,v in probe.frames(nonce).items()}
            and base.pinned(HEADER, HEADER_SHA) == f'#define Y2Q_BUILD_ID "{nonce}"\n'.encode()
            and meta["init_elf"] == INIT_ELF_SHA and meta["initrd"] == INITRD_SHA and meta["board"] == BOARD_SHA,
            "qualified direction build differs")
    for role, path, pin in (("candidate", PAIR.with_name("AP.tar.md5"), CANDIDATE),
                            ("rollback", parent.ORIGINAL_AP, parent.ORIGINAL)):
        part = data["archives"][role]
        require(part["ap"]["path"] == str(path) and part["ap"]["sha256"] == pin
                and part["only_member"]["name"] == "boot.img.lz4" and part["decoded_boot"]["size"] == 67108864,
                "boot AP identity differs")
    return {**data["archives"], "nonce": nonce}


def review():
    record = OLD_REVIEW()
    policy = base.view.read_file(owner.CONTRACT).decode()
    require(policy.count(OLD_HEADING) == 1, "prior GPIO scope missing")
    section = policy.split(OLD_HEADING)[1].split("\n## ", 1)[0]
    record["inherited_target_sections"][OLD_HEADING.strip()] = hashlib.sha256(section.encode()).hexdigest()
    record["frozen"][str(PREVIOUS)] = PREVIOUS_SHA
    for name in ("tlmm_reserved_h0.py", "gpio_return_reader.py", "direction_return_reader.py",
                 "tlmm_direction_h0.py", "direction-return-filter.awk", "gpio-return-filter.awk"):
        record["frozen"][str(SOURCE / name)] = prior.prior.sha_file(SOURCE / name)
    record["frozen"][str(PREVIOUS_PAIR)] = PREVIOUS_PAIR_SHA
    record["frozen"][str(NOTICE)] = NOTICE_SHA
    record["frozen"][str(SOURCE/"reserved_return_reader.py")] = prior.prior.sha_file(SOURCE/"reserved_return_reader.py")
    record["schema"] = "s20plus_live_acm_attended_v1"
    return record


def scope():
    return {**OLD_SCOPE(), "byte_stores_max": 3160, "qualified_direction_reads": 173,
            "reserved_gpio_ranges": [[20, 4], [40, 4]], "scan_stdout_maximum": 256,
            "passive_acm": "same-port-83-byte-banner-and-43-byte-status",
            "host_download_notice": "fresh-owner-cue-popup-and-sound"}


NOTICE = SCRIPT.with_name("s20plus_g986n_download_notice.py")
NOTICE_SHA = "e85177d6c034069af0554e476456d5d5358038a70d58530246806a93f0f8b8fe"
notice = stage.load(NOTICE, "_s20_live_notice", NOTICE_SHA)
original_observer = parent.observer
pid_profile = parent.inherited().profile
original_acm_source = pid_profile.acm_source


def eligible(run, expires):
    try:
        if run.parent != RUN_ROOT or not 0 < expires-time.time() <= 900:
            return False
        guard = owner.strict_private(owner.GUARD,compact=True)
        arm_file = run/"physical-rollback-intent.json"
        arm = owner.strict_private(arm_file,compact=True)
        cue_file = base.ticket_dir(run)/"physical-cue.json"
        cue = owner.strict_private(cue_file,compact=True)
        return (guard["run_dir"] == str(run) and guard["version"] == arm["version"] == PROFILE
                and guard["candidate_sha256"] == CANDIDATE and guard["unresolved"] is True
                and arm["branch"] == "attended-entry-required" and arm["baseline"]["endpoint_count"] == 0
                and 0 <= time.time()-cue_file.stat().st_mtime < 20
                and expires == arm["expires_unix"] and cue == dict(run=str(run),expires=expires,
                    arm_sha256=hashlib.sha256(base.view.read_file(arm_file)).hexdigest())
                and not any(os.path.lexists(run/name) for name in ("physical-observation-miss.json",
                    "physical-rollback-arrival.json","rollback-intent.json","terminal.json")))
    except (KeyError,TypeError,OSError,ValueError,owner.Stop):
        return False


def observer_source():
    data = original_acm_source()
    for old,new in ((b"if expected in buf:", b"if finished(bytes(buf), expected):"),
                    (b"subprocess.Popen(namespace, env=env, stdin=child)",
                     b"notice.child_process(namespace, env=env, stdin=child, run=run, eligible=eligible)")):
        require(data.count(old)==1,"dedicated ACM receive or launch path changed")
        data=data.replace(old,new)
    return data


@cache
def live_observer():
    module = original_observer()
    serial, banner = module.witness()
    reader = pid_profile.reader()
    def decode(data):
        try:
            return reader.acm(data,serial,serial[4:])
        except ValueError:
            return None
    def finished(data, expected):
        return expected == banner and decode(data) is not None
    original_derive = module.derive
    def derive(raw, intent):
        value = original_derive(raw,intent)
        value["live_status"] = decode(bytes.fromhex(raw["stream_hex"])) if value["state"]=="pid1_exact" else None
        return value
    module.finished, module.derive = finished, derive
    module.notice, module.eligible = notice, eligible
    return module


def proof(run, transfer):
    prepared = owner.engine.read_json(run/"prepared.json","binding")
    final = owner.engine.read_json(run/"final-health.json","original health")
    log = stage.first_return(run,prepared,final)
    require(log == owner.engine.read_json(run/stage.paths("return")[2],"return evidence"),"return evidence differs")
    state = acm.observe_acm_result(run,prepared,transfer_proved=transfer)
    # observe_acm_result validates the saved summary against the bounded raw stream.
    live = base.get(base.ticket_dir(run),"acm-evidence")["live_status"] if state=="pid1_exact" else None
    return dict(usb_pid1=state,acm=live,return_state=log["state"],
                retained=log["slot_reports"] if transfer and log["state"]=="complete" else [])


def verdict(classification,claim,rollback):
    require(claim=="NO_PROOF" and rollback is True,"unproved original return")
    run = stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    facts = proof(run,classification=="odin_transfer_completed")
    labels = []
    if facts["acm"] is not None:
        labels.append("ACM_STATUS")
    elif facts["usb_pid1"]=="pid1_exact":
        labels.append("ACM_PID1")
    if facts["retained"]:
        labels.append("RETAINED_SLOTS")
    if labels:
        return "OBSERVED_"+"_".join(labels)+"_ORIGINAL_RETURNED",True
    return "NO_PROOF_LIVE_GPIO_ORIGINAL_RETURNED",False


def render(result,run):
    if result.get("schema")=="s20plus_g986n_b0_terminal_v1" and result["binding_sha256"] is not None:
        prep=owner.engine.read_json(run/"prepared.json","binding")
        print(json.dumps(dict(status="LIVE_GPIO_WITNESSES",**proof(run,acm.candidate_transfer_proved(run,prep)))),flush=True)
    return result


def _configure_runtime(module):
    parent._configure_runtime(module)


def bind():
    for name in ("ACTIVE", "SCRIPT", "PROFILE", "PREFIX", "HEADING", "RUN_ROOT", "EXP", "PAIR", "STAGE", "QUAL",
                 "BUILD", "READER", "FILTER", "WRITER", "TEST", "READER_TEST", "HEADER", "INIT_ELF", "BOARD", "INITRD",
                 "PAIR_SHA", "STAGE_SHA", "BUILD_SHA", "READER_SHA", "FILTER_SHA", "WRITER_SHA", "READER_TEST_SHA",
                 "HEADER_SHA", "INIT_ELF_SHA", "BOARD_SHA", "INITRD_SHA", "CANDIDATE", "RAW", "QUAL_SHA", "SOURCE_PINS",
                 "pair", "calibrated_identity", "review", "verdict", "render"):
        setattr(prior, name, globals()[name])
    prior.prior.scope = scope
    parent.observer = live_observer
    pid_profile.acm_source = observer_source
    OLD_BIND()
    stage._configure_runtime = _configure_runtime
    stage.APPROVAL = "S20PLUS-G986N-TLMM-LIVE-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-TLMM-LIVE-ARRIVAL:"


def main(argv):
    prior.ACTIVE, prior.bind = ACTIVE, bind
    if argv[:1] != ["--in-source-view"] and "--recover" in argv:
        options = base.parser().parse_args(argv)
        require(options.run_dir is not None, "missing recovery run")
        bind()
        command = owner.namespace(argv,connected=True)
        with notice.child_process(command,run=options.run_dir,eligible=eligible,env=base.view.clean_environment()) as child:
            raise SystemExit(child.wait())
    prior.main(argv)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception as exc:
        print(json.dumps(dict(status="STOP_TLMM_LIVE", error=type(exc).__name__,
                              reason=str(exc)[:180] if isinstance(exc, (owner.Stop, ValueError)) else "")))
        raise SystemExit(2)
