"""Pre-activation host logic for authenticated S12-v2 streams.

This module has no device interface, task registration or grant creation.
The outer owner is responsible for authentication, exactly-once consumption,
deadlines from real receipts, stop recording, and recovery. The frame reader
is also exercised against the archived transport, with a synthetic clock.
"""
from dataclasses import dataclass
import hashlib

if __package__:
    from . import evidence, plan, wire
else:
    import evidence
    import plan
    import wire

require=wire.require
NS=plan.NS


def stamp(value):
    require(type(value) is int and 0<=value<2**63,"not a BOOTTIME reading")
    return value


@dataclass(frozen=True)
class Recovery:
    """Nanosecond arithmetic for the proposed full-duration profile only."""
    opened: int
    departure: int
    deadline: int
    latest_reset: int

    @classmethod
    def departure_check(cls, opened, now, expiry, session_end):
        # The session wall-clock expiry must already be conservatively mapped
        # into this same boot clock by its owner. No sliding extension.
        require(stamp(opened)<=stamp(now),"departure predates operation")
        hard_end=min(stamp(expiry),stamp(session_end),opened+plan.BUDGET*NS)
        latest=stamp(now+(240+120+plan.LAST_RESET)*NS)
        require(latest+cls.recovery_tail()<hard_end,"insufficient whole-operation reserve")
        return cls(opened,now,hard_end,latest)

    @staticmethod
    def recovery_tail():
        # One bite and one denied re-entry. Never fund another experiment.
        return (32+120+825+105+plan.RECOVERY)*NS

    def observe(self, received, guest_ms, permit):
        require(type(guest_ms) is int and 32000<=guest_ms<105000,"guest switch age")
        origin=stamp(received)-guest_ms*1000000
        require(self.departure<=origin and received<self.departure+330*NS and
                received<=stamp(permit)<received+120*NS and permit<origin+140*NS,
                "switch or experiment response outside initial window")
        reset=origin+plan.LAST_RESET*NS
        require(reset<=self.latest_reset and reset+self.recovery_tail()<self.deadline,
                "shifted return deadline")
        return Observed(origin,permit,origin+plan.HOST_STOP*NS,reset,self.deadline)

    def margins(self):
        return dict(operation_ns=self.deadline-self.opened,
                    spare_ns=self.deadline-self.latest_reset-self.recovery_tail(),
                    protected_tail_ns=self.recovery_tail(),authority=False)


@dataclass(frozen=True)
class Observed:
    origin: int
    permit: int
    end: int
    reset: int
    deadline: int

    def after_loss(self, at):
        # Permission alone proves neither arm nor disarm. Even a loss before
        # the first ping retains the entire original fallback and re-entry tail.
        require(self.permit<=stamp(at)<=self.reset,"invalid loss time")
        latest=self.reset+(32+120+825)*NS
        require(latest+(105+plan.RECOVERY)*NS<self.deadline,"lost return reserve")
        return latest


class Sequence:
    """Single-use decoder for one context. A pending decision is never retried."""
    def __init__(self, context, profile, permit, end):
        require(type(context) is bytes and len(context)==32 and any(context),"context")
        require(isinstance(profile,plan.Plan) and stamp(permit)<stamp(end),"clock window")
        self.context=context
        self.profile=profile
        self.last=self.permit=permit
        self.last_reply=permit
        self.end=end
        self.count=0
        self.first=None
        self.phase="ready"

    def marker(self,ctx):
        before=self.phase
        self.phase="failed"
        require(before=="ready" and ctx==self.context and self.first is None and
                2<=self.count<24,"service marker")
        self.first=self.count
        self.phase="marked"

    def request(self,tag,payload,arrived):
        before=self.phase
        self.phase="failed"
        require(before in ("ready","marked") and self.count<plan.MAX_STEPS and
                tag==wire.STEP and payload==self.context+wire.u32(self.count),
                "old format, sequence or context mismatch")
        require(self.last_reply<=stamp(arrived),"frame predates previous reply")
        self.arrived=arrived
        self.phase="pending"

    def decision(self,now,healthy,save,send,clock,still_valid):
        """Persist intent first, then re-check at the actual reply boundary."""
        before=self.phase
        self.phase="failed"
        require(before=="pending" and type(healthy) is bool,"no pending decision")
        require(self.arrived<=stamp(now)<self.arrived+6*NS,"expired progress request")
        gap=now-self.last
        go=healthy and now<self.end and 0<=gap<15*NS and (not self.count or gap>=4*NS)
        seq=self.count
        save(seq,now,"CONT" if go else "STOP")
        # Late persistence or a stop racing the write is ambiguous. Never
        # replace a persisted decision, send stale CONT or accept another step.
        reply=(wire.CONT if go else wire.STOP)+self.context+wire.u32(seq)
        require(not go or still_valid(),"stopped after intent")
        after=stamp(clock())
        require(now<=after<self.arrived+6*NS,"expired progress reply")
        require(not go or (after<self.end and after-self.last<15*NS),"stale after intent")
        send(reply)
        self.phase="ready" if go else "stopped"
        if go:
            if self.count==self.first:
                self.service_at=now
            self.count+=1
            self.last=now
            self.last_reply=after
        return go

    def _fresh(self,clock,healthy):
        require(healthy(),"terminal stop")
        now=stamp(clock())
        require(self.checked<=now<min(self.end,self.arrived+5*NS),"expired terminal")
        self.checked=now

    def finish(self,read,clock,healthy,calibration,arrived):
        before=self.phase
        self.phase="failed"
        require(before=="ready" and self.first is not None and self.count>self.first
                and self.last_reply<=stamp(arrived)<self.last+15*NS,"incomplete service")
        # Each admitted step has a bounded interval. Even with the most
        # permissive cadence the observed service must span the requested run.
        elapsed=arrived-self.service_at
        n=self.count-self.first
        require(self.profile.seconds*NS<=elapsed<n*15*NS and
                (self.count-1)*4*NS<=arrived-self.permit,"implausible service span")
        self.checked=self.arrived=arrived
        self._fresh(clock,healthy)
        data,response=wire.read_frame(read,self.context,self.count)
        result=evidence.trace(data,self.profile,self.count,calibration)
        require(result["first"]+1==self.first,"mismatched telemetry")
        self._fresh(clock,healthy)
        self._receipt=response
        self.phase="verified"
        return dict(raw_sha256=hashlib.sha256(data).hexdigest(),steps=self.count,
                    context=self.context.hex())

    def acknowledge(self,send,clock,healthy):
        before=self.phase
        self.phase="failed"
        require(before=="verified","cannot acknowledge unverified evidence")
        self._fresh(clock,healthy)
        send(self._receipt)
        self.phase="saved"
