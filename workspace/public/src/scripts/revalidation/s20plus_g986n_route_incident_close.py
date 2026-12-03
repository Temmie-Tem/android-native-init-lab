"""Host-only disposition of one S20+ incident. Never invoke a device transport."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import stat

import s20plus_g986n_route_incident_boot_d0 as prior
import s20plus_g986n_boot_recovery_canary_b0_f1 as journal

io, registry = prior.io, prior.registry
ROOT, RUN, GUARD, PAIR = prior.ROOT, prior.RUN, prior.GUARD, prior.PAIR
TICKET = RUN.with_name(RUN.name.replace("run-", "ticket-"))
D0 = io.RUNS/"s20plus-g986n-route-incident-boot-staged-d0"
STORE = io.RUNS/"s20plus-g986n-route-incident-disposition"
SCRIPT = Path(__file__).resolve()
CANDIDATE = "2cbc0ce4df32dccd78e305e3e4925a5f38611527dbabfaf3493f9ef0fc7617aa"
HEAD = "## S20+ host-only disposition after current BOOT equality"
RECORDS = ([RUN/n for n in ("prepared.json","candidate-intent.json","candidate-result.json",
    "p0-global-claim.json","candidate-observation.json","initial-download-arrival.json",
    "physical-rollback-arrival.json","rollback-intent.json","rollback-result.json",
    "candidate-cage-quiescent.json","rollback-cage-quiescent.json","rollback-transfer.capture.json",
    "rollback.stdout","rollback.stderr","final-health.json","final-root.capture.json","final-root.stdout",
    "final-root.stderr","mainline-baseline-evidence.json")]
    + [TICKET/"accepted.json", TICKET/"prepared.json", TICKET/"first-observed-return.json",
       RUN.parent/"consumed-candidates"/(CANDIDATE+".json"), PAIR]
    + [D0/n for n in ("activation.json","read-intent.json","capture.json","result.json")])
HISTORY = "a034257ca48d750be767a15d2fbab086cea6e5efc438310e04a2da2aca0a57c3"
D0_SUBJECT = "a01fea92605889a1c0590789177a2c1e06d52085b901ce81e81c4e8b230f925c"
DECISION = {"run": RUN.name, "decision": "기존 실행 마감 후 실기 진행", "scope": "host-disposition-only"}


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode()


def require(ok,message):
    if not ok:
        raise ValueError(message)


def pinned_history():
    pins={str(p.relative_to(ROOT)):io.sha(io.checked(p)) for p in RECORDS}
    require(io.sha(encoded(pins))==HISTORY,"incident inputs differ")
    record=lambda p:json.loads(io.checked(p,pins[str(p.relative_to(ROOT))]))
    d0=record(D0/"result.json")
    final=record(RUN/"final-health.json")
    rollback=record(RUN/"rollback-result.json")
    capture=record(D0/"capture.json")
    require(d0["current_boot_match"] is True and d0["guard_released"] is False
            and d0["historical_transfer_proved"] is False and d0["subject"]==D0_SUBJECT
            and capture["rc"]==0 and capture["markers"]==29
            and d0["android_boot_sha256"]==final["health"]["boot_id_sha256"]
            and final["resident_boot_healthy"] is True and final["rollback_outcome_proved"] is False
            and final["rollback_transfer_completed"] is False
            and rollback["classification"]=="odin_device_session_failure_or_unknown"
            and rollback["replay_permitted"] is False,"invalid incident facts")
    global_claim=record(RUN/"p0-global-claim.json")["active_record"]
    require(registry.active_claim(ROOT,global_claim["candidate_key"])==global_claim,"old global claim changed")
    for n in ("terminal.json","mainline-return-intent.json","mainline-return-evidence.json"):
        require(not os.path.lexists(RUN/n),"unexpected historical record")
    return dict(schema="s20plus_route_incident_disposition_v1",run=RUN.name,history=HISTORY,
                current_original_boot_match=True,healthy_returned_boot=final["health"]["boot_id_sha256"],
                candidate_attempts=1,original_attempts=1,historical_original_transfer_proved=False,
                first_return_log_observed=False,replay_permitted=False)


def subject():
    rules=io.checked(ROOT/"AGENTS.md")
    details=io.sha(io.checked(ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md"))
    require((f"The incorporated details have SHA-256:\n`{details}`").encode() in rules,
            "details pin mismatch")
    target=io.checked(io.TARGET_CONTRACT).decode()
    require(target.count(HEAD+"\n")==1,"missing disposition scope")
    section=target.split(HEAD+"\n",1)[1].split("\n## ",1)[0]
    return io.sha(encoded([io.sha(io.checked(SCRIPT)),io.sha(rules),details,io.sha(section.encode()),
                           io.sha(io.checked(Path(prior.__file__))),io.sha(io.checked(Path(io.__file__))),
                           io.sha(io.checked(Path(registry.__file__))),io.sha(io.checked(Path(journal.__file__))),HISTORY]))


def stored(name,value):
    return io.checked(STORE/name)==encoded(value)


def publish(name,value):
    path=STORE/name
    if os.path.lexists(path):
        require(stored(name,value),"conflicting disposition record")
        io.health._fsync_directory(STORE)
        return
    journal.durable_json(path,value)


def release_expected_guard():
    require(GUARD.parent.resolve(strict=True)==GUARD.parent,"indirect guard parent")
    directory=os.open(GUARD.parent,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
    try:
        fd=os.open(GUARD.name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=directory)
        with os.fdopen(fd,"rb") as f:
            st=os.fstat(f.fileno())
            require(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_uid==os.geteuid()
                    and io.sha(f.read(1025))==prior.HISTORY[GUARD],"guard differs")
            cur=os.stat(GUARD.name,dir_fd=directory,follow_symlinks=False)
            require(os.path.samestat(st,cur) and st.st_ctime_ns==cur.st_ctime_ns and
                    os.path.samestat(os.fstat(directory),GUARD.parent.stat()),"guard changed")
            os.unlink(GUARD.name,dir_fd=directory)
            os.fsync(directory)
    finally:
        os.close(directory)


def released():
    outcome=pinned_history()
    require(stored("close.json",outcome) and stored("released.json",{"close":io.sha(encoded(outcome))}),
            "incident disposition incomplete")
    if os.path.lexists(GUARD):
        require(io.sha(io.checked(GUARD))!=prior.HISTORY[GUARD],"old guard still present")
    return outcome


def close():
    require(STORE.resolve(strict=True)==STORE and stat.S_IMODE(STORE.stat().st_mode)==0o700
            and STORE.stat().st_uid==os.geteuid() and TICKET.resolve(strict=True)==TICKET,"indirect evidence")
    with registry.target_session_lease(ROOT):
        fd=os.open(TICKET,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            registry.require_no_f1_owner(ROOT)
            require(not os.path.lexists(io.RUNS/"s20plus-g986n-autonomous-research/active-campaign.json"),
                    "foreign campaign")
            require(stored("activation.json",{"subject":subject(),"review":"PASS_GO"})
                    and stored("decision.json",DECISION),"unreviewed or unapproved closure")
            outcome=pinned_history()
            if os.path.lexists(STORE/"released.json"):
                return released()
            if not os.path.lexists(STORE/"close.json"):
                io.checked(GUARD,prior.HISTORY[GUARD])
            publish("close.json",outcome)
            if os.path.lexists(GUARD):
                release_expected_guard()
            io.health._fsync_directory(GUARD.parent)
            publish("released.json",{"close":io.sha(encoded(outcome))})
            return released()
        finally:
            os.close(fd)


if __name__=="__main__":
    p=argparse.ArgumentParser(allow_abbrev=False)
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--review-input",action="store_true");modes.add_argument("--close",action="store_true")
    args=p.parse_args()
    print(subject() if args.review_input else json.dumps(close()))
