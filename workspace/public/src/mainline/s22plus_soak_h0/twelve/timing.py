"""Offline full-window projections using two closed FYG8 observations, never an approval."""
import json
from pathlib import Path
import sys

if __package__:
    from . import build_long as build, plan
else:
    import build_long as build
    import plan
import cadence
from s22plus_native_records_v3 import pin,read,verify
from mainline.s22plus_wdt_h0.session.sustain import measurement


def sample(ack,previous,slot,delay):
    if not 1<=slot<plan.MAX_METERS or not 0<=previous<ack or delay<0:
        raise ValueError("Bad timing input")
    target=slot*60000
    if ack+3500<target:
        return None
    due=max(ack,previous+55000)
    begin=due+delay
    if begin>min(target+3000,ack+1999) or begin-previous>=65000:
        raise ValueError("Missed sample window")
    return begin,due-ack


def project(gaps,rotation,parity,delay,conversion_ms):
    ack_ns=previous=last_end=0
    slot=1
    shortest,longest,oldest,max_hold=65000,0,0,0
    for i in range(12*(plan.MAX_METERS-1)):
        dt=gaps[(i+rotation)%len(gaps)]
        if not 0<dt<8*plan.NS:
            raise ValueError("Control absent")
        ack_ns+=dt
        t=ack_ns//1000000
        due=sample(t,previous,slot,delay if slot%2==parity else 0)
        if due is None:
            continue
        when,hold=due
        end=when+conversion_ms
        if end-t>=4000 or end-last_end>=65000 or conversion_ms>3000:
            raise ValueError("Stale or stalled")
        shortest=min(shortest,when-previous)
        longest=max(longest,when-previous)
        oldest=max(oldest,end-last_end)
        max_hold=max(max_hold,hold)
        slot+=1
        previous,last_end=when,end
        if slot==plan.MAX_METERS:
            break
    if slot!=plan.MAX_METERS:
        raise ValueError("Short run")
    return shortest,longest,oldest,max_hold,previous-43200000


def historic(owner):
    flavor,sha=cadence.HISTORICAL[owner]
    path=build.model.PRIOR/f"s22plus-autonomous-run-h0-20261214-{owner}"/"task-1/closed.json"
    if pin(path)["sha256"]!=sha:
        raise ValueError("Historical terminal changed")
    final=read(path)
    proof=read(verify(final["current_android_terminal"]))["mainline"]["observation"]["proof"]
    record=read(verify(proof["idle_report"]))
    times=proof["progress_acknowledgements"]
    load=measurement(bytes.fromhex(record["raw"]),flavor,record["steps"])
    if (final["terminal_state"]!="ANDROID_CLOSED_HEALTHY" or proof["session_end"]!="DISARMED" or
            len(times)!=record["steps"] or load["status"]!="MEASURED"):
        raise ValueError("Unconfirmed reference")
    gaps=[b-a for a,b in zip(times,times[1:])]
    longest=max(s["end_ms"]-s["begin_ms"] for s in load["battery"])
    results=[]
    for delay in (100,250,500,1000):
        accepted=[]
        refused=0
        for i in range(len(gaps)):
            for parity in (0,1):
                try:
                    accepted.append(project(gaps,i,parity,delay,longest))
                except ValueError:
                    refused+=1
        row=dict(delay_ms=delay,projected=len(accepted)+refused,stopped=refused)
        if accepted:
            row.update(shortest_ms=min(v[0] for v in accepted),longest_ms=max(v[1] for v in accepted),
                       max_completion_gap_ms=max(v[2] for v in accepted),max_wait_ms=max(v[3] for v in accepted),
                       last_start_error_ms=max(abs(v[4]) for v in accepted))
        results.append(row)
    return dict(origin=owner,rotations=len(gaps),reference_conversion_ms=longest,rows=results)


if __name__=="__main__":
    print(json.dumps(dict(stage="projection",real_time=False,physical=False,
                          authority=False,minutes=720,rows=[historic(owner) for owner in (31,32)]),indent=2))
