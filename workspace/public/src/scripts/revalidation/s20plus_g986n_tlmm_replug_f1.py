#!/usr/bin/env python3
"""Attended S20+ RAM/ACM observation with a single timed phone-end replug."""
from functools import cache, partial
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import s20plus_g986n_mainline_stage_f1 as stage

SCRIPT = Path(__file__).resolve()
ACTIVE = True
LIVE = SCRIPT.with_name("s20plus_g986n_tlmm_live_f1.py")
LIVE_SHA = "2216dfd09490b92a67425d0f1a502a589b637052ea5d271fe75ffdce3b487266"
live = stage.load(LIVE, "_s20_replug_prior", LIVE_SHA)
HELPER = SCRIPT.with_name("s20plus_g986n_replug_notice.py")
HELPER_SHA = "cfd8244356119445039def738c0c9739ac78170aae7a1dd15621fd15896d78f5"
notice = stage.load(HELPER, "_s20_replug_notice", HELPER_SHA)
base, owner, require = live.base, live.owner, live.require
OLD_HEADING, OLD_PROFILE = live.HEADING, live.PROFILE
PROFILE = "s20plus-g986n-tlmm-replug-f1"
PREFIX = "S20PLUS-G986N-TLMM-REPLUG-F1-APPROVE:"
HEADING = "## S20+ one phone-end USB replug attended trial\n"
EXP = live.EXP.with_name("s20plus-y2q-tlmm-replug-h0-20261129")
RUN_ROOT = live.RUN_ROOT.with_name(PROFILE)
LAST = live.RUN_ROOT / "run-1795896989846731894"
PAIR, STAGE = EXP / "packaged/pair.json", EXP / "candidate/stage.json"
QUAL = EXP / "physical-preparation/qualification.json"
HEADER, INIT_ELF = EXP / "candidate/build-id.h", EXP / "candidate/ramfs/init"
BOARD, INITRD = EXP / "candidate/handoff/bound-board.dtb", EXP / "candidate/handoff/bound-initrd.gz"
TEST = READER_TEST = live.parent.ROOT / "tests/test_s20plus_g986n_tlmm_replug_f1.py"
# Artifact pins
PAIR_SHA = "9a06693c3eddbbb627fcdfacccaabefad3713e6e1c90a5f9956cb0f6ca2095e8"
STAGE_SHA = "9bdd2be32bf435237ae7a448e27c7e89103521135db55745b91a62c624a15f30"
HEADER_SHA = "33c4d855615ab09363633d61fa4db569db2c906b79c0926742f493615fb9499d"
INIT_ELF_SHA = "3389a9efebad554e836383c0b4b68c4686ca588d997328809a12fc0594311fa3"
BOARD_SHA = "9b8ea2ea75290134a0af4611f8873c2131246af0f7d3a70d7ced004754245019"
INITRD_SHA = "7061fc0169aef61ca19317331cce75d6b61dac3c9783e2e13a4565089502559e"
READER_TEST_SHA = "33d773fa3d11f45a9187c421341fc5c453f7d7c1f087742f81eee801fd27fcec"
QUAL_SHA = "f04924da3be8278eeb7db64c88c2fe256be7e65bdc543e38b49b8f5e60612cae"
CANDIDATE = "db1de316222aa0051d63548404040b4069bb985d791a7137c1838848ba8327d6"
RAW = "ef6e817d0c870c8095fd6a419bab647e7da0f1abc1a9bba4862fbfe071d1658d"
SOURCE_PINS = {
    LAST / "terminal.json": "65d1c3b6d78b08cc0491f1483a4fc17994e90dc49653462cd63a0d715d536657",
    LAST / "final-health.json": "34c2bb741869b4219b2edb29eb7ac6ec4d181f95d8065de5d8f8810ac0320483",
    LAST / "rollback-result.json": "b1987a147da297f97095fe855190b3503c23b2aadfc3389e88ecd7767afabcb9",
}
# End artifact pins
old_bind, old_review, old_scope = live.bind, live.review, live.scope
old_acm_source, old_observer = live.observer_source, live.live_observer


def calibrated_identity():
    final, terminal, rollback = [json.loads(base.pinned(LAST / name, SOURCE_PINS[LAST / name]))
                                for name in ("final-health.json", "terminal.json", "rollback-result.json")]
    require(final["version"] == terminal["version"] == rollback["version"] == OLD_PROFILE
            and final["binding_sha256"] == terminal["binding_sha256"] == rollback["binding_sha256"]
            and terminal["verdict"] == "NO_PROOF_LIVE_GPIO_ORIGINAL_RETURNED"
            and terminal["candidate_attempts"] == terminal["rollback_attempts"] == 1
            and terminal["candidate_replay_permitted"] is terminal["rollback_replay_permitted"] is False
            and rollback["classification"] == "odin_transfer_completed" and rollback["replay_permitted"] is False
            and rollback["receipt"]["ap"]["sha256"] == live.parent.ORIGINAL
            and rollback["receipt"]["ap"]["path"] == str(live.parent.ORIGINAL_AP)
            and final["resident_boot_healthy"] is final["rollback_outcome_proved"] is final["rollback_transfer_completed"] is True
            and final["health"]["target"] == owner.TARGET, "prior live trial original closure differs")
    return base.source_fields(final["health"])


def scope():
    return {**old_scope(), "phone_end_replug": "once-if-original-port-empty-15-to-20s-after-candidate-result"}


def review():
    record = old_review()
    section = base.view.read_file(owner.CONTRACT).decode().split(OLD_HEADING, 1)[1].split("\n## ", 1)[0]
    record["inherited_target_sections"][OLD_HEADING.strip()] = hashlib.sha256(section.encode()).hexdigest()
    record["frozen"].update({str(LIVE): LIVE_SHA, str(HELPER): HELPER_SHA})
    record["schema"] = "s20plus_replug_attended_v1"
    return record


def observer_source():
    data = old_acm_source()
    swaps = [(b"notice.child_process(namespace", b"launch_with_replug(namespace"),
             (b"run=run, eligible=eligible)", b"run=run, eligible=eligible, approval=approval)"),
             (b"                before = chosen[1]", b"                mark_selected(run, intent)\n                before = chosen[1]"),
             (b"    status = 'not_seen'", b"    status = 'not_seen'\n    cue_checked = False\n"
              b"    completed = completion_time(saved(run/'candidate-result.json'))"),
             (b"            time.sleep(min(0.25,", b"            if not cue_checked and time.time() >= completed + 15:\n"
              b"                cue_checked = True\n                if timely(completed, time.time()):\n"
              b"                    offer(run, intent)\n            time.sleep(min(0.25,")]
    for before, after in swaps:
        require(data.count(before) == 1, "replug observer injection differs")
        data = data.replace(before, after)
    return data


def offer(run, intent):
    # Only the descriptor-selection loop that is still awaiting this candidate can signal.
    base.put(base.ticket_dir(run), "replug-offer", intent)


def setup(run, approval):
    ticket = base.ticket_dir(run)
    outer = owner.strict_private(ticket / "prepared.json", compact=True)
    grant = hashlib.sha256(base.view.read_file(ticket / "prepared.json")).hexdigest()
    require(outer["profile"] == PROFILE and outer["run"] == str(run) and outer["candidate"] == CANDIDATE
            and outer["original"] == live.parent.ORIGINAL and outer["issued"] <= time.time() < outer["expires"]
            and approval == PREFIX + grant, "replug launcher grant differs")
    port = notice.Port.bind(outer["health"]["topology_sha256"])
    def validate():
        guard = owner.strict_private(owner.GUARD, compact=True)
        transfer = owner.strict_private(run / "candidate-result.json", compact=True)
        intent = owner.strict_private(ticket / "acm-intent.json", compact=True)
        offer_record = owner.strict_private(ticket / "replug-offer.json", compact=True)
        accepted = owner.strict_private(ticket / "accepted.json", compact=True)
        completed = notice.completion_time(transfer)
        return (outer["run"] == str(run) and outer["profile"] == PROFILE and run.parent == RUN_ROOT
                and outer["candidate"] == CANDIDATE and outer["original"] == live.parent.ORIGINAL
                and accepted["grant_sha256"] == grant
                and accepted["approval_sha256"] == hashlib.sha256((PREFIX+grant).encode()).hexdigest()
                and outer["issued"] <= accepted["approved_at"] <= completed < outer["expires"]
                and guard["run_dir"] == str(run) and guard["version"] == transfer["version"] == PROFILE
                and guard["candidate_sha256"] == CANDIDATE and guard["unresolved"] is True
                and transfer["kind"] == "candidate" and transfer["classification"] == "odin_transfer_completed"
                and transfer["replay_permitted"] is False and transfer["host_process_quiescence_proved"] is True
                and transfer["receipt"]["ap"]["sha256"] == CANDIDATE and transfer["receipt"]["returncode"] == 0
                and offer_record == intent and intent["binding_sha256"] == transfer["binding_sha256"]
                and intent["topology_sha256"] == outer["health"]["topology_sha256"]
                and intent["transfer_sha256"] == hashlib.sha256(base.view.read_file(run/"candidate-result.json")).hexdigest()
                and not any(notice.present(ticket/name) for name in ("replug-selected.json", "acm-raw.json", "acm-evidence.json"))
                and not any(notice.present(run/name) for name in ("candidate-observation.json",
                    "physical-rollback-intent.json", "rollback-intent.json", "terminal.json"))
                and port.empty() and time.time() < outer["expires"] and notice.timely(completed, time.time()))

    def record(action, stamp):
        path = ticket / ("replug-" + action + ".json")
        raw = (json.dumps({"run": str(run), "at_unix": stamp}, sort_keys=True, separators=(",", ":")) + "\n").encode()
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o400), "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())

    def claim():
        record("intent", time.time())
        return True

    return (ticket/"replug-offer.json", validate, claim,
            lambda current: notice.popup(current, record,
                observing=lambda: not any(notice.present(run/name) for name in
                    ("candidate-observation.json", "physical-rollback-intent.json", "terminal.json"))))


@cache
def observer():
    module = old_observer()
    module.mark_selected = lambda run, intent: base.put(base.ticket_dir(run), "replug-selected", intent)
    module.offer, module.timely, module.completion_time = offer, notice.timely, notice.completion_time
    module.launch_with_replug = partial(notice.watch_child, live.notice.child_process, setup=setup)
    return module


def _configure_runtime(module):
    live._configure_runtime(module)


def bind():
    for name in ("ACTIVE", "SCRIPT", "PROFILE", "PREFIX", "HEADING", "RUN_ROOT", "EXP", "PAIR", "STAGE",
                 "QUAL", "TEST", "READER_TEST", "HEADER", "INIT_ELF", "INITRD", "BOARD", "PAIR_SHA", "STAGE_SHA",
                 "QUAL_SHA", "READER_TEST_SHA", "HEADER_SHA", "INIT_ELF_SHA", "INITRD_SHA", "BOARD_SHA",
                 "CANDIDATE", "RAW", "SOURCE_PINS", "scope", "calibrated_identity", "review", "observer_source"):
        setattr(live, name, globals()[name])
    live.live_observer = observer
    old_bind()
    stage._configure_runtime = _configure_runtime
    stage.APPROVAL = "S20PLUS-G986N-TLMM-REPLUG-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-TLMM-REPLUG-ARRIVAL:"


def main(argv):
    live.ACTIVE, live.bind = ACTIVE, bind
    live.main(argv)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception as exc:
        if "--validate-host" in sys.argv:
            import traceback
            traceback.print_exc()
        print(json.dumps(dict(status="STOP_TLMM_REPLUG", error=type(exc).__name__,
                              reason=str(exc)[:180] if isinstance(exc, (owner.Stop, ValueError)) else "")))
        raise SystemExit(2)
