"""H0 only. Qualify a fresh station control against the actual successful image.

Reuse the complete STA1 builder and VM parser. The experimental predecessor
is the last healthy negative. The reference for binary parity is STA1.
"""
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/"early"), str(HERE.parent)]
import qualify_station as sta
import usb_identity
import s22plus_mainline_access_v1 as access
from s22plus_native_records_v3 import pin, publish, read, require, verify
from s22plus_v2_attended_registry import network_digest

PREVIOUS = sta.OUT/"s22plus-v2-link-attended-h0-20261216-1/task-1"
REFERENCE = sta.OUT/"s22plus-v2-station-attended-h0-20261216-2/task-1"
CLOSURE = "8969cc98307a853b9202077ac540f71007d7c7b8ee6edc559a34579deb9a7f5a"
CONTROL = "4af9085009ca05487cd961b351b913818aca3bac6c95999e56344bc91fd8ec76"


def checked(base, digest, outcome):
    ref = pin(base/"closed.json")
    require(ref["sha256"] == digest, "closure changed")
    closed = read(verify(ref))
    task = read(verify(closed["task"]))
    end = read(verify(closed["current_android_terminal"]))
    main = end["mainline"]
    health = read(verify(read(verify(end["terminal_result"]))["health"]))
    value = read(verify(task["N"]["qualification"]))
    require(closed["task"] == pin(base/"task.json") and task["N"]["ap"] == value["ap"]
            and closed["original_N_transfers_total"] == closed["original_A_transfers_total"] == 1
            and closed["terminal_state"] == end["terminal_state"] == "ANDROID_CLOSED_HEALTHY"
            and end["research_closed"] is True and main["original_a_return_proved"] is True
            and main["replay_authorized"] is False and closed["scientific_status"] == main["status"] == outcome
            and main["authenticated_usb"] is (base == REFERENCE) and health["rooted_android_health"] is True
            and health == sta.health_projection(health["captures"],task["target"],task["A"]),
            "wrong comparison or return")
    if base == REFERENCE:
        proof = main["observation"]["proof"]
        require(value["variant"] == "STA1" and proof["virtual"] is False and len(proof["events"]) == 27
                and proof["send_accepted"] is True and proof["packet_received"]
                and proof["next_unconfirmed"] is None, "incomplete reference")
    return ref, task, value


def capture(q):
    _, task, value = checked(PREVIOUS, CLOSURE, "NO_PROOF")
    link = read(verify(value["lan_identity"]))
    record = sta.observe(task["mainline_access"],q/"build/board",value["lan_plan"],
                         link["station"],link["mac"],remeasure=True)
    publish(q/"build/board/lan_plan.json",record)


def seal(q):
    prev, task, last = checked(PREVIOUS, CLOSURE, "NO_PROOF")
    reference, original, control = checked(REFERENCE, CONTROL, "AUTHENTICATED_STATION_TRACE")
    require(all(original[k] == task[k] for k in ("A","lane","target")), "target changed")
    sta.rebuilt(q/"build/vm",True)
    records = {}
    for name in sorted([*sta.CASES, "disconnect", "deny", "hang"]):
        ref = pin(q/"build/tests"/name/"result.json")
        require(read(verify(ref)) == sta.summarize(q/"build",name), "wrong VM case")
        records[name] = ref
    # sta.board verifies its original negative and produces an unpublished draft.
    value, tests = sta.board(q)
    value["predecessor"] = prev
    require(value["ap"] not in (control["ap"],last["ap"]) and
            value["ap"]["sha256"] not in (control["ap"]["sha256"],last["ap"]["sha256"])
            and all(value["lan_plan"] == dict(old["lan_plan"],ifindex=value["lan_plan"]["ifindex"])
                    for old in (last,control)), "wrong physical comparison")
    runtime = value["runtime_sources"]
    baseline = control["runtime_sources"]
    require(set(runtime) == set(baseline) and
            {k for k in runtime if runtime[k]["sha256"] != baseline[k]["sha256"]} == {"initramfs"}
            and runtime["transport"]["sha256"] == sta.sha(q/"build/vm/transport"), "executable drift")
    def ram(sources):
        return sta.unpack(verify(sources["initramfs"],maximum=128<<20).read_bytes())
    before, after = ram(baseline), ram(runtime)
    require(list(before) == list(after) and
            {k for k in before if before[k] != after[k]} == set(sta.MEMBERS)
            and all(before[k][1:] == after[k][1:] for k in sta.MEMBERS), "RAM layout or credential drift")
    def credentials(v):
        return {p["sha256"] for p in [*v["credentials"].values(),v["binding"],v["wifi_key"]]}
    require(not credentials(value) & (credentials(last)|credentials(control)), "reused credential")
    header = q/"build/board/board.inc"
    peer = usb_identity.packaged_inputs(value, header.read_text())
    for plan in (value["network"], control["network"]):
        usb_identity.require_match(peer,plan)
    file = REFERENCE/"operation-0001/io-mainline-evidence/station/network/usb-tls.capture.json"
    capture = pin(file)
    index = read(verify(read(verify(reference))["raw_captures"]))["captures"]
    require(any(r["receipt"] == capture for r in index) and
            access.endpoint(access.raw.load_handle(verify(capture)),
                            dict(network=peer,candidate_id=value["ap"]["sha256"],port=value["port"])),
            "successful station identity rejected")
    evidence = dict(reference=reference,capture=capture,header=pin(header),
                    network_digest=network_digest(peer))
    modules = [p for p in sta.HERE.iterdir() if p.suffix in (".py",".inc",".sh")]
    sources = [pin(p) for p in sorted(modules)]+[pin(p,maximum=128<<20) for p in sta.inputs]
    sources.extend([pin(Path(__file__).resolve()),pin(Path(usb_identity.__file__).resolve())])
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
