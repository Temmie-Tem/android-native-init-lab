"""Passive LINK_02 evidence collector. No worker RPC, USB, lease, permit or recovery control."""
import ipaddress
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from uuid import UUID

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
SRC = ROOT/"workspace/public/src"
sys.path[:0] = [str(HERE), str(SRC), str(SRC/"scripts/revalidation"), str(SRC/"scripts/host_tools")]
import receiver as rx
import s22plus_approved_terminal_tasks_v1 as backend
import s22plus_mainline_auto_recovery_v1 as recovery
import s22plus_mainline_m4_v1 as m4
import s22plus_mainline_terminal_v1 as entry
from s22plus_native_records_v3 import clock, host_boot, pin, publish, read, require, verify
from s22plus_native_task_v3 import validate_grant
from s22plus_v2_attended_registry import LINK02_ID


def dispatch(digest):
    version = m4.LINK02[LINK02_ID]
    base = ROOT/version.owner
    folder = base/backend.DISPATCH
    receipt = pin(folder/"intent.json")
    intent = read(verify(receipt))
    require(receipt["sha256"] == digest and read(folder/"spawned.json")["intent"] == receipt
            and intent["host_boot"] == host_boot() and intent["schema"] == "s22plus-terminal-dispatch-v1",
            "wrong terminal launch")
    backend.verify_bridge(ROOT, expected=intent["bridge_review"])
    bound = entry.bundle(ROOT, base, approval=True)
    task = bound["task_value"]
    require(all(intent[k] == bound[k] for k in ("task","entry","approval","preceding_closed"))
            and intent["command"] == ["/usr/bin/python3", bound["entry"]["path"], *bound["entry_args"]]
            and intent["entry_review"] == bound["review"] and task["recovery_mode"] == "attended"
            and task["operations"] == ["mainline-ram"] and task["operation_budget"] == 1
            and task["seconds"] == 2100 and task["N"] == m4.image_for(ROOT, version),
            "different attended task")
    return bound, receipt


def await_launch(bound, intent):
    """Follow only complete, atomically published records of the original N transfer."""
    directory = bound["directory"]
    op = directory/"operation-0001"
    closed = directory/"closed.json"
    grant_path = directory/"grant.json"
    # A fresh grant has to open within 300 s of the earlier D0.
    end = intent["boottime_ns"] + 300*rx.SECOND
    grant = request = None
    sequence = 0
    while clock() < end and not closed.exists():
        if grant is None and grant_path.is_file():
            grant_ref = pin(grant_path)
            grant = read(verify(grant_ref))
            require((directory/"journal").is_dir() and grant["task"] == bound["task"]
                    and grant["host_boot"] == intent["host_boot"]
                    and intent["boottime_ns"] <= grant["opened_ns"] <= clock(), "foreign grant")
            validate_grant(bound["task_value"], grant, grant_path)
            end = grant["deadline_ns"] - 680*rx.SECOND
        if grant and request is None and (op/"operation.json").is_file():
            request = read(op/"operation.json")
            require(request["operation"] == "mainline-ram" and request["grant"] == grant_ref
                    and request["task"] == bound["task"] and request["N"] == bound["task_value"]["N"],
                    "different operation")
        path = op/"journal"/f"{sequence:04d}.json"
        if request and path.is_file():
            row = read(path)
            sequence += 1
            if row["event"] != "effect-intent" or row["data"]["action"] != "transfer" or row["data"]["role"] != "N":
                continue
            # Reuse the recovery owner's original-launch checks without entering recovery.
            adapter = SimpleNamespace(directory=op, folder=lambda name: op/("io-"+name))
            basis = recovery.window(adapter, request)
            require(basis["phase"] == "N_INTENDED" and basis["deadline_ns"] == end
                    and basis["operation"] == pin(op/"operation.json") and request == read(op/"operation.json")
                    and grant["opened_ns"] <= basis["opened_ns"] <= clock(), "wrong N window")
            return request, basis, rx.Window(basis["opened_ns"], grant["deadline_ns"], closed)
        if (bound["base"]/backend.DISPATCH/"result.json").exists():
            break
        time.sleep(.02)
    raise ValueError("no live native launch")


def usb_witness(folder, request, basis, value, identity):
    """Authenticate the saved USB hello even if the subsequent service permit failed."""
    hellos = list(folder.glob("hello-*.json"))
    if not hellos:
        require(not (folder/"start-permit.json").exists(), "missing signed hello")
        return None, None
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from mainline.s22plus_native_data_backup_h0.receive_tls import verify_route_signature, admit_route
    require(len(hellos) == 1, "multiple USB witnesses")
    owner = read(folder/"owner.json")
    ref = pin(hellos[0])
    hello = read(verify(ref))
    raw = bytes.fromhex(hello["hello"])
    cert = x509.load_pem_x509_certificate(verify(value["credentials"]["server.crt"]).read_bytes())
    peer = cert.fingerprint(hashes.SHA256()).hex()
    require(owner["operation"] == basis["operation"] and owner["host_boot"] == basis["host_boot"]
            and owner["runner_task"] == request["task"] and owner["grant"] == request["grant"]
            and owner["station_start"] == "USB1" and owner["server_sha256"] == peer
            and owner["task"] == identity.task.hex() and owner["image"] == identity.image
            and owner["from_ns"] <= hello["at"] < owner["end_ns"]
            and len(raw) > 973 and len(raw) == 973+raw[972] and raw[:40] == b"W12HEL01"+identity.task
            and any(raw[40:72]) and any(raw[72:104]) and hellos[0].name == "hello-"+raw[40:72].hex()+".json",
            "foreign USB witness")
    boot = UUID(raw[104:140].decode("ascii"))
    require(boot.int and str(boot).encode() == raw[104:140], "invalid USB boot")
    route = dict(raw=raw[140:972].hex(), signature=raw[973:].hex(), boot_id=str(boot),
                 nonce=raw[40:72].hex(), peer=peer)
    verify_route_signature(cert, route)
    admit_route(route)
    return boot, ref


def observe(out, bound, receipt):
    value = read(verify(bound["task_value"]["N"]["qualification"]))
    identity = rx.Identity.from_delivery(value)
    plan = value["lan_plan"]
    captures = rx.raw.prepare_capture_dir(out)
    request, basis, window = await_launch(bound, read(verify(receipt)))
    require(window.live(clock()), "observation window already closed")
    handles = rx.collect(captures, plan, window, identity)
    folder = bound["directory"]/"operation-0001/io-mainline-evidence/watchdog"
    boot, witness = usb_witness(folder, request, basis, value, identity)
    receiver = rx.Receiver(identity, boot, ipaddress.IPv4Interface(plan["host"]), window)
    receiver.consume(handles)
    conflict = boot is not None and receiver.record is not None
    return dict(authority=False, intent=receipt, task=bound["task"], grant=request["grant"],
                basis=basis, end_ns=window.end, witness=witness, captures=[pin(h.receipt_path) for h in handles],
                record_boot=str(receiver.record_boot) if receiver.record_boot else None,
                conflicting_usb=conflict, **receiver.report(authenticated_usb=boot is not None and not conflict))


def main():
    os.umask(0o077)
    require(sys.flags.isolated and len(sys.argv) == 2, "expected dispatch digest")
    bound, receipt = dispatch(sys.argv[1])
    out = bound["base"]/"v2-journal/link02"
    require(out.resolve() == out, "indirect output")
    out.mkdir(mode=0o700)
    try:
        result = observe(out, bound, receipt)
    except Exception as error:
        result = dict(authority=False, intent=receipt, error_type=type(error).__name__)
    publish(out/"result.json", result)


if __name__ == "__main__":
    main()
