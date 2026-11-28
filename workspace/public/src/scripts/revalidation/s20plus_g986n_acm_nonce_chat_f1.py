#!/usr/bin/env python3
"""Attended S20+ nonce trial with a live cue for the supervising chat."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import s20plus_g986n_mainline_stage_f1 as stage

SCRIPT = Path(__file__).resolve()
ACTIVE = True
PREVIOUS = SCRIPT.with_name("s20plus_g986n_acm_nonce_f1.py")
PREVIOUS_SHA = "ad8724c75c616aa319b007e135f2baf49b576b913956ae34aa591f72132c5801"
nonce = stage.load(PREVIOUS, "_s20_chat_nonce", PREVIOUS_SHA)
base, owner, require = nonce.base, nonce.owner, nonce.require
PROFILE = "s20plus-g986n-acm-nonce-chat-f1"
PREFIX = "S20PLUS-G986N-ACM-NONCE-CHAT-F1-APPROVE:"
HEADING = "## S20+ attended nonce trial with a live chat replug cue\n"
OLD_PROFILE, OLD_HEADING = nonce.PROFILE, nonce.HEADING
RUN_ROOT = nonce.RUN_ROOT.with_name(PROFILE)
LAST = nonce.RUN_ROOT / "run-1795902945124783318"
EXP = nonce.EXP.with_name("s20plus-y2q-acm-nonce-chat-h0-20261129")
PAIR, STAGE = EXP/"packaged/pair.json", EXP/"candidate/stage.json"
QUAL = EXP/"physical-preparation/qualification.json"
HEADER, INIT_ELF = EXP/"candidate/build-id.h", EXP/"candidate/ramfs/init"
BOARD, INITRD = EXP/"candidate/handoff/bound-board.dtb", EXP/"candidate/handoff/bound-initrd.gz"
TEST = READER_TEST = nonce.live.parent.ROOT/"tests/test_s20plus_g986n_acm_nonce_chat_f1.py"
# Artifact pins
PAIR_SHA = "5b79573d41c5f0b146aa2b02ffb7827bc105c0d657dbd1e1e30f5d144b6e62b2"
STAGE_SHA = "021133fe2236c0c9ad48701215b8e9d268cdfdab33a7dbb7fb8f541dafdd5764"
HEADER_SHA = "88be5cb1691913e76f70c465732b7c19efea80195bcf31b7754653386bad561c"
INIT_ELF_SHA = "6239515d62a2309d02c188c697dc1d175525066e9f2864c85da0602fafd017fd"
BOARD_SHA = "9b8ea2ea75290134a0af4611f8873c2131246af0f7d3a70d7ced004754245019"
INITRD_SHA = "f5e436f1d1811a762ca9d198d5f827cc8d67dc7e7a68e0cc832670422c7ddd4a"
READER_TEST_SHA = "96d1b62e9a993b0885f8d4621fefeb3834131e2faf284d5df0b5fd211f3026d7"
QUAL_SHA = "a5ee6c2021a61baab6698ec96ea6b8ba7ee7750fa8dd11e5e09d6f7dc33debe9"
CANDIDATE = "cf048155facbc37eadd04e1336c670278dfbb8079ad59f16bd7213e94e88cad5"
RAW = "0d9f783b39e62610748575ed16e66bf3eaa312df2bd01fa21a84194f50a0b762"
SOURCE_PINS = {
    LAST / "terminal.json": "5972bee44e1d65b6962429582bd91ed47b141c6bf2122813cb2be18d98a560f5",
    LAST / "final-health.json": "2a1463e5e5bf616a1b09cb8d2df64b303fb8021b1b0bb6f16982ae66a0068444",
    LAST / "rollback-result.json": "d39fdfdbd953294c087d773919756965bb0d2f9d7e4b1dbf765a22c3c5927557",
}
# End artifact pins
old_bind, old_review = nonce.bind, nonce.review
old_setup = nonce.prior.setup
CUE = "S20PLUS_PHONE_END_REPLUG_NOW"


def record_notice(path, receipt):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(path, flags, 0o400), "w") as stream:
        json.dump(receipt, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def await_chat(run, *, limit=900):
    """Foreground presentation only. Watch the exact ticket before starting its owner."""
    ticket = base.ticket_dir(run)
    def read(path):
        return owner.strict_private(path, compact=True)

    closed = (ticket/"replug-prompt-closed.json", ticket/"replug-operator-confirmed.json", ticket/"replug-selected.json",
              ticket/"acm-raw.json", run/"candidate-observation.json",
              run/"physical-rollback-intent.json", run/"rollback-intent.json", run/"terminal.json")

    prepared = read(ticket/"prepared.json")
    require(prepared["run"] == str(run) and prepared["profile"] == PROFILE
            and prepared["candidate"] == CANDIDATE and prepared["original"] == nonce.live.parent.ORIGINAL
            and prepared["issued"] <= time.time() < prepared["expires"], "chat ticket differs or expired")
    end = time.monotonic() + limit
    first_incomplete = None
    while time.monotonic() < end and time.time() < prepared["expires"]:
        if any(p.exists() for p in closed) or (ticket/"chat-relay-claim.json").exists():
            break
        shown = ticket/"replug-shown.json"
        if shown.exists():
            try:
                receipt = read(shown)
            except (ValueError, owner.Stop):
                # The popup creates this small receipt exclusively before writing it.
                if first_incomplete is None:
                    first_incomplete = time.monotonic()
                if time.monotonic() - first_incomplete >= .25:
                    raise
                time.sleep(.01)
                continue
            stamp = receipt["at_unix"]
            accepted = read(ticket/"accepted.json")
            grant = hashlib.sha256((ticket/"prepared.json").read_bytes()).hexdigest()
            claim = read(ticket/"replug-intent.json")
            transfer = read(run/"candidate-result.json")
            offer = read(ticket/"replug-offer.json")
            require(accepted["grant_sha256"] == grant
                    and accepted["approval_sha256"] == hashlib.sha256((PREFIX+grant).encode()).hexdigest()
                    and prepared["issued"] <= accepted["approved_at"] <= stamp < prepared["expires"]
                    and claim["run"] == receipt["run"] == str(run) and claim["at_unix"] <= stamp
                    and transfer["kind"] == "candidate" and transfer["classification"] == "odin_transfer_completed"
                    and transfer["receipt"]["ap"]["sha256"] == CANDIDATE
                    and offer == read(ticket/"acm-intent.json")
                    and offer["transfer_sha256"] == hashlib.sha256((run/"candidate-result.json").read_bytes()).hexdigest()
                    and nonce.replug.notice.timely(nonce.replug.notice.completion_time(transfer), stamp),
                    "chat cue not bound to this run")
            def fresh():
                if not 0 <= time.time() - stamp < 3 or time.time() >= prepared["expires"]:
                    return False
                guard = read(owner.GUARD)
                ports = nonce.prior.checked_connector(prepared["health"]["topology_sha256"])
                return (guard["unresolved"] is True and guard["version"] == PROFILE
                        and guard["run_dir"] == str(run) and guard["candidate_sha256"] == CANDIDATE
                        and ports.superspeed.vacant() and ports.usb2.vacant()
                        and not any(p.exists() for p in closed))

            if not fresh():
                break
            try:
                record_notice(ticket/"chat-relay-claim.json", receipt)
            except FileExistsError:
                break
            if fresh():
                print(json.dumps(dict(status=CUE, at_unix=stamp, relay_before_unix=stamp+6)), flush=True)
                return
            break
        time.sleep(.04)
    print(json.dumps({"status":"NO_LIVE_REPLUG_CHAT_CUE"}), flush=True)


def setup(run, approval):
    cue, valid, claim, show = old_setup(run, approval)
    ticket = base.ticket_dir(run)

    def show_until_closed(current):
        try:
            return show(current)
        finally:
            # Covers cancellation, dismissal, timeout and launcher failure.
            record_notice(ticket/"replug-prompt-closed.json", dict(run=str(run), at_unix=time.time()))

    return cue, valid, claim, show_until_closed


def calibrated_identity():
    terminal, final, rollback = (json.loads(base.pinned(LAST/name, SOURCE_PINS[LAST/name]))
                                 for name in ("terminal.json", "final-health.json", "rollback-result.json"))
    require(terminal["binding_sha256"] == final["binding_sha256"] == rollback["binding_sha256"]
            and terminal["version"] == final["version"] == rollback["version"] == OLD_PROFILE
            and terminal["verdict"] == "NO_PROOF_ACM_NONCE_ORIGINAL_RETURNED"
            and terminal["candidate_attempts"] == terminal["rollback_attempts"] == 1
            and terminal["candidate_replay_permitted"] is terminal["rollback_replay_permitted"] is False
            and rollback["classification"] == "odin_transfer_completed" and rollback["replay_permitted"] is False
            and rollback["receipt"]["ap"]["sha256"] == nonce.live.parent.ORIGINAL
            and rollback["receipt"]["ap"]["path"] == str(nonce.live.parent.ORIGINAL_AP)
            and final["resident_boot_healthy"] is final["rollback_outcome_proved"] is final["rollback_transfer_completed"] is True
            and final["health"]["target"] == owner.TARGET, "prior nonce trial original closure differs")
    return base.source_fields(final["health"])


def review():
    record = old_review()
    section = base.view.read_file(owner.CONTRACT).decode().split(OLD_HEADING, 1)[1].split("\n## ", 1)[0]
    record["inherited_target_sections"][OLD_HEADING.strip()] = hashlib.sha256(section.encode()).hexdigest()
    record["frozen"][str(PREVIOUS)] = PREVIOUS_SHA
    record["schema"] = "s20plus_usb2_nonce_chat_attended_v1"
    return record


def _configure_runtime(module):
    nonce._configure_runtime(module)


def bind():
    for name in ("ACTIVE", "SCRIPT", "PROFILE", "PREFIX", "HEADING", "RUN_ROOT", "EXP", "LAST", "PAIR", "STAGE",
                 "QUAL", "TEST", "READER_TEST", "HEADER", "INIT_ELF", "BOARD", "INITRD", "PAIR_SHA", "STAGE_SHA",
                 "QUAL_SHA", "READER_TEST_SHA", "HEADER_SHA", "INIT_ELF_SHA", "INITRD_SHA", "BOARD_SHA",
                 "CANDIDATE", "RAW", "SOURCE_PINS", "calibrated_identity", "review"):
        setattr(nonce, name, globals()[name])
    nonce.prior.setup = setup
    old_bind()
    stage._configure_runtime = _configure_runtime
    stage.APPROVAL = "S20PLUS-G986N-ACM-NONCE-CHAT-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-ACM-NONCE-CHAT-ARRIVAL:"


if __name__ == "__main__":
    nonce.ACTIVE, nonce.bind = ACTIVE, bind
    try:
        if len(sys.argv) == 3 and sys.argv[1] == "--await-chat":
            bind()
            await_chat(Path(sys.argv[2]))
        else:
            nonce.main(sys.argv[1:])
    except Exception as error:
        if "--validate-host" in sys.argv:
            import traceback
            traceback.print_exc()
        print(json.dumps(dict(status="STOP_NONCE_CHAT", error=type(error).__name__,
                              reason=str(error)[:180] if isinstance(error, (owner.Stop, ValueError)) else "")))
        raise SystemExit(2)
