"""FYG8 attended terminal adapter. The controller alone owns all device effects.

A terminal status can select a *proposed* next operation. The code below cannot
issue an approval, create a grant, take over a stopped owner, or touch USB.
"""
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import re
from typing import Protocol
from lab.files import direct, fingerprint, load, lock, publish, read, require, sha
from archive import ROOTS, HEALTHY, Historical, TARGET, pinned
from images import STOCK, NATIVE


class Action(str, Enum):
    START = "start_approved_task"
    CONTINUE = "continue_approved_task"
    RECOVER = "recover_approved_task"
    HEALTH = "resume_approved_health"


@dataclass(frozen=True)
class Owner:
    folder: Path
    task: str
    bundle: str
    binding: str
    candidate: str
    original: str
    target: str = TARGET


@dataclass(frozen=True)
class Evidence:
    """Controller-verified facts, never populated from a user recipe or status JSON alone."""
    owner: Owner
    state: str
    attended: bool
    within_window: bool
    approval: bool
    current_target: bool
    original_intent: bool = False
    original_complete: bool = False
    download_confirmed: bool = False
    n_intent: bool = False
    stopped_recovery_verified: bool = False
    continuation_settled_no_a: bool = False


def propose(owner, facts):
    require(type(facts) is Evidence and facts.owner == owner and owner.target == TARGET and
            owner.original == STOCK and owner.candidate == NATIVE, "foreign owner or artifact")
    require(all(v is True for v in (facts.attended, facts.approval,
                                     facts.current_target)), "controller prerequisites")
    require(all(type(v) is bool for v in (facts.original_intent, facts.original_complete,
                                         facts.download_confirmed, facts.n_intent, facts.within_window,
                                         facts.stopped_recovery_verified, facts.continuation_settled_no_a)),
            "invalid flags")
    if facts.state == "STOPPED":
        # Only the original controller can prove same-host recovery eligibility.
        # A stopped owner cannot use this exception to start a candidate.
        require(facts.stopped_recovery_verified, "original recovery basis required")
    else:
        require(facts.within_window and not facts.stopped_recovery_verified
                and not facts.continuation_settled_no_a, "normal approval window")
    if facts.state == "UNUSED" and not any((facts.n_intent, facts.original_intent,
                                            facts.original_complete, facts.download_confirmed)):
        return Action.START
    require(facts.n_intent, "no original operation")
    if facts.original_intent or facts.original_complete:
        require(facts.state == "STOPPED" and not facts.continuation_settled_no_a
                and facts.original_intent and facts.original_complete
                and not facts.download_confirmed, "uncertain A cannot be replayed")
        return Action.HEALTH
    require(facts.download_confirmed and facts.state in ("WAITING_DOWNLOAD", "STOPPED"),
            "hold for original owner")
    return Action.CONTINUE if facts.state == "WAITING_DOWNLOAD" else Action.RECOVER


class Controller(Protocol):
    """Trusted port supplied by the reviewed host. No endpoint is loaded from disk."""
    def evidence(self, owner: Owner) -> Evidence: ...
    def call(self, tool: str, *, preparation_directory: str) -> dict: ...


def bound(owner):
    """Check controller-created files. A review bundle alone has none of these."""
    folder = direct(owner.folder)
    require(re.fullmatch("s22plus-[a-z0-9-]+-h0-[0-9]{8}-[0-9]+", folder.name), "owner location")
    task_path = folder/"task-1/task.json"
    connector = folder/"connector-preparation.json"
    require(sha(load(task_path)) == owner.task and sha(load(connector)) == owner.bundle,
            "controller binding changed")
    task, connection = read(task_path), read(connector)
    pin = dict(path=str(task_path), size=task_path.stat().st_size, sha256=owner.task)
    require(connection["task"] == pin and connection["review"] == task["review"] and
            task["operations"] == ["mainline-ram"] and task["E"] is None and
            type(task["operation_budget"]) is int and task["operation_budget"] == 1 and
            task["recovery_mode"] == "attended" and task["seconds"] == 2100 and
            task["lane"]["target"] == TARGET and
            fingerprint(dict(target=task["target"], lane=task["lane"])) == owner.binding and
            task["N"]["ap"]["sha256"] == owner.candidate and
            task["A"]["ap"]["sha256"] == owner.original, "wrong controller task")


def submit_once(port: Controller, owner: Owner, action: Action):
    """For a controller with an already bound owner and its private durable journal.

    The controller must independently check the saved approval, task bytes, window
    and attendance at effect time. A return is an acknowledgement only.
    """
    require(type(action) is Action and direct(owner.folder).is_dir(), "bad handoff")
    journal = owner.folder/"v2-journal"
    with lock(journal):
        bound(owner)
        initial = port.evidence(owner)
        require(propose(owner, initial) is action, "action mismatch")
        prior = {p.name for p in journal.glob("*.intent.json")}
        if action == Action.START:
            require(not prior, "local owner already used")
        elif action != Action.HEALTH:
            require("HEALTH.intent.json" not in prior, "health already selected")
            if action == Action.CONTINUE:
                require("RECOVER.intent.json" not in prior, "recovery already requested")
            elif "CONTINUE.intent.json" in prior:
                require(initial.continuation_settled_no_a, "unresolved continuation")
        key = action.name
        intent = dict(owner=owner.task, bundle=owner.bundle, binding=owner.binding, action=action.value)
        # A missing response never justifies a retry. Each controller method has one slot.
        publish(journal/(key+".intent.json"), intent)
        current = port.evidence(owner)
        require(propose(owner, current) is action and current == initial, "state changed before handoff")
        bound(owner)
        reply = port.call(action.value, preparation_directory=str(owner.folder))
        publish(journal/(key+".ack.json"), dict(intent=fingerprint(intent), reply=fingerprint(reply)))
        return "OBSERVE_ONLY"


def reconcile(bridge, status, past):
    """A real bridge snapshot must intersect the same independently checked closed archive."""
    require(type(past) is Historical, "expected historical receipt")
    require(bridge["worker_connected"] is True and bridge["device_authority"] is False and
            bridge["fresh_backend_per_request"] is True, "unknown worker")
    require(status["task_sha256"] == past.task_sha256 and status["operation"] == "mainline-ram"
            and status["grant_opened"] is True and status["closed"] is True
            and status["terminal_state"] == HEALTHY and past.result["android_healthy"] is True
            and status["dispatch"]["state"] == "CLOSED_BY_ORIGINAL_OWNER"
            and status["autonomous_request"]["state"] == "CLOSED_HEALTHY" and
            set(status["continuations"]) == {a.value for a in Action if a != Action.START} and
            all(c["state"] == "NOT_DISPATCHED" for c in status["continuations"].values()),
            "unresolved or mismatched owner")
    return "CLOSED_HISTORICAL_NO_REPLAY"


def observe(path, prior, root):
    pins = read(ROOTS)
    require(sha(load(path)) == pins["observation"], "observation changed")
    snapshot = read(path)
    bridge = snapshot["bridge"]
    require(bridge["root"] == str(root) and len(bridge["resident_sources"]) == 2,
            "wrong controller checkout")
    review_pin = bridge["bridge_review"]
    require(review_pin["sha256"] == pins["review"], "historical review changed")
    pinned(review_pin, inside=root)
    review = read(Path(review_pin["path"]))
    require(review["schema"] == "s22plus-approved-terminal-review-v1" and
            review["scope"] == "HOST_APPROVED_TASK_DISPATCH" and review["verdict"] == "PASS_GO" and
            review["worker_sources"] == bridge["resident_sources"] and
            len({ref["path"] for ref in review["worker_sources"]}) == 2, "worker review mismatch")
    for pin in review["worker_sources"]:
        pinned(pin, inside=root)
    return dict(result=reconcile(bridge, snapshot["status"], prior), snapshot=sha(load(path)),
                worker_review=bridge["bridge_review"]["sha256"], live_authority=False)
