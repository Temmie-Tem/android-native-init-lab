#!/usr/bin/env python3
"""One attended per-line GPIO direction trial and same-boot original Magisk readback."""
import hashlib
import json
from pathlib import Path
import sys

import s20plus_g986n_mainline_stage_f1 as stage

SCRIPT = Path(__file__).resolve()
ACTIVE = False
PREVIOUS = SCRIPT.with_name("s20plus_g986n_tlmm_gpio_f1.py")
PREVIOUS_SHA = "b7fb9f14058a86f9bce49dd21e63e87d59e9abfe35957d2bd58940133c06275a"
prior = stage.load(PREVIOUS, "_s20_direction_previous", PREVIOUS_SHA)
base, owner, parent, require = prior.base, prior.owner, prior.parent, prior.require
OLD_REVIEW, OLD_BIND, OLD_HEADING = prior.review, prior.bind, prior.HEADING
OLD_SCOPE = prior.prior.scope
acm = prior.prior.prior.cstage
PREVIOUS_PAIR, PREVIOUS_PAIR_SHA = prior.PAIR, prior.PAIR_SHA
PROFILE = "s20plus-g986n-tlmm-direction-f1"
HEADING = "## S20+ per-line GPIO direction attended trial\n"
PREFIX = "S20PLUS-G986N-TLMM-DIRECTION-F1-APPROVE:"
RUN_ROOT = prior.RUN_ROOT.with_name(PROFILE)
LAST = prior.RUN_ROOT / "run-1795876893319878903"
EXP = prior.EXP.with_name("s20plus-y2q-tlmm-direction-h0-20261129")
SOURCE = parent.SOURCE
PAIR, STAGE = EXP / "packaged/pair.json", EXP / "candidate/stage.json"
QUAL = EXP / "physical-preparation/qualification.json"
BUILD, READER = SOURCE / "build_tlmm_direction_h0.py", SOURCE / "direction_return_reader.py"
FILTER, WRITER = SOURCE / "direction-return-filter.awk", SOURCE / "tlmm-direction-hooks.patch"
TEST = READER_TEST = parent.ROOT / "tests/test_s20plus_g986n_tlmm_direction_f1.py"
HEADER, INIT_ELF = EXP / "candidate/build-id.h", EXP / "candidate/ramfs/init"
BOARD, INITRD = EXP / "candidate/handoff/bound-board.dtb", EXP / "candidate/handoff/bound-initrd.gz"
CANDIDATE = "ad10a1272fbdeca655cee8b8c092e396e48794af4983262ee24a81777729b1dc"
RAW = "1fb96516ada1116d4ba4da23692f77dfefbbf3724942a507c0016d7c076fabb4"
# PINS
PAIR_SHA = "bf3eec64d45d2dd3243652df21bb7c19ba5f5175a658acea04b1a776793bb89f"
STAGE_SHA = "78ea70c8f323a03edb0d07257f16fbe700ef74d7dc744435484d84e00241d5fa"
BUILD_SHA = "7578c55051af4d74b790bbed224c09158da7542a00a4adfb1a988d5a4a52bb70"
READER_SHA = "83a96851a4688a79cda7241e1672b0fa9a308cd225e6cd264ea0764278615711"
FILTER_SHA = "86eac2ec244d1e03ce0e6c6b71b2f77a5a751b879b958464730ce417ef01fff5"
WRITER_SHA = "0081a00b8f3b8af75c8050682fe6fe006290632945007f37c223e9e7811085f4"
READER_TEST_SHA = "73723269995f6b6a1b04315f08dfbdd8b3e973ab27c7250e58c0e407db52d509"
HEADER_SHA = "122de59d970b0c036835906950e7d3e1c41711dde540791fd068d22ed0cb5a09"
INIT_ELF_SHA = "ea920891732c403df819e04e6657f355bda66b290c162a2fcbb29e74a7aeec98"
INITRD_SHA = "5811624b6a09c2f4bc3f8d67877cf87f699590225f97cddfce3b69697508d1d1"
BOARD_SHA = "541e220217f8bf0b65d4c18743a4ae6f8e7c35d6e5d9bc4497cda99655b433b8"
QUAL_SHA = "9a9c2a264d0743512637b33e6183ede51e3fa2ee86f0ceb1bfe4db5dbbae0b7e"
SOURCE_PINS = {
    LAST / "terminal.json": "a5756875b5e74006493aa1337169257c4021255e7f3614d98163d6838045aec1",
    LAST / "final-health.json": "f48ca96698b5cb7089746aa7bc58b776ac384408fd2b0e680c4a63cb6f107aad",
    LAST / "rollback-result.json": "39fa54012051eb821f7561111b4127f8eb41945eedc57c3d8498a7cd8a9d8760",
}


def calibrated_identity():
    records = {p.stem: json.loads(base.pinned(p, pin)) for p, pin in SOURCE_PINS.items()}
    final, terminal, rollback = (records[name] for name in ("final-health", "terminal", "rollback-result"))
    require(final["binding_sha256"] == terminal["binding_sha256"] == rollback["binding_sha256"]
            and final["version"] == terminal["version"] == rollback["version"] == "s20plus-g986n-tlmm-gpio-f1"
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
            and data["target"] == "SM-G986N/y2q/G986NKSS8IYC2" and meta["profile"] == "tlmm-direction-h0"
            and nonce != earlier["nonce"] == probe.PREVIOUS_KEY
            and meta["nonce"] == nonce and data["raw"] == meta["raw"] == RAW
            and data["offline_reader_sha256"] == prior.prior.sha_file(SOURCE / "tlmm_direction_h0.py")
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
    for name in ("tlmm_direction_h0.py", "gpio_return_reader.py"):
        record["frozen"][str(SOURCE / name)] = prior.prior.sha_file(SOURCE / name)
    record["frozen"][str(PREVIOUS_PAIR)] = PREVIOUS_PAIR_SHA
    record["schema"] = "s20plus_direction_attended_v1"
    return record


def scope():
    return {**OLD_SCOPE(), "direction_publications_max": 362, "byte_stores_max": 20536,
            "qualified_direction_reads": 177, "scan_stdout_maximum": 1152}


def proof(run, transfer_proved):
    engine = owner.engine
    prep = engine.read_json(run / "prepared.json", "GPIO binding")
    final = engine.read_json(run / "final-health.json", "original health")
    log = stage.first_return(run, prep, final)
    require(log == engine.read_json(run / stage.paths("return")[2], "return evidence"), "GPIO receipt differs")
    complete = transfer_proved and log["state"] == "complete"
    usb = acm.observe_acm_result(run, prep, transfer_proved=transfer_proved)
    return dict(state=log["state"], last_candidate_attempt="unknown", usb_pid1=usb,
                pairs=log["pairs"] if complete else [], windows=log.get("windows"),
                direction_slots=log.get("direction_slots"), ignored=log.get("ignored"))


def verdict(classification, claim, rollback):
    require(claim == "NO_PROOF" and rollback is True, "unexpected transport claim or unproved recovery")
    run = stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    result = proof(run, classification == "odin_transfer_completed")
    labels = []
    if result["pairs"]:
        labels.append("GPIO_CTL_BEFORE")
    if any(pair["returned_gpio"] is not None for pair in result["pairs"]):
        labels.append("DIRECTION_CALLBACK_RETURN")
    if result["usb_pid1"] == "pid1_exact":
        labels.append("ACM_PID1")
    if labels:
        return "OBSERVED_" + "_".join(labels) + "_ORIGINAL_RETURNED", True
    return "NO_PROOF_DIRECTION_ORIGINAL_RETURNED", False


def render(result, run):
    if result.get("schema") == "s20plus_g986n_b0_terminal_v1" and result["binding_sha256"] is not None:
        prep = owner.engine.read_json(run / "prepared.json", "binding")
        proved = acm.candidate_transfer_proved(run, prep)
        print(json.dumps(dict(status="GPIO_DIRECTION_WITNESSES", **proof(run, proved))), flush=True)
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
    OLD_BIND()
    stage._configure_runtime = _configure_runtime
    stage.APPROVAL = "S20PLUS-G986N-TLMM-DIRECTION-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-TLMM-DIRECTION-ARRIVAL:"


def main(argv):
    prior.ACTIVE, prior.bind = ACTIVE, bind
    prior.main(argv)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception as exc:
        print(json.dumps(dict(status="STOP_TLMM_DIRECTION", error=type(exc).__name__,
                              reason=str(exc)[:180] if isinstance(exc, (owner.Stop, ValueError)) else "")))
        raise SystemExit(2)
