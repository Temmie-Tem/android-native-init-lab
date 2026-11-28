"""Bounded, once-only ACM question inside the selected S20+ candidate observation."""
import hashlib
import os
import select
import time

MAX_REPLY_STREAM = 16384  # 120 queued 126-byte readiness frames and one 78-byte reply.


def sha(data):
    return hashlib.sha256(data).hexdigest()


def reply_frame(data):
    """Earlier readiness broadcasts may precede the one complete reply."""
    start = data.find(b"\nY2Q6 ")
    if start < 0:
        return None
    end = data.find(b"\n", start + 1)
    if end < 0:
        return None
    if end != len(data)-1:
        raise ValueError("unexpected bytes after nonce reply")
    return data[start:]


def receive(fd, deadline, data):
    while len(data) < MAX_REPLY_STREAM and reply_frame(data) is None:
        left = deadline-time.monotonic()
        if left <= 0 or not select.select([fd], [], [], left)[0] or time.monotonic() >= deadline:
            return
        try:
            chunk = os.read(fd, min(1024, MAX_REPLY_STREAM-len(data)))
        except BlockingIOError:
            continue
        if not chunk:
            return
        data.extend(chunk)


def confirmation(obs, run, ticket, intent):
    records = []
    for name in ("replug-intent", "replug-shown", "replug-operator-confirmed"):
        record = obs.saved(ticket/(name+".json"))
        if record["run"] != str(run):
            raise ValueError("replug report belongs to another run")
        records.append(record["at_unix"])
    offer = obs.saved(ticket/"replug-offer.json")
    selected = obs.saved(ticket/"replug-selected.json")
    completed = obs.completion_time(obs.saved(run/"candidate-result.json"))
    if not (offer == selected == intent and obs.timely(completed, records[0])
            and records[0] <= records[1] <= records[2] <= time.time()):
        raise ValueError("replug report does not match this observation")
    return records[2]


def exchange(obs, protocol, run, intent, fd, endpoint, ready, deadline):
    serial, banner = obs.witness()
    ticket = obs.ticket(run)
    if not obs.finished(ready, banner) or os.path.lexists(ticket/"nonce-intent.json"):
        return
    # The operator can report completion shortly after the tty is selected.
    while not os.path.lexists(ticket/"replug-operator-confirmed.json"):
        if not os.path.lexists(ticket/"replug-intent.json") or time.monotonic() >= deadline:
            return
        time.sleep(.04)
    confirmed = confirmation(obs, run, ticket, intent)
    grant, grant_key = obs.base.accepted(run, fresh=True)
    prepared = obs.saved(run/"prepared.json")
    if prepared["binding_sha256"] != intent["binding_sha256"]:
        raise ValueError("nonce transfer binding changed")
    expires = min(grant["expires"], prepared["binding"]["expires_unix"])
    challenge, query = protocol.request(serial)
    generation = endpoint[1]
    owner = dict(**intent, grant_sha256=grant_key, ready_sha256=sha(ready), ready_hex=ready.hex(), endpoint=generation,
                 confirmed_at=confirmed, challenge=challenge.decode("ascii"), request_hex=query.hex())
    obs.base.put(ticket, "nonce-intent", owner)
    data = bytearray()
    written = None
    after = None
    started = verified = None
    try:
        current = obs.lookup(intent["topology_sha256"], serial)
        obs.tty_reader.verify_descriptor(endpoint[0], fd)
        obs.live_guard(run)
        started = time.time_ns()//1000
        if (current and current[1] == generation and obs.remaining(intent) > 0
                and confirmed <= started/1e6 < expires and time.monotonic() < deadline):
            written = os.write(fd, query)  # A short/failed write consumes this request too.
            if written == len(query):
                receive(fd, deadline, data)
                obs.tty_reader.verify_descriptor(endpoint[0], fd)
                current = obs.lookup(intent["topology_sha256"], serial)
                if current and current[1] == generation and obs.remaining(intent) > 0 and time.monotonic() < deadline:
                    after = generation
                    verified = time.time_ns()//1000
    except (OSError, ValueError, obs.base.OWNER.Stop, obs.tty_reader.ObserverError):
        pass
    obs.base.put(ticket, "nonce-raw", dict(intent_sha256=obs.sha(obs.canonical(owner)), written=written,
                 started_us=started, verified_us=verified, endpoint_after=after,
                 stream_hex=data.hex(), stream_sha256=sha(data)))


def outcome(obs, protocol, run, ready_raw):
    """Derive only from retained raw inputs; a reporting cut never resends."""
    ticket = obs.ticket(run)
    if not os.path.lexists(ticket/"nonce-intent.json"):
        return dict(state="not_attempted")
    if not os.path.lexists(ticket/"nonce-raw.json") or ready_raw is None:
        return dict(state="observation_gap")
    try:
        owner = obs.saved(ticket/"nonce-intent.json")
        raw = obs.saved(ticket/"nonce-raw.json")
        acm = obs.saved(ticket/"acm-intent.json")
        grant = obs.saved(ticket/"prepared.json")
        prepared = obs.saved(run/"prepared.json")
        accepted = obs.saved(ticket/"accepted.json")
        expires = min(grant["expires"], prepared["binding"]["expires_unix"])
        serial, banner = obs.witness()
        ready = bytes.fromhex(ready_raw["stream_hex"])
        challenge = owner["challenge"].encode("ascii")
        data = bytes.fromhex(raw["stream_hex"])
        q = b"\nY2Q6 Q "+serial[4:].encode("ascii")+b" "+challenge+b"\n"
        confirmed = confirmation(obs, run, ticket, acm)
        start, end = raw["started_us"], raw["verified_us"]
        if not (all(owner[k] == ready_raw[k] == v for k,v in acm.items())
                and prepared["binding_sha256"] == acm["binding_sha256"]
                and grant["run"] == str(run) and owner["grant_sha256"] == accepted["grant_sha256"] == obs.sha(obs.canonical(grant))
                and accepted["approval_sha256"] == sha((obs.base.PREFIX+owner["grant_sha256"]).encode())
                and grant["issued"] <= accepted["approved_at"] <= confirmed == owner["confirmed_at"]
                and ready_raw["state"] == "pid1_exact" and obs.finished(ready,banner)
                and owner["ready_hex"] == ready.hex() and owner["ready_sha256"] == ready_raw["stream_sha256"] == sha(ready)
                and owner["request_hex"] == q.hex() and len(q) == raw["written"] == 74
                and raw["intent_sha256"] == obs.sha(obs.canonical(owner))
                and len(data) <= MAX_REPLY_STREAM and raw["stream_sha256"] == sha(data)
                and raw["endpoint_after"] == owner["endpoint"] == ready_raw["endpoint_before"] == ready_raw["endpoint_after"]
                and isinstance(start,int) and isinstance(end,int) and confirmed <= start/1e6 < expires
                and acm["start_us"] <= start <= end <= ready_raw["verified_us"] < acm["start_us"]+obs.WINDOW*1000000
                and end-start <= obs.READ_SECONDS*1000000):
            return dict(state="unproved")
        frame = reply_frame(data)
        value, facts = protocol.response(frame or b"", serial, challenge)
    except (OSError, KeyError, TypeError, ValueError, obs.base.OWNER.Stop):
        return dict(state="unproved")
    return dict(state="matched", value=f"{value:03x}", reply_bytes=len(frame), **facts)
