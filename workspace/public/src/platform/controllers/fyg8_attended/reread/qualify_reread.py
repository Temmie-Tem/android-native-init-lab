"""Offline STA1 rekey for a host-only change. No USB or device operation."""
import os
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent.parent / "readyfd"
sys.path.insert(0, str(BASE))
import qualify_readyfd as pair
from qualify_readyfd import sta, usb_identity, access, network_digest, read, pin, publish, require, verify

REFERENCE = sta.OUT / "s22plus-v2-readyfd-attended-h0-20261216-1/task-1"
CLOSURE = "2af0241e457da66a465a7b6cbbd3fc78347de4a70d5086a762971ecf345f0d39"


def predecessor():
    ref = pin(REFERENCE/"closed.json")
    require(ref["sha256"] == CLOSURE, "ready pair closure changed")
    closed = read(verify(ref))
    task = read(verify(closed["task"]))
    end = read(verify(closed["current_android_terminal"]))
    main = end["mainline"]
    health = read(verify(read(verify(end["terminal_result"]))["health"]))
    value = read(verify(task["N"]["qualification"]))
    require(closed["task"] == pin(REFERENCE/"task.json") and task["N"]["ap"] == value["ap"]
            and closed["original_N_transfers_total"] == closed["original_A_transfers_total"] == 1
            and closed["terminal_state"] == end["terminal_state"] == "ANDROID_CLOSED_HEALTHY"
            and closed["recovered"] is True and end["research_closed"] is True
            and main["original_a_return_proved"] is True and main["replay_authorized"] is False
            and closed["scientific_status"] == main["status"] == "AUTHENTICATED_STATION_TRACE"
            and main["authenticated_usb"] is True and health["rooted_android_health"] is True
            and health == sta.health_projection(health["captures"],task["target"],task["A"]),
            "not the healthy ready pair")
    proof = main["observation"]["proof"]
    require(value["variant"] == "STA1" and proof["virtual"] is False and len(proof["events"]) == 27
            and proof["send_accepted"] is True and proof["packet_received"]
            and proof["next_unconfirmed"] is None, "incomplete station receipt")
    return ref, task, value


def capture(q):
    _, task, last = predecessor()
    link = read(verify(last["lan_identity"]))
    record = sta.observe(task["mainline_access"],q/"build/board",last["lan_plan"],
                         link["station"],link["mac"],remeasure=True)
    publish(q/"build/board/lan_plan.json",record)


def seal(q):
    prev, task, prior = predecessor()
    pair.rebuilt(q/"build/vm",True)
    records = {}
    for name in sorted([*sta.CASES, "disconnect", "deny", "hang"]):
        ref = pin(q/"build/tests"/name/"result.json")
        require(read(verify(ref)) == sta.summarize(q/"build",name), "wrong VM case")
        records[name] = ref
    # Reuse the complete ready pair board verifier and replace the draft's
    # control reference with the more recent, independently verified closure.
    value, tests = pair.board(q)
    value["predecessor"] = prev
    _, control_task, control = pair.predecessor()
    require(all(task[k] == control_task[k] for k in ("A","lane","target"))
            and value["ap"]["sha256"] != prior["ap"]["sha256"]
            and value["lan_plan"] == dict(prior["lan_plan"],ifindex=value["lan_plan"]["ifindex"]),
            "not the expected comparison")
    runtime, baseline = value["runtime_sources"], prior["runtime_sources"]
    require(set(runtime) == set(baseline) and
            {k for k in runtime if runtime[k]["sha256"] != baseline[k]["sha256"]} == {"initramfs"}
            and runtime["transport"]["sha256"] == sta.sha(q/"build/vm/transport"), "guest drift")
    def ram(sources):
        return sta.unpack(verify(sources["initramfs"],maximum=128<<20).read_bytes())
    before, after = ram(baseline), ram(runtime)
    require(list(before) == list(after) and
            {k for k in before if before[k] != after[k]} == set(sta.MEMBERS)
            and all(before[k][1:] == after[k][1:] for k in before), "archive drift")
    def credentials(v):
        return {p["sha256"] for p in [*v["credentials"].values(),v["binding"],v["wifi_key"]]}
    require(not credentials(value) & (credentials(prior)|credentials(control)), "reused credential")
    header = q/"build/board/board.inc"
    peer = usb_identity.packaged_inputs(value,header.read_text())
    for plan in (value["network"],prior["network"]):
        usb_identity.require_match(peer,plan)
    capture = pin(REFERENCE/"operation-0001/io-mainline-evidence/station/network/usb-tls.capture.json")
    index = read(verify(read(verify(prev))["raw_captures"]))["captures"]
    require(any(r["receipt"] == capture for r in index) and
            access.endpoint(access.raw.load_handle(verify(capture)),
                            dict(network=peer,candidate_id=value["ap"]["sha256"],port=value["port"])),
            "ready pair endpoint differs")
    evidence = dict(reference=prev,capture=capture,header=pin(header),network_digest=network_digest(peer))
    modules = [p for p in sta.HERE.iterdir() if p.suffix in (".py",".inc",".sh")]
    sources = [pin(p) for p in sorted(modules)]+[pin(p,maximum=128<<20) for p in sta.inputs]
    sources.extend(pin(p) for p in [BASE/"build_readyfd.py",BASE/"qualify_readyfd.py",
                                   Path(__file__).resolve(),Path(usb_identity.__file__).resolve()])
    proof = dict(schema="STA1",status="H0_ONLY",authority=False,device_actions=0,ap=value["ap"],
                 predecessor=prev,lan_identity=value["lan_identity"],loader=tests,records=records,
                 sources=sources,observer=pin(sta.SRC/"scripts/revalidation/s22plus_early_station_v1.py"),
                 usb_identity=evidence)
    result = publish(q/"qualification.json",proof)
    print(publish(q/"delivery.json",dict(value,qualification=result,qemu=list(records.values())))["sha256"])


if __name__=="__main__":
    os.umask(0o077)
    q=Path(sys.argv[2]).absolute()
    require(__debug__ and q.resolve()==q and q.is_relative_to(sta.OUT), "private H0 path only")
    {"capture":capture,"seal":seal}[sys.argv[1]](q)
