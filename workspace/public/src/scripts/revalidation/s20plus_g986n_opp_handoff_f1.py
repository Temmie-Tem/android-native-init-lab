#!/usr/bin/env python3
"""One attended S20+ early handoff and OPP observation, with physical original return."""
import json
from pathlib import Path

import s20plus_g986n_opp_boot_f1 as trial

ACTIVE = True
SCRIPT = Path(__file__).resolve()
PROFILE = "s20plus-g986n-opp-handoff-f1"
HEADING = "## S20+ early handoff and OPP checkpoints in one boot\n"
stage, owner, require = trial.stage, trial.owner, trial.require
ROOT, PRIVATE = trial.view.ROOT, trial.view.PRIVATE
SOURCE = trial.SOURCE.with_name("se0-opp-handoff")
EXP = trial.EXP.with_name("s20plus-y2q-se0-opp-handoff-20261204")
RUN = trial.RUN.with_name(PROFILE)
LAST = trial.RUN / "run-1796368067040773893"
PREVIOUS = trial.SCRIPT
PREVIOUS_SHA = "4dd4b1167c94bd5d4923a9b464a7d9c074b383bc679414a2dc73a95e2854316f"
PAIR = EXP / "packaged/pair.json"
PINS = SOURCE / "qualification.json"
PINS_SHA = "ac0a36df117c7840718a43bb99792e4019e2a6481d0c996c36ec5fec67fd5a91"
COMMON = b"   The S20+ early handoff plus OPP boot checkpoint observation "
TEST = ROOT / "tests/test_s20plus_opp_handoff_readback.py"


def historical_source():
    records = {name: json.loads(trial.pinned(LAST / name, sha)) for name, sha in pins["previous"].items()}
    end, final, scan = (records[name] for name in
                        ("terminal.json", "final-health.json", "mainline-return-evidence.json"))
    candidate, rollback, arrival = (records[name] for name in
                                     ("candidate-result.json", "rollback-result.json", "physical-rollback-arrival.json"))
    require(end["verdict"] == "OPP_BOOT_STAGES_NO_PROOF_ORIGINAL_RETURNED" and
            all(row["binding_sha256"] == end["binding_sha256"] for row in (final, candidate, rollback, arrival)) and
            end["candidate_attempts"] == end["rollback_attempts"] == 1 and
            end["candidate_replay_permitted"] is end["rollback_replay_permitted"] is False and
            final["resident_boot_healthy"] is final["rollback_outcome_proved"] is
            final["rollback_transfer_completed"] is True and
            candidate["classification"] == rollback["classification"] == "odin_transfer_completed" and
            candidate["receipt"]["ap"]["sha256"] == pins["previous_candidate"] and
            rollback["receipt"]["ap"]["sha256"] == stage.ROLLBACK and
            candidate["replay_permitted"] is rollback["replay_permitted"] is False and
            final["health"]["target"] == owner.TARGET and
            final["health"]["topology_sha256"] == arrival["endpoint"]["topology_sha256"] and
            scan["phase"] == "return" and scan["state"] == "no_record" and scan["size"] == 2097136 and
            scan["boot_id_sha256"] == final["health"]["boot_id_sha256"],
            "previous OPP checkpoint experiment is not proved closed with the original")
    return final["health"]


def read_pair():
    data = json.loads(trial.pinned(PAIR, pins["pair"]))
    meta = json.loads(trial.pinned(EXP / "candidate/stage.json", pins["stage"]))
    require(data["kind"] == "HOST_ONLY_S20PLUS_Y2Q_STAGE_AP_PAIR" and
            data["target"] == "SM-G986N/y2q/G986NKSS8IYC2" and data["device_commands"] == 0 and
            data["clear_frames_absent_from_both_boots"] is True and
            meta["profile"] == "se0-opp-handoff-h0" and data["raw"] == meta["raw"] and
            data["nonce"] == meta["nonce"] and data["offline_reader_sha256"] == pins["source"][
                str((SOURCE / "reader.py").relative_to(ROOT))] and
            pins["readback"] == trial.digest(stage.reader.shell(data["nonce"], "0" * 64).encode()),
            "qualified handoff and OPP package differs")
    expected = {name: trial.digest(frame) for name, frame in stage.reader.early_frames(data["nonce"]).items()}
    require(expected == {name: meta["stages"][name] for name in expected}, "early build frames differ")
    for role, path, signature in (
        ("candidate", PAIR.with_name("AP.tar.md5"), pins["candidate"]),
        ("rollback", PRIVATE / "outputs/s20plus_g986n/boot_recovery_canary_b0_v1/rollback/AP.tar.md5", stage.ROLLBACK),
    ):
        part = data["archives"][role]
        require(part["ap"]["path"] == str(path) and part["ap"]["sha256"] == signature and
                part["only_member"]["name"] == "boot.img.lz4" and part["decoded_boot"]["size"] == 67108864,
                "boot-only pair identity differs")
    return dict(data["archives"], nonce=data["nonce"])


def scope():
    return dict(trial.base_scope(), diagnostic_bytes_per_kernel_entry=240, stage_publications_max=96,
                early_publications_max=2, stdout_maximum=640, candidate_host_commands=0,
                early_observation="individual exact stage presence, without cross-boot joining",
                candidate="same G4 kernel config and DT, pre-MMU handoff and late OPP checkpoints",
                cable_during_candidate="untouched for 180 seconds", i2c_mailbox_commands=0, ufs_commands=0)


def review():
    value = trial.base_review()
    details = trial.view.read_file(trial.DETAILS)
    require(details.count(COMMON) == 1 and
            trial.digest(details.split(COMMON, 1)[1].split(b"\n\n", 1)[0]) == pins["common_suffix"],
            "new handoff and OPP common scope differs")
    trial.pinned(PREVIOUS, PREVIOUS_SHA)
    historical_source()
    for relative, sha in pins["source"].items():
        trial.pinned(ROOT / relative, sha)
    for relative, sha in pins["qemu"].items():
        trial.pinned(EXP / relative, sha)
    return dict(value, schema="s20plus_opp_handoff_attended_v1", parent_opp_owner=owner.receipt(PREVIOUS),
                qualification=owner.receipt(PINS), previous_closure=pins["previous"],
                sources=pins["source"], host_results=pins["qemu"])


def verdict(classification, claim, rollback):
    run = stage.CURRENT_RUN.get()
    if run is None:
        run = Path(owner.runtime._require_live_transaction()["run_dir"])
    prepared = owner.engine.read_json(run / "prepared.json", "current binding")
    final = owner.engine.read_json(run / "final-health.json", "first return health")
    result = stage.first_return(run, prepared, final)
    require(result == owner.engine.read_json(run / stage.paths("return")[2], "stage evidence"),
            "first-return evidence differs")
    if classification == "odin_transfer_completed" and claim == "NO_PROOF" and rollback is True:
        if result["state"] == "observed":
            return "OPP_HANDOFF_CHECKPOINTS_OBSERVED_ORIGINAL_RETURNED", True
        if result["state"] == "early_observed":
            return "OPP_EARLY_HANDOFF_OBSERVED_ORIGINAL_RETURNED", True
    return "OPP_HANDOFF_NO_PROOF_ORIGINAL_RETURNED", False


def _configure_runtime(module):
    trial.base_configure(module)
    module.PHYSICAL_REBIND_CONFIRM_PREFIX = "S20PLUS-G986N-OPP-HANDOFF-REENUM:"


def main(argv=None):
    for name in ("ACTIVE", "SCRIPT", "PROFILE", "HEADING", "RUN", "SOURCE", "EXP", "PAIR", "PINS",
                 "read_pair", "scope", "review", "verdict", "historical_source", "_configure_runtime"):
        setattr(trial, name, globals()[name])
    trial.pins = pins
    trial.bind()
    stage.TEST = TEST
    stage.FILTER = SOURCE / "early-scan.awk"
    stage.APPROVAL = "S20PLUS-G986N-OPP-HANDOFF-F1-APPROVE:"
    stage.CONFIRM = "S20PLUS-G986N-OPP-HANDOFF-ARRIVAL:"
    return stage.main(argv)


if __name__ == "__main__":
    try:
        pins = json.loads(trial.pinned(PINS, PINS_SHA))
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, owner.Stop) as exc:
        print(json.dumps({"status": "STOP_S20_OPP_HANDOFF", "reason": str(exc)[:260]}))
        raise SystemExit(2)
