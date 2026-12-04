#!/usr/bin/env python3
"""S20+ OPP boot comparison with one attended cable replug and original return."""
import json
from pathlib import Path

import s20plus_g986n_opp_handoff_f1 as handoff

ACTIVE = True
SCRIPT = Path(__file__).resolve()
PROFILE = "s20plus-g986n-opp-handoff-replug-f1"
HEADING = "## S20+ OPP handoff comparison with one phone-side replug\n"
COMMON = b"   The S20+ OPP handoff one-replug comparison "
stage, trial, owner, require = handoff.stage, handoff.trial, handoff.owner, handoff.require
scope_without_replug = handoff.scope
SOURCE = handoff.SOURCE
EXP = handoff.EXP.with_name("s20plus-y2q-se0-opp-handoff-replug-20261204")
RUN = handoff.RUN.with_name(PROFILE)
LAST = handoff.RUN / "run-1796370915517676280"
PAIR = EXP / "packaged/pair.json"
PINS = SOURCE / "replug-qualification.json"
PINS_SHA = "5ba070e2b327bdaf8a15509e972c7018154de215d21644104652018e38b24698"
PREVIOUS = handoff.SCRIPT
PREVIOUS_SHA = "51a517da466f712f2db2127d308000b4f5693bae944d8dc255476cf25aebae83"


def historical_source():
    records = {name: json.loads(trial.pinned(LAST / name, sha)) for name, sha in handoff.pins["previous"].items()}
    terminal, health, scan = (records[name] for name in
                              ("terminal.json", "final-health.json", "mainline-return-evidence.json"))
    candidate, arrival, rollback = (records[name] for name in
                                    ("candidate-result.json", "physical-rollback-arrival.json", "rollback-result.json"))
    require(terminal["verdict"] == "OPP_HANDOFF_NO_PROOF_ORIGINAL_RETURNED" and
            all(row["binding_sha256"] == terminal["binding_sha256"] for row in (health, candidate, arrival, rollback)) and
            terminal["candidate_attempts"] == terminal["rollback_attempts"] == 1 and
            terminal["candidate_replay_permitted"] is terminal["rollback_replay_permitted"] is False and
            health["resident_boot_healthy"] is health["rollback_outcome_proved"] is
            health["rollback_transfer_completed"] is True and
            candidate["classification"] == rollback["classification"] == "odin_transfer_completed" and
            candidate["replay_permitted"] is rollback["replay_permitted"] is False and
            candidate["receipt"]["ap"]["sha256"] == handoff.pins["previous_candidate"] and
            rollback["receipt"]["ap"]["sha256"] == stage.ROLLBACK and
            health["health"]["target"] == owner.TARGET and
            health["health"]["topology_sha256"] == arrival["endpoint"]["topology_sha256"] and
            scan["phase"] == "return" and scan["state"] == "no_record" and scan["size"] == 2097136 and
            scan["early"] == {"prebranch": 0, "primary-entry": 0} and
            scan["boot_id_sha256"] == health["health"]["boot_id_sha256"],
            "cable-fixed OPP comparison lacks proved closure and original health")
    return health["health"]


def scope():
    return dict(scope_without_replug(),
                cable_during_candidate="first 30 seconds untouched, one attended phone-side replug",
                replug_cue_guest_action="disconnect for three seconds and reconnect to the same PC port",
                replug_confirmation_window_seconds=55,
                usb_evidence="read-only exact-build USB descriptor from host journal; no candidate request")


def _configure_runtime(module):
    trial.base_configure(module)
    module.PHYSICAL_REBIND_CONFIRM_PREFIX = "S20PLUS-G986N-OPP-HANDOFF-REPLUG-REENUM:"


def main(argv=None):
    for name in ("ACTIVE", "SCRIPT", "PROFILE", "HEADING", "COMMON", "RUN", "EXP", "PAIR", "PINS",
                 "PREVIOUS", "PREVIOUS_SHA", "historical_source", "scope", "_configure_runtime"):
        setattr(handoff, name, globals()[name])
    handoff.pins = json.loads(trial.pinned(PINS, PINS_SHA))
    for name in ("ACTIVE", "SCRIPT", "PROFILE", "HEADING", "RUN", "SOURCE", "EXP", "PAIR", "PINS",
                 "read_pair", "scope", "review", "verdict", "historical_source", "_configure_runtime"):
        setattr(trial, name, getattr(handoff, name))
    trial.pins = handoff.pins
    trial.bind()
    stage.TEST = handoff.TEST
    stage.FILTER = SOURCE / "early-scan.awk"
    stage.APPROVAL = "S20PLUS-G986N-OPP-HANDOFF-REPLUG-F1-APPROVE:"
    stage.CONFIRM = "S20PLUS-G986N-OPP-HANDOFF-REPLUG-ARRIVAL:"
    return stage.main(argv)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, owner.Stop) as exc:
        print(json.dumps({"status": "STOP_S20_OPP_HANDOFF_REPLUG", "reason": str(exc)[:260]}))
        raise SystemExit(2)
