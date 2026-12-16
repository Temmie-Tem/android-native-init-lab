"""Offline FYG8 return study. Run in the isolated test namespace.

Separate the real post-enumeration departure from the modelled first-poll
failure. All model outputs go to temporary directories, never to an owner.
"""
from collections import Counter
import json
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from s22plus_v2_reread_history import (ROOT, CORE, USB, auto, m4, raw, endpoint,
                                      Journal, Adapter, read, pin, verify, simulate)
from s22plus_native_target_io_v3 import health_projection

CLOSURE = "4ceb0712dae0da65c0b49c7859ab6cb20b54710ef4cc9081ace9539298ff5b5e"
DIAGNOSTIC = "a80bb98b26b8e953486d43f013bc2bb3fd1dce48d5b94c8268714857f4c49466"


def history():
    version=m4.REREAD["reread-20261216-1"]
    folder=ROOT/version.owner/"task-1"
    op=folder/"operation-0001"
    assert pin(folder/"closed.json")["sha256"]==CLOSURE
    closed=read(folder/"closed.json")
    grant=read(verify(closed["grant"]))
    request=read(verify(closed["operation"]))
    task=read(verify(closed["task"]))
    assert closed["operation"]==pin(op/"operation.json")
    assert grant["task"]==request["task"]==closed["task"]==pin(folder/"task.json")
    assert request["grant"]==closed["grant"] and request["N"]==task["N"]
    assert m4.release(task["N"])==version and request["A"]==task["A"]
    assert closed["original_A_transfers_total"]==closed["original_N_transfers_total"]==1
    terminal=read(verify(closed["current_android_terminal"]))
    assert closed["current_android_terminal"]==pin(op/"terminal.json")
    assert terminal["terminal_state"]==closed["terminal_state"]=="ANDROID_CLOSED_HEALTHY"
    health=read(verify(read(verify(terminal["terminal_result"]))["health"]))
    assert health==health_projection(health["captures"],task["target"],task["A"])
    assert health["rooted_android_health"] and len(health["captures"])==7
    pre=read(op/"io-preflight/health.json")
    assert pre["partition_sha256"]==health["partition_sha256"] and pre["boot_id_sha256"]!=health["boot_id_sha256"]
    main=terminal["mainline"]
    assert main["original_a_return_proved"] and not main["replay_authorized"]
    assert main["automatic_download_arrival_observed"] and main["automatic_original_a_dispatched"]
    assert not any(row["event"]=="stopped" for row in Journal(op/"journal").rows())
    owner=SimpleNamespace(adapter=Adapter(ROOT,op), request=request, grant=grant)
    result=m4.rederive(owner.adapter,request)
    assert result==main["observation"] and main["authenticated_usb"]
    proof=result["proof"]
    assert proof["virtual"] is False and proof["send_accepted"] and len(proof["events"])==27
    assert len(bytes.fromhex(read(verify(proof["packet_received"]))["packet"]))==164

    index={r["receipt"]["path"]:r["receipt"] for r in read(verify(closed["raw_captures"]))["captures"]}
    def capture(path):
        assert pin(path)==index[str(path)]
        handle=raw.load_handle(path)
        raw.require_success(handle)
        return handle

    v=read(verify(task["N"]["qualification"]))
    net=op/"io-mainline-evidence/station/network"
    manifest=dict(network=v["network"],candidate_id=v["ap"]["sha256"],port=v["port"])
    before,tls=[endpoint(capture(net/("usb-"+k+".capture.json")),manifest) for k in ("before","tls")]
    assert before==tls and tls
    bus,device=[int(tls["fields"][k]) for k in ("busnum","devnum")]
    source="/dev/bus/usb/%03d/%03d"%(bus,device)
    root=op/"io-mainline-auto-recovery"
    window=pin(root/"window.json")
    e=root/"endpoints"
    assert not any(f.exists() for f in (root/"initial-departure.json",root/"station-path-match.json",
                                        e/"station-departure-reobserved.json"))
    diagnostic,=e.rglob("odin-diagnostic-failure-*.json")
    assert pin(diagnostic)["sha256"]==DIAGNOSTIC
    diag=read(diagnostic)
    assert diag["failure_kind"]=="usbfs-endpoint-departed" and not diag["snapshot_persisted"]
    assert diag["observation_stage"]==CORE.DIAGNOSTIC_OBSERVATION_STAGE
    assert diag["attempted_snapshot_sequence"]==diag["ordinal"]==0
    runs=sorted(e.rglob("sequence-*.capture.json"))
    assert [p.name for p in runs]==[f"sequence-{s:06d}-attempt-{a:04d}.capture.json"
                                     for s,a in ((0,0),(0,1),(1,0),(2,0))]
    assert [bool(raw.read_stdout(capture(p),maximum=65536).strip()) for p in runs]==[False,False,False,True]
    snapshots=sorted(e.rglob("odin-snapshot-*.json"))
    assert len(snapshots)==3
    for i,f in enumerate(snapshots):
        snap=read(f)
        assert snap["sequence"]==i and snap["raw_capture_receipt"]==pin(runs[i+1])
        USB.validate_enumeration_evidence(snap["endpoint_transition_evidence"])
        assert len(snap["live_devices"])==int(i==2)
    # A separate generation must be identified before the automatic restore.
    obs=read(verify(main["automatic_recovery_observation"]))
    bound=read(verify(window))
    assert obs["window"]==window and obs["status"]=="EXACT_DOWNLOAD_OBSERVED"
    assert bound["operation"]==closed["operation"] and bound["phase"]=="N_INTENDED"
    assert bound["opened_ns"]<=obs["observed_ns"]<bound["deadline_ns"]==grant["deadline_ns"]-680*10**9
    ticket=CORE.EndpointTicket(**obs["ticket"])
    assert Path(ticket.snapshot_receipt)==snapshots[2] and ticket.snapshot_sequence==2
    assert auto.after_original_generation(auto.ticket_generation(read(verify(bound["basis"]))["ticket"]),ticket)

    # File ordinal counts support the timing comparison without relying on
    # mutable filesystem timestamps. No path is present in the failed diagnostic.
    stable=read(snapshots[0])["endpoint_transition_evidence"]["inventory_paths"]
    assert len(stable)==16 and source not in stable
    assert stable==read(snapshots[1])["endpoint_transition_evidence"]["inventory_paths"]
    assert set(stable)|{ticket.device}==set(read(snapshots[2])["endpoint_transition_evidence"]["inventory_paths"])
    counts=Counter()
    for f in e.glob("usbfs-birth-*.capture.json"):
        match=re.fullmatch(r"usbfs-birth-(\d{3})-(\d{3})-\d{4}\.capture\.json",f.name)
        capture(f)
        counts["/dev/bus/usb/%s/%s"%match.groups()]+=1
    rank=sorted([*stable,source]).index(source)+1
    assert rank==15 and counts[source]==1 and counts[ticket.device]==3
    assert [counts[k] for k in sorted(stable)]==[9]*14+[8]*2 and len(counts)==18
    real=dict(first_inventory_reread=False,after_empty_enumeration=True,automatic_original=True,
              diagnostic=diag["observation_stage"],station_rank=rank,healthy=True)

    # Retain the actual release and its signed station proof. Vary only the
    # synthetic first departure. Never call an execution or transfer method.
    assert auto._reread_owner(owner,bound["phase"])
    model=[]
    with (tempfile.TemporaryDirectory() as tmp,
          patch.object(auto,"host_boot",return_value=grant["host_boot"]),
          patch.object(auto,"clock",return_value=obs["observed_ns"])):
        for mode in ("match","foreign","twice"):
            path=Path(tmp)/mode
            path.mkdir()
            model.append(simulate(owner,window,source,mode,path))
    return dict(hardware=real,simulated_only=model,new_device_actions=0)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    print(json.dumps(history()))
