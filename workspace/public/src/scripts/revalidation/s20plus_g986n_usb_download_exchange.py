"""One durable Download request on the USB2 generation that answered this run."""
import hashlib
import os
import time


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepare_control(owner, obs, run, ready):
    t = obs.ticket(run)
    intent = obs.intent_for(run,obs.saved(run/"prepared.json"))
    selected = obs.saved(t/"auto-selection.json")
    result = owner.t.link_exchange().outcome(obs,owner.protocol(),run,ready)
    owner.t.require(result.get("state")=="matched" and result["attachment"]=="automatic-before-cue"
                    and selected["observation"]==intent and ready["endpoint_after"]==selected["endpoint"]
                    and obs.saved(t/"acm-intent.json")==intent, "missing untouched-cable USB2 proof")
    query = obs.saved(t/"nonce-intent.json")
    raw = obs.saved(t/"nonce-raw.json")
    serial,_ = obs.witness()
    probe = owner.protocol().Probe(serial[4:].encode(),query["challenge"].encode())
    frame = owner.t.link_exchange().reply_frame(bytes.fromhex(raw["stream_hex"]))
    packet = probe.download(frame,owner.return_key())
    return packet,dict(binding_sha256=intent["binding_sha256"],grant_sha256=query["grant_sha256"],
                       endpoint=selected["endpoint"],ready_sha256=sha(obs.canonical(ready)),
                       raw_sha256=sha(obs.canonical(raw)),packet_sha256=sha(packet),size=len(packet))


def dispatch(owner, obs, run, fd, ready, deadline):
    t = obs.ticket(run)
    name = "download-command"
    if os.path.lexists(t/(name+"-intent.json")): return
    packet, identity = prepare_control(owner,obs,run,ready)
    def fresh():
        grant,key=obs.base.accepted(run,fresh=True)
        prepared=obs.saved(run/"prepared.json")
        obs.live_guard(run)
        serial,_=obs.witness()
        topology=prepared["binding"]["endpoint"]["topology_sha256"]
        pair=owner.nonce.prior.checked_connector(topology)
        ep=obs.lookup(topology,serial)
        owner.t.require(grant["run"]==str(run) and grant["candidate"]==owner.CANDIDATE
                        and grant["original"]==owner.nonce.live.parent.ORIGINAL
                        and grant["profile"]==owner.PROFILE and key==identity["grant_sha256"]
                        and prepared["binding_sha256"]==identity["binding_sha256"]
                        and ep and ep[1]==identity["endpoint"] and pair.superspeed.vacant()
                        and obs.remaining(obs.intent_for(run,prepared))>0
                        and time.time()<min(grant["expires"],prepared["binding"]["expires_unix"])
                        and time.monotonic()<deadline, "Download command binding expired or changed")
        obs.tty_reader.verify_descriptor(ep[0],fd)
    fresh()
    obs.base.put(t,"control-ready",ready)
    intent=dict(**identity,at_us=time.time_ns()//1000)
    obs.base.put(t,name+"-intent",intent)
    written=None
    try:
        fresh()
        owner.t.require(obs.saved(t/(name+"-intent.json"))==intent,"control owner changed")
        owner.t.require(time.monotonic()<deadline,"Download request expired")
        written=os.write(fd,packet)
    finally:
        obs.base.put(t,name+"-result",dict(parent=sha(obs.canonical(intent)),written=written,
                                          at_us=time.time_ns()//1000,replay=False))


def completed(owner,obs,run):
    t=obs.ticket(run)
    ready=obs.saved(t/"control-ready.json")
    raw=obs.saved(t/"nonce-raw.json")
    packet,identity=prepare_control(owner,obs,run,ready)
    intent=obs.saved(t/"download-command-intent.json")
    result=obs.saved(t/"download-command-result.json")
    grant,_=obs.base.accepted(run)
    prepared=obs.saved(run/"prepared.json")
    return (intent==dict(**identity,at_us=intent["at_us"]) and
            result==dict(parent=sha(obs.canonical(intent)),written=len(packet),at_us=result["at_us"],replay=False)
            and raw["verified_us"]<=ready["verified_us"]<=intent["at_us"]<=result["at_us"]
            <min(grant["expires"],prepared["binding"]["expires_unix"],
                 ready["start_us"]/1e6+obs.WINDOW)*1e6)
