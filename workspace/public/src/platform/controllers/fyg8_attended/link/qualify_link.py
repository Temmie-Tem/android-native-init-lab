"""H0 qualification of an identity-corrected USB1 service. No device or registration."""
import hashlib
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/"bridge"), str(HERE.parent)]
import qualify_bridge as old
import usb_identity
import s22plus_mainline_access_v1 as access
from s22plus_native_records_v3 import pin, read, verify, require, publish

CLOSURE = "efb15add98ba8a2f21ad77ab06e9188bd2141be5039e81fdd41bb4d3740a5c4e"
LAST = old.OUT/"s22plus-v2-bridge-attended-h0-20261216-2/task-1"
CASES = sorted(set(old.prior.CASES) | old.PRE |
               {"early", "under-load", "meter-edge", "first-byte", "observe-loss"})


def predecessor():
    ref = pin(LAST/"closed.json")
    require(ref["sha256"] == CLOSURE, "wrong USB1 closure")
    closed = read(verify(ref))
    task = read(verify(closed["task"]))
    terminal = read(verify(closed["current_android_terminal"]))
    report = terminal["mainline"]
    h = read(verify(read(verify(terminal["terminal_result"]))["health"]))
    require(closed["task"] == pin(LAST/"task.json") and terminal["research_closed"] is True
            and closed["scientific_status"] == report["status"] == "NO_PROOF"
            and closed["terminal_state"] == terminal["terminal_state"] == "ANDROID_CLOSED_HEALTHY"
            and closed["original_A_transfers_total"] == closed["original_N_transfers_total"] == 1
            and report["authenticated_usb"] is False and report["original_a_return_proved"] is True
            and report["replay_authorized"] is False and h["rooted_android_health"] is True
            and h == old.health_projection(h["captures"], task["target"], task["A"]),
            "predecessor has not closed with healthy original Android")
    return ref, read(verify(task["N"]["qualification"]))


def replay(base, source, delivery, positive):
    """Use the unchanged endpoint parser on a raw, indexed observation."""
    index = read(verify(read(base/"closed.json")["raw_captures"]))["captures"]
    file = base/"operation-0001/io-mainline-evidence"/source
    receipt = pin(file)
    require(receipt in [r["receipt"] for r in index], "unindexed USB witness")
    handle = access.raw.load_handle(verify(receipt))
    plan = dict(network=delivery["network"], candidate_id=delivery["ap"]["sha256"], port=delivery["port"])
    try:
        match = access.endpoint(handle, plan)
    except ValueError as e:
        if positive or str(e) != "wrong USB device on the bound path":
            raise
    else:
        require(positive and match, "unexpected USB identity result")
    return receipt


def board(q):
    ref, last = predecessor()
    _, pilot = old.prior.previous()
    _, station = old.predecessor()
    # Reuse the complete USB1 executable, VM, AP, keys and LAN checks. This
    # helper only returns a draft. Never publish the station-derived plan.
    delivery, tests = old.board(q)
    root = q/"build/board"
    runtime = delivery["runtime_sources"]
    require(set(runtime) == set(last["runtime_sources"]) and
            {k for k, v in runtime.items() if v["sha256"] != last["runtime_sources"][k]["sha256"]}
            == {"initramfs"} and delivery["ap"]["sha256"] != last["ap"]["sha256"],
            "unexpected change outside credentials")
    previous_ram = old.unpack(verify(last["runtime_sources"]["initramfs"], maximum=128 << 20).read_bytes())
    ram = old.unpack(verify(runtime["initramfs"], maximum=128 << 20).read_bytes())
    changed = set(old.MEMBERS) | {"identity/"+role+"-"+name for role in ("cancel","observe")
                               for name in ("client.crt","server.crt","server.key")}
    require(set(ram) == set(previous_ram) and {k for k in ram if ram[k]!=previous_ram[k]} == changed
            and all(ram[k][1:]==previous_ram[k][1:] for k in changed), "rekey or member drift")
    header = (root/"board.inc").read_text()
    packaged = usb_identity.packaged_inputs(delivery, header)
    delivery["network"] = usb_identity.network_for_service(packaged, pilot["network"], station["network"])
    delivery["predecessor"] = ref
    require(delivery["network"]["serial"] != station["network"]["serial"] and
            last["network"] == station["network"], "not the isolated USB serial correction")
    proof = dict(header=pin(root/"board.inc"), fields=sorted(packaged),
                 positive=replay(old.prior.PREV, "network-W/usb-after-connect.capture.json", delivery, True),
                 negative=replay(old.PREVIOUS, "station/network/usb-tls.capture.json", delivery, False),
                 network_digest=network_digest(packaged))
    return delivery, tests, proof


def network_digest(network):
    import json
    return hashlib.sha256(json.dumps(network, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def unit(q, case):
    require(case in CASES, "unknown case")
    if case not in {"early","meter-edge"}:
        return old.unit(q, case)
    # All fresh cases use a single directory, including bounded-window runs.
    folder = q/"build/diagnosis"/case
    ref = pin(folder/"result.json")
    row = read(verify(ref))
    serial = old.prior.checked(folder/"serial.log",row["serial_sha256"]).decode(errors="replace")
    require(row["case"]=="normal" and row["vm"] is True and row["physical"] is False and
            row["kernel"]==old.sha(old.prior.vm.model.KERNEL) and
            row["initramfs"]==read(q/"build/vm/build.json")["initramfs"] and
            row["steps"]==len(list(folder.glob("step-*.json"))) and row["done"] is True
            and row["permit_count"]==1 and row["tls"]=="completed" and (folder/"done.json").is_file()
            and serial.count("VM_GUARD intercepted ")==1, "unexpected partial service result")
    result = old.observe(folder,case,serial,row)
    result["start_events"] = old.audit_start(folder,case,serial,q/"build/vm/keys")
    return ref, result


def seal(q):
    _, last = predecessor()
    previous = read(verify(last["qualification"]))
    old.check_build(q/"build/vm",True)
    records, results = {}, {}
    for case in CASES:
        records[case],results[case] = unit(q,case)
    delivery, tests, identity = board(q)
    require(old.sha(q/"build/vm/transport")==old.sha(q/"build/board/transport"), "transport differs")
    require(all(verify(p) for p in previous["input_sources"]), "USB1 builder drift")
    import s22plus_v2_service_start as bridge
    inputs = previous["input_sources"]+[pin(Path(__file__).resolve()),pin(Path(usb_identity.__file__).resolve())]
    proof = dict(schema="USB1", status="H0_ONLY", input_sources=inputs, authority=False, device_actions=0,
                 predecessor=delivery["predecessor"], ap=delivery["ap"], loader=tests, records=records,
                 results=results, lan_identity=delivery["lan_identity"], usb_identity=identity,
                 owner_source=pin(Path(old.owner.__file__).resolve()), observer_source=pin(Path(old.usb.__file__).resolve()),
                 start_source=pin(Path(bridge.__file__).resolve()))
    receipt = publish(q/"qualification.json",proof)
    final = publish(q/"delivery.json",dict(delivery,qualification=receipt,qemu=list(records.values())))
    print("sealed",final["sha256"])


if __name__=="__main__":
    os.umask(0o077)
    mode,path,*cases = sys.argv[1:]
    q = Path(path).absolute()
    require(__debug__ and q.resolve()==q and q.is_relative_to(old.OUT), "H0 output only")
    if mode=="board":
        print(board(q)[0]["ap"]["sha256"])
    elif mode=="seal":
        seal(q)
    elif mode=="unit":
        for case in cases:
            print(case,unit(q,case)[1].get("start_events"))
    else:
        raise ValueError("board, unit or seal required")
