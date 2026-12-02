"""Offline return-path integration for the owned NOP board AP. No connected entrypoint."""
import json
import os
import time
from functools import wraps
from pathlib import Path


PROFILE = "s20plus-g986n-ufs-owned-nop-f1"
CANDIDATE = "705b591094d2d55a4c7430ad6c20c3f39d70dacc362bc410df59dd4c18e7e8b7"
ORIGINAL = "1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2"
BUILD = "y2q-64138b22f2708c41fe900ab1ed023887"
PREFIX = "S20PLUS-G986N-UFS-OWNED-NOP-F1-APPROVE:"


class ReturnHeld(Exception):
    """The existing run remains owned and cannot cue, enter Download or dispatch."""


class DownloadOutput:
    """Apply the same live predicate when a buffered cue is forwarded to chat."""
    def __init__(self, output, eligible):
        self.output = output
        self.eligible = eligible

    def write(self, line):
        try:
            value = json.loads(line)
        except (ValueError, UnicodeError):
            value = None
        if isinstance(value, dict) and value.get("status") == "ENTER_PHYSICAL_DOWNLOAD_NOW":
            if (set(value) != {"status", "expires"} or type(value["expires"]) is not int
                    or not self.eligible(value["expires"])):
                return len(line)
        return self.output.write(line)

    def flush(self):
        self.output.flush()


class OwnedReturn:
    def __init__(self, observer, exchange, protocol):
        self.obs = observer
        self.exchange = exchange
        self.protocol = protocol

    def require_return(self, run):
        o = self.obs
        try:
            grant, _ = o.base.accepted(run)
            if (grant["run"] != str(run) or grant["profile"] != PROFILE or
                    grant["candidate"] != CANDIDATE or grant["original"] != ORIGINAL or
                    o.base.PREFIX != PREFIX or o.witness()[0] != BUILD):
                raise ReturnHeld("wrong owned NOP run or build")
            guard = o.saved(o.base.OWNER.GUARD)
            if (guard["run_dir"] != str(run) or guard["unresolved"] is not True or
                    guard["version"] != PROFILE or guard["candidate_sha256"] != CANDIDATE):
                raise ReturnHeld("unresolved owner differs")
            prepared = o.saved(run/"prepared.json")
            intent = o.intent_for(run, prepared)
            ticket = o.ticket(run)
            if os.path.lexists(ticket/"owned-return-hold.json"):
                raise ReturnHeld("owned NOP return previously held")
            if o.saved(ticket/"acm-intent.json") != intent:
                raise ReturnHeld("observation differs from candidate transfer")
            raw = o.saved(ticket/"acm-raw.json")
            o.derive(raw, intent)
            if raw["verified_us"] >= min(grant["expires"], prepared["binding"]["expires_unix"]) * 1000000:
                raise ReturnHeld("report outside original grant")
            result = self.exchange.outcome(o, self.protocol, run, raw)
            if result.get("state") == "matched":
                for state in ("nop-stopped", "timeout-hce-off"):
                    if result["link"] == {"state": state, "issued": 1}:
                        return state
        except (OSError, KeyError, TypeError, ValueError, o.base.OWNER.Stop) as exc:
            raise ReturnHeld("missing or inconsistent owned NOP evidence") from exc
        raise ReturnHeld("owned NOP did not establish a return condition")

    def effect(self, operation):
        @wraps(operation)
        def guarded(run_dir, *args, **kwargs):
            self.require_return(run_dir)
            return operation(run_dir, *args, **kwargs)
        return guarded

    def restore(self, run, inherited_restore, finalize_resident):
        # Only previously consumed rollback/terminal records can enter the
        # predecessor's health-only finalizer. This never starts a transfer.
        grant, key = self.obs.base.accepted(run)
        if (grant["run"], grant["profile"], grant["candidate"], grant["original"]) != (str(run), PROFILE, CANDIDATE, ORIGINAL):
            raise ReturnHeld("wrong owner for return")
        if any(os.path.lexists(run/name) for name in ("terminal.json", "rollback-intent.json")):
            return finalize_resident(run)
        try:
            self.require_return(run)
        except ReturnHeld:
            # Publish under the inherited exclusive run lock only when observation
            # has closed. The early desktop poll never consumes this decision.
            closed = (run/"candidate-observation.json").is_file()
            if not closed and (run/"candidate-observation-intent.json").is_file():
                intent = self.obs.intent_for(run, self.obs.saved(run/"prepared.json"))
                deadline_us = intent["start_us"] + self.obs.WINDOW * 1000000
                closed = time.time_ns() // 1000 >= deadline_us
            if closed:
                ticket = self.obs.ticket(run)
                if not os.path.lexists(ticket/"owned-return-hold.json"):
                    self.obs.base.put(ticket, "owned-return-hold",
                                      dict(run=str(run), grant_sha256=key, candidate=CANDIDATE))
            raise
        return inherited_restore(run)

    def eligible(self, run, expires, inherited_eligible):
        try:
            self.require_return(run)
        except ReturnHeld:
            return False
        return inherited_eligible(run, expires)

    def wire_recovery(self, base, engine, presentation):
        """Install on a dedicated owner instance before execute/recover or presentation.
        The presentation instance supplies the Download popup and sound predicate.
        """
        eligible = presentation.eligible
        presentation.eligible = lambda run, expires: self.eligible(run, expires, eligible)
        relay = presentation.notice.relay
        def guarded_relay(source, output, eligible, stop, *args, **kwargs):
            visible = lambda expires: not stop.is_set() and eligible(expires)
            return relay(source, DownloadOutput(output, visible), eligible, stop, *args, **kwargs)
        presentation.notice.relay = guarded_relay
        restore, put = base.restore, base.put
        base.restore = lambda run: self.restore(run, restore, engine.finalize_resident)

        def publish(ticket, name, value):
            if name == "physical-cue":
                run = Path(value["run"])
                if self.obs.ticket(run) != ticket:
                    raise ReturnHeld("cue ticket differs")
                self.require_return(run)
            return put(ticket, name, value)
        base.put = publish
        for name in ("arm_physical_rollback", "confirm_physical_rollback",
                     "enter_rollback_download", "rollback_from_arrival"):
            setattr(engine, name, self.effect(getattr(engine, name)))
        for name in ("transfer_boot", "execute_odin_exact"):
            original = getattr(engine, name)
            setattr(engine, name, self.transfer(original))

    def transfer(self, original):
        @wraps(original)
        def guarded(run_dir, kind, *args, **kwargs):
            if kind == "rollback":
                self.require_return(run_dir)
            elif kind != "candidate":
                raise ReturnHeld("unknown transfer kind")
            return original(run_dir, kind, *args, **kwargs)
        return guarded
