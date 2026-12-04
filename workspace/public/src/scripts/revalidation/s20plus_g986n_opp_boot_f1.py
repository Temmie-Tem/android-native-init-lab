#!/usr/bin/env python3
"""S20+ OPP boot stage receipts with one attended, physical-only return."""
import hashlib
import json
from pathlib import Path
import sys
import types

import s20plus_g986n_twrp_observe_source_view_v1 as view

ACTIVE = True
SCRIPT = Path(__file__).resolve()
PROFILE = "s20plus-g986n-opp-boot-f1"
HEADING = "## S20+ OPP boot stages without candidate USB\n"
PARENT = SCRIPT.with_name("s20plus_g986n_mainline_stage_f1.py")
PARENT_SHA = "0221e45351c305b00b15e66476d2296754dd675a03a45596fbf2dd2bdd58dce7"
SOURCE = view.ROOT / "workspace/public/src/mainline/s20plus_y2q_h0/se0-opp-boot"
EXP = view.PRIVATE / "analysis/s20plus-y2q-se0-opp-boot-20261204-r2"
RUN = view.PRIVATE / "runs" / PROFILE
G4 = view.PRIVATE / "runs/s20plus-g986n-se0-opp-f1/run-1796264156113436101"
PAIR = EXP / "packaged/pair.json"
PINS = SOURCE / "qualification.json"
PINS_SHA = "d8d392d6bd083619533cb34fe4518b6dd7a28c8aa33e9692a6399ab6ab379454"
DETAILS = view.ROOT / "docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md"
COMMON = b"   The S20+ USB-independent OPP boot-stage observation "
STDOUT = 640


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, sha):
    raw = view.read_file(path)
    if digest(raw) != sha:
        raise ValueError("changed OPP boot input " + path.name)
    return raw


def stage_adapter():
    path = pinned(PARENT, PARENT_SHA)
    edits = (
        (b"stdout_maximum=96", b"stdout_maximum=640"),
        (b"cap.read_stdout(handle, maximum=96)", b"cap.read_stdout(handle, maximum=640)"),
        (b"PAIR, 1639, PAIR_SHA", b"PAIR, len(view.read_file(PAIR)), PAIR_SHA"),
        (b"S20PLUS-G986N-MAINLINE-STAGE-PHYSICAL-REENUM:", b"S20PLUS-G986N-OPP-BOOT-REENUM:"),
    )
    for old, new in edits:
        if path.count(old) != 1:
            raise ValueError("retained stage owner shape differs")
        path = path.replace(old, new)
    name = "_s20_opp_boot_stage_owner"
    module = types.ModuleType(name)
    module.__file__ = str(PARENT)
    sys.modules[name] = module
    exec(compile(path, str(PARENT), "exec"), vars(module))
    return module


stage = stage_adapter()
owner, require = stage.owner, stage.require
base_review = stage.review_identity
base_preflight = stage.preflight
base_configure = stage._configure_runtime
pins = json.loads(pinned(PINS, PINS_SHA))


def historical_source():
    rows = {name: json.loads(pinned(G4 / name, sha)) for name, sha in pins["g4"].items()}
    terminal, health = rows["terminal.json"], rows["final-health.json"]
    rollback, arrival = rows["rollback-result.json"], rows["incident-download-arrival.json"]
    candidate = rows["candidate-result.json"]
    require(all(row["binding_sha256"] == terminal["binding_sha256"] for row in
                (health, rollback, candidate)) and
            rows["incident-identification-intent.json"]["binding"] == terminal["binding_sha256"] and
            arrival["intent"] == pins["g4"]["incident-identification-intent.json"] and
            terminal["verdict"] == "OPP_NO_PROOF_ORIGINAL_RETURNED" and
            terminal["candidate_attempts"] == terminal["rollback_attempts"] == 1 and
            terminal["candidate_replay_permitted"] is terminal["rollback_replay_permitted"] is False and
            terminal["rollback_transfer_completed"] is True and
            health["resident_boot_healthy"] is health["rollback_outcome_proved"] is
            health["rollback_transfer_completed"] is True and health["health"]["target"] == owner.TARGET and
            rollback["classification"] == candidate["classification"] == "odin_transfer_completed" and
            rollback["replay_permitted"] is candidate["replay_permitted"] is False and
            rollback["receipt"]["ap"]["sha256"] == stage.ROLLBACK and
            candidate["receipt"]["ap"]["sha256"] == pins["g4_candidate"] and
            arrival["endpoint"]["topology_sha256"] == health["health"]["topology_sha256"],
            "G4 original-only restoration closure differs")
    return health["health"]


def preflight(run, name, expected_serial=None):
    # Perform the fresh rooted check before Download and retain the measured identity.
    if name != "preflight-root":
        return base_preflight(run, name, expected_serial)
    owner.require_new_effect_owner_clear()
    health, serial = owner.original_health(run, name, expected_serial)
    prior = historical_source()
    require(all(health[key] == prior[key] for key in ("target", "serial_sha256", "topology_sha256")),
            "current Android differs from the proved G4 recovery endpoint")
    stage.recovery_matches(health)
    stage.acquire(run, "baseline", health, serial)
    evidence = stage.derive(run, "baseline", health)
    owner.engine.durable_json(run / stage.paths("baseline")[2], evidence)
    require(evidence["state"] == "no_record", "current baseline did not prove checkpoint absence")
    return health, serial


def read_pair():
    data = json.loads(pinned(PAIR, pins["pair"]))
    meta = json.loads(pinned(EXP / "candidate/stage.json", pins["stage"]))
    require(data["kind"] == "HOST_ONLY_S20PLUS_Y2Q_STAGE_AP_PAIR" and
            data["target"] == "SM-G986N/y2q/G986NKSS8IYC2" and
            data["device_commands"] == 0 and
            data["clear_frames_absent_from_both_boots"] is True and
            meta["profile"] == "se0-opp-boot-h0" and data["raw"] == meta["raw"] and
            data["nonce"] == meta["nonce"] and
            pins["readback"] == digest(stage.reader.shell(data["nonce"], "0" * 64).encode()),
            "qualified OPP boot pair differs")
    for role, ap, sha in (
        ("candidate", PAIR.with_name("AP.tar.md5"), pins["candidate"]),
        ("rollback", view.PRIVATE / "outputs/s20plus_g986n/boot_recovery_canary_b0_v1/rollback/AP.tar.md5",
         stage.ROLLBACK),
    ):
        part = data["archives"][role]
        require(part["ap"]["path"] == str(ap) and part["ap"]["sha256"] == sha and
                part["only_member"]["name"] == "boot.img.lz4" and part["decoded_boot"]["size"] == 67108864,
                "exact boot-only archive identity differs")
    return dict(data["archives"], nonce=data["nonce"])


def scope():
    return dict(base_scope(), candidate="G4 board and configuration with reserved RAM boot receipts",
                diagnostic_bytes_per_kernel_entry=240, stage_publications_max=96,
                inherited_worker_publications_max=32, stdout_maximum=STDOUT, i2c_mailbox_commands=0,
                pmic_commands=0, ufs_commands=0, candidate_host_commands=0,
                cable_during_candidate="untouched for 180 seconds", result="one snapshot at a time")


def review():
    value = base_review()
    details = view.read_file(DETAILS)
    require(details.count(COMMON) == 1 and
            digest(details.split(COMMON, 1)[1].split(b"\n\n", 1)[0]) == pins["common_suffix"],
            "common OPP boot clause differs")
    historical_source()
    value.update(schema="s20plus_opp_boot_attended_v1", prior_stage_owner=owner.receipt(PARENT),
                 qualification=owner.receipt(PINS), g4_closure=pins["g4"], sources=pins["source"],
                 host_results=pins["qemu"])
    for relative, sha in pins["source"].items():
        pinned(view.ROOT / relative, sha)
    for label, sha in pins["qemu"].items():
        pinned(EXP / f"vm-checkpoints-{label}/result.json", sha)
    return value


def verdict(classification, claim, rollback):
    run = stage.CURRENT_RUN.get()
    if run is None:
        run = Path(owner.runtime._require_live_transaction()["run_dir"])
    prepared = owner.engine.read_json(run / "prepared.json", "current binding")
    final = owner.engine.read_json(run / "final-health.json", "first return health")
    evidence = stage.first_return(run, prepared, final)
    require(evidence == owner.engine.read_json(run / stage.paths("return")[2], "stage evidence"),
            "first-return checkpoint evidence differs")
    passed = (classification == "odin_transfer_completed" and claim == "NO_PROOF" and
              rollback is True and evidence["state"] == "observed")
    return ("OPP_BOOT_STAGES_OBSERVED_ORIGINAL_RETURNED" if passed else
            "OPP_BOOT_STAGES_NO_PROOF_ORIGINAL_RETURNED", passed)


base_scope = stage.scope


def _configure_runtime(module):
    base_configure(module)


def bind():
    stage.reader = stage.load(SOURCE / "reader.py", "_s20_opp_boot_reader",
                              pins["source"][str((SOURCE / "reader.py").relative_to(view.ROOT))])
    require(stage.reader.MAX_STDOUT == STDOUT, "owner and reader stdout bounds differ")
    stage.ACTIVE, stage.SCRIPT = ACTIVE, SCRIPT
    stage.PROFILE, stage.RUN_ROOT, stage.HEADING = PROFILE, RUN, HEADING
    stage.PAIR, stage.PAIR_SHA = PAIR, pins["pair"]
    stage.READER, stage.FILTER = SOURCE / "reader.py", SOURCE / "scan.awk"
    stage.TEST = view.ROOT / "tests/test_s20plus_opp_boot_readback.py"
    stage.scope, stage.review_identity = scope, review
    stage.read_pair, stage.terminal_verdict = read_pair, verdict
    stage.preflight = preflight
    stage._configure_runtime = _configure_runtime
    stage.APPROVAL = "S20PLUS-G986N-OPP-BOOT-F1-APPROVE:"
    stage.CONFIRM = "S20PLUS-G986N-OPP-BOOT-ARRIVAL:"


def main(argv=None):
    bind()
    return stage.main(argv)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, owner.Stop) as exc:
        print(json.dumps({"status": "STOP_S20_OPP_BOOT", "reason": str(exc)[:260]}))
        raise SystemExit(2)
