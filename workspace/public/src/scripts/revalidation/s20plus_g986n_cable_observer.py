"""Exact cable-comparison hooks for the existing S20+ descriptor broker and nonce exchange."""
import re
import time

CUE_DELAY = 30


def timely(completed, stamp):
    return CUE_DELAY <= stamp-completed < CUE_DELAY+5


def generation(obs, port, serial):
    pair=obs.connector(port)
    if not pair.superspeed.vacant():
        raise ValueError("SuperSpeed route occupied")
    if pair.usb2.vacant():
        return None
    found=obs.lookup(port,serial)
    if found is None:
        raise ValueError("noncandidate or incomplete USB2 endpoint")
    return found[1]


def baseline_matches(obs, run, intent):
    ticket=obs.ticket(run)
    record=obs.saved(ticket/"cable-baseline.json")
    serial,_=obs.witness()
    return (record["intent"]==obs.sha(obs.canonical(intent))
            and generation(obs,intent["topology_sha256"],serial)==record["generation"])


def selection(obs, run, intent, port, serial, completed):
    ticket=obs.ticket(run)
    baseline=ticket/"cable-baseline.json"
    if not baseline.exists():
        if timely(completed,time.time()):
            try:
                first=generation(obs,port,serial)
            except ValueError:
                return None
            obs.live_guard(run)
            obs.base.put(ticket,"cable-baseline",dict(intent=obs.sha(obs.canonical(intent)),
                         generation=first,at_unix=time.time(),monotonic_ns=time.monotonic_ns()))
            obs.offer(run,intent)
        return None
    if not (ticket/"replug-shown.json").is_file():
        return None
    empty=ticket/"cable-empty.json"
    if not empty.exists():
        pair=obs.connector(port)
        if pair.superspeed.vacant() and pair.usb2.vacant():
            obs.base.put(ticket,"cable-empty",dict(intent=obs.sha(obs.canonical(intent)),monotonic_ns=time.monotonic_ns()))
        return None
    if not (ticket/"replug-operator-confirmed.json").is_file():
        return None
    found=obs.lookup(port,serial)
    if found is None or found[1]==obs.saved(baseline)["generation"]:
        return None
    if not edge_evidence(obs,run,intent,found[1]):
        return None
    return found


def edge_evidence(obs,run,intent,new_generation):
    t=obs.ticket(run)
    baseline=obs.saved(t/"cable-baseline.json")
    empty=obs.saved(t/"cable-empty.json")
    shown=obs.saved(t/"replug-shown.json")
    ack=obs.saved(t/"replug-operator-confirmed.json")
    key=obs.sha(obs.canonical(intent))
    first=baseline["generation"]
    completed = obs.completion_time(obs.saved(run/"candidate-result.json"))
    return (timely(completed,baseline["at_unix"]) and timely(completed,shown["at_unix"])
            and all(type(r["monotonic_ns"]) is int and r["monotonic_ns"]>0
                    for r in (baseline,shown,empty,ack))
            and new_generation and re.fullmatch("[0-9a-f]{64}",new_generation) and
            (first is None or re.fullmatch("[0-9a-f]{64}",first)) and first!=new_generation
            and baseline["intent"]==empty["intent"]==key
            and shown["run"]==ack["run"]==str(run)
            and baseline["monotonic_ns"]<=shown["monotonic_ns"]<=empty["monotonic_ns"]<=ack["monotonic_ns"]
            and baseline["at_unix"]<=shown["at_unix"]<=ack["at_unix"])


def interpret(obs,protocol,run,t,acm,owner,raw,frame,serial,challenge):
    if (obs.saved(t/"cable-return.json") != dict(intent=obs.sha(obs.canonical(acm)),generation=owner["endpoint"])
            or not edge_evidence(obs,run,acm,owner["endpoint"])):
        raise ValueError("missing witnessed replug")
    start,end=raw["mono_start"],raw["mono_end"]
    if type(start) is not int or type(end) is not int or not 0 < start <= end or end-start>obs.READ_SECONDS*10**9:
        raise ValueError("invalid query timing")
    if not re.fullmatch(r"y2q-[0-9a-f]{32}", serial):
        raise ValueError("wrong witness")
    first=obs.saved(t/"cable-baseline.json")["generation"]
    return protocol.compare_with_host(protocol.Query(serial[4:].encode(),challenge),frame,
        cue_ms=obs.saved(t/"replug-shown.json")["monotonic_ns"]/1e6,
        confirmed_ms=obs.saved(t/"replug-operator-confirmed.json")["monotonic_ns"]/1e6,
        sent_ms=start/1e6,received_ms=end/1e6,first_generation=first,
        query_generation=owner["endpoint"],reply_generation=raw["endpoint_after"],
        baseline_vacant_witnessed=first is None)
