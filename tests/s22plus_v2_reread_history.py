"""Offline-only tests using retained owner files. No operation entry point or USB access.

Run from the repository in the test namespace, without network or host devices.
The two original diagnostics do not identify the departing path. Model both
possibilities, never report either as the observed historical identity.
"""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import re
import tempfile
import json

import s22plus_mainline_auto_recovery_v1 as auto
import s22plus_mainline_m4_v1 as m4
from s22plus_mainline_access_v1 import endpoint, raw
from s22plus_native_adapter_v3 import Adapter
from s22plus_native_records_v3 import read, pin, verify, Journal
from s22plus_v2_usb_history import DEPARTURES, attended_return
from test_s22plus_odin_transition_core import FakeClock, SequenceRunner
from test_s22plus_odin_usbfs_identity import USB_008, node

ROOT = Path.cwd()
CORE = auto.transition
USB = CORE.usbfs_identity


def inventory_prefix(folder, closed, fields):
    """Compare old first-attempt birth captures. The missing node was not logged."""
    index=[x["receipt"] for x in read(verify(closed["raw_captures"]))["captures"]]
    def nodes(step):
        result={}
        for f in (folder/step).rglob("usbfs-birth-*-0000.capture.json"):
            match=re.fullmatch(r"usbfs-birth-(\d{3})-(\d{3})-0000\.capture\.json",f.name)
            key=tuple(map(int,match.groups()))
            assert pin(f) in index and key not in result
            handle=raw.load_handle(f)
            raw.require_success(handle)
            result[key]=raw.read_stdout(handle,maximum=256)
        return result
    before=nodes("io-install-native-first")
    partial=nodes("io-mainline-auto-recovery")
    after=nodes("io-recover-android")
    stable={k for k,v in before.items() if after.get(k)==v}
    assert len(stable)==16 and len(partial)==14
    assert all(before[k]==after[k]==v for k,v in partial.items())
    assert all(isinstance(fields[k],str) and str(int(fields[k]))==fields[k] for k in ("busnum","devnum"))
    candidate=tuple(int(fields[k]) for k in ("busnum","devnum"))
    assert candidate not in before and candidate not in after
    # usbfs enumerates the zero-padded paths lexicographically. This rank
    # is conditional on the 16 shared nodes being the only other nodes.
    order=sorted(stable|{candidate})
    assert sorted(partial)==order[:14] and order[14]==candidate
    return dict(stable_nodes=len(stable),verified_prefix=len(partial),
                inferred_next_rank=order.index(candidate)+1,departed_identity_proved=False)


def archived(study):
    version = m4.V2_DATA[study+"-20261216-1"]
    b = ROOT/version.owner/"task-1"
    c = read(b/"closed.json")
    g = read(verify(c["grant"]))
    operation = read(verify(c["operation"]))
    folder = b/"operation-0001"
    term = read(verify(c["current_android_terminal"]))
    attended_return(folder, c, term["mainline"], g, DEPARTURES[study])
    assert m4.release(operation["N"]) == version
    window = pin(folder/"io-mainline-auto-recovery/window.json")
    cap = pin(folder/"io-mainline-evidence/station/network/usb-tls.capture.json")
    assert cap in [r["receipt"] for r in read(verify(c["raw_captures"]))["captures"]]
    v = read(verify(operation["N"]["qualification"]))
    manifest = dict(network=v["network"],port=v["port"],candidate_id=v["ap"]["sha256"])
    fields = endpoint(raw.load_handle(verify(cap)),manifest)["fields"]
    key = "/dev/bus/usb/%03d/%03d" % (int(fields["busnum"]),int(fields["devnum"]))
    old = SimpleNamespace(adapter=Adapter(ROOT,folder),request=operation,grant=g)
    stop,=[r for r in Journal(folder/"journal").rows() if r["event"]=="stopped"]
    return old, version, window, key, inventory_prefix(folder,c,fields), stop["boottime_ns"]


def simulate(owner, window, source, mode, directory):
    bound = read(verify(window))
    policy = auto._initial_policy(owner,bound,window,directory)
    out = directory/"endpoints"
    fake = FakeClock()
    runner = SequenceRunner(["","","",USB_008])
    scans = []
    path = source if mode!="foreign" else "/dev/bus/usb/999/999"
    assert (path==source)==(mode!="foreign")

    def inventory():
        scans.append(fake.monotonic())
        if len(scans)==1 or mode=="twice":
            raise USB.UsbfsEndpointDeparture(path,inventory_paths=(path,))
        return {USB_008:node(USB)} if fake.monotonic()>=4 else {}

    try:
        with CORE.transaction_session(out) as lease:
            r=CORE.wait_for_single_live_endpoint(Path("fixture-only"),out,timeout_sec=5,
                lease=lease,runner=runner,poll_sec=1,monotonic=fake.monotonic,sleep=fake.sleep,
                endpoint_observer_factory=lambda:USB.MeasuredUsbfsIdentityObserver(inventory_reader=inventory),
                allow_empty_census_departure=True,**policy)
    except CORE.OdinMeasuredEvidenceFailure as exc:
        assert exc.failure_kind=="usbfs-endpoint-departed"
        assert exc.observation_stage==CORE.INITIAL_INVENTORY_OBSERVATION_STAGE
        assert mode in ("legacy","foreign","twice") and runner.index==0
        assert len(scans)==(2 if mode=="twice" else 1)
    else:
        assert mode=="match" and not r.timed_out and r.ticket.device_identity==USB.immutable_identity(node(USB))
        assert r.next_sequence==runner.index==4 and fake.monotonic()==4
    marker=out/"station-departure-reobserved.json"
    assert marker.exists()==(mode in ("match","twice"))
    assert (directory/"initial-departure.json").exists()==(mode!="legacy")
    if marker.exists():
        match=read(directory/"station-path-match.json")
        loss=read(verify(match["missing"]))
        assert loss["path"]==source and loss["window"]==window
        assert read(marker)==loss["diagnostic"] and read(verify(loss["diagnostic"]))["snapshot_persisted"] is False
    return dict(mode=mode,marker=marker.exists(),synthetic_enumerations=runner.index)


def check(study):
    old, version, window, source, prefix, stopped=archived(study)
    assert not auto._reread_owner(old,"N_INTENDED")
    results=[]
    with tempfile.TemporaryDirectory() as d:
        for mode in ("legacy","match","foreign","twice"):
            base=Path(d)/mode
            base.mkdir()
            if mode=="legacy":
                results.append(simulate(old,window,source,mode,base))
                continue
            # Isolated in-memory stand-in for the new release identity. Keep
            # the original signed evidence bound to its own unmodified owner.
            with (patch.object(m4,"REREAD",{"reread-20261216-1":version}),
                  patch.object(auto,"host_boot",return_value=old.grant["host_boot"]),
                  patch.object(auto,"clock",return_value=stopped)):
                results.append(simulate(old,window,source,mode,base))
    assert not auto._reread_owner(old,"N_INTENDED")
    return dict(archived=prefix,simulated=results)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    print(json.dumps({name:check(name) for name in DEPARTURES}))
