#!/usr/bin/env python3
"""One attended upstream GPIO reservation trial and same-boot original Magisk readback."""
import hashlib
import json
from pathlib import Path
import sys

import s20plus_g986n_mainline_stage_f1 as stage

SCRIPT = Path(__file__).resolve()
ACTIVE = True
PREVIOUS = SCRIPT.with_name("s20plus_g986n_tlmm_gpio_f1.py")
PREVIOUS_SHA = "b7fb9f14058a86f9bce49dd21e63e87d59e9abfe35957d2bd58940133c06275a"
prior = stage.load(PREVIOUS, "_s20_reserved_previous", PREVIOUS_SHA)
base, owner, parent, require = prior.base, prior.owner, prior.parent, prior.require
OLD_REVIEW, OLD_BIND, OLD_HEADING = prior.review, prior.bind, prior.HEADING
OLD_SCOPE = prior.prior.scope
acm = prior.prior.prior.cstage
PREVIOUS_PAIR = prior.EXP.with_name("s20plus-y2q-tlmm-direction-h0-20261129") / "packaged/pair.json"
PREVIOUS_PAIR_SHA = "bf3eec64d45d2dd3243652df21bb7c19ba5f5175a658acea04b1a776793bb89f"
PROFILE = "s20plus-g986n-tlmm-reserved-f1"
HEADING = "## S20+ upstream GPIO reservation attended trial\n"
PREFIX = "S20PLUS-G986N-TLMM-RESERVED-F1-APPROVE:"
RUN_ROOT = prior.RUN_ROOT.with_name(PROFILE)
LAST = prior.RUN_ROOT.with_name("s20plus-g986n-tlmm-direction-f1") / "run-1795891466736328792"
EXP = prior.EXP.with_name("s20plus-y2q-tlmm-reserved-h0-20261129")
SOURCE = parent.SOURCE
PAIR, STAGE = EXP / "packaged/pair.json", EXP / "candidate/stage.json"
QUAL = EXP / "physical-preparation/qualification.json"
BUILD, READER = SOURCE / "build_tlmm_reserved_h0.py", SOURCE / "reserved_return_reader.py"
FILTER, WRITER = SOURCE / "reserved-return-filter.awk", SOURCE / "tlmm-reserved-hooks.patch"
TEST = READER_TEST = parent.ROOT / "tests/test_s20plus_g986n_tlmm_reserved_f1.py"
HEADER, INIT_ELF = EXP / "candidate/build-id.h", EXP / "candidate/ramfs/init"
BOARD, INITRD = EXP / "candidate/handoff/bound-board.dtb", EXP / "candidate/handoff/bound-initrd.gz"
CANDIDATE = "41f4b5f7207a49b67b40931eeb0d698c5974ad2e2d8423cfa943d66204208d59"
RAW = "3a84570f90ee321dcc7fba075a20d0f5ce07b498ab43451e575f30b11ec20216"
# PINS
PAIR_SHA = "b88bebda0898018d4a2655aae43821c5b06feb5b93fb7629f056c5391ca7108d"
STAGE_SHA = "93eff2a643df4f3dde95a88ff74db428ee0de2af741fc4813929113448623e38"
BUILD_SHA = "78626bb0ba601c998bf0eef54e7f592cd932f3b36e0c5137393a631d22af47ea"
READER_SHA = "7c90b007dce356529a71dde6ce53941e115957565643dca2377c4979cd13eafe"
FILTER_SHA = "8d6bc870df81dd5b3a2cfe8c24a83cd9641b6b54c459391d8c48b58ce4ce5558"
WRITER_SHA = "1ef842cd9d3216fc78443fd674afa3af1405d4b353e296060848b02df167c4f9"
READER_TEST_SHA = "894456595b4d9e56463e4ec1078c0548b5649a2c4754f37cd5d4c5c8273dea57"
HEADER_SHA = "570fd91b99586edf5789e6aed2d65d8346d5fcecd9a926b15ef195920bb25452"
INIT_ELF_SHA = "d5503743dc5fecee97ed66a0d8a39b096b8a8cc4fc757941c842dfdfe8dc4981"
INITRD_SHA = "14e0c938a85f065ef0575cba93c0998519a7195adf521d189ca0c16779827034"
BOARD_SHA = "9b8ea2ea75290134a0af4611f8873c2131246af0f7d3a70d7ced004754245019"
QUAL_SHA = "8e6c0fbaa7fbfc8ad2f82aa32df8328831cf22098578a9a0e088c6b1dc6080b6"
SOURCE_PINS = {
    LAST / "terminal.json": "914b5bfc3ca2b003d5fbf69bc98a2aa73181da2e087239bbc28896e180977188",
    LAST / "final-health.json": "b3766d3521a66929eea9d0b39f6bce1e0c64069eef64605071095b20e96db6f2",
    LAST / "rollback-result.json": "3a357d39724ce45f6ceea30f1361f7c32ee42c111a61392829f1a7fb29ba492b",
}


def calibrated_identity():
    records = {p.stem: json.loads(base.pinned(p, pin)) for p, pin in SOURCE_PINS.items()}
    final, terminal, rollback = (records[name] for name in ("final-health", "terminal", "rollback-result"))
    require(final["binding_sha256"] == terminal["binding_sha256"] == rollback["binding_sha256"]
            and final["version"] == terminal["version"] == rollback["version"] == "s20plus-g986n-tlmm-direction-f1"
            and terminal["verdict"] == "OBSERVED_GPIO_CTL_BEFORE_DIRECTION_CALLBACK_RETURN_ORIGINAL_RETURNED"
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
            and data["target"] == "SM-G986N/y2q/G986NKSS8IYC2" and meta["profile"] == "tlmm-reserved-h0"
            and nonce != earlier["nonce"] == probe.PREVIOUS_KEY
            and meta["nonce"] == nonce and data["raw"] == meta["raw"] == RAW
            and data["offline_reader_sha256"] == prior.prior.sha_file(SOURCE / "tlmm_reserved_h0.py")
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
    record["schema"] = "s20plus_reserved_attended_v1"
    return record


def scope():
    return {**OLD_SCOPE(), "byte_stores_max": 3160, "qualified_direction_reads": 173,
            "reserved_gpio_ranges": [[20, 4], [40, 4]], "scan_stdout_maximum": 8293}


verdict, render = prior.verdict, prior.render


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
    stage.APPROVAL = "S20PLUS-G986N-TLMM-RESERVED-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-TLMM-RESERVED-ARRIVAL:"


def main(argv):
    prior.ACTIVE, prior.bind = ACTIVE, bind
    prior.main(argv)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception as exc:
        print(json.dumps(dict(status="STOP_TLMM_RESERVED", error=type(exc).__name__,
                              reason=str(exc)[:180] if isinstance(exc, (owner.Stop, ValueError)) else "")))
        raise SystemExit(2)
