"""Seal existing H0 evidence. No preparation, approval, lease or device entry."""
import hmac
import ipaddress
import json
import os
from pathlib import Path
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_board import ROOT, SRC, HERE, HOME, OUT, IN, build, require, sha, read, pin, publish
import package_soak as carrier
import station_vm as sta
import classify
import s22plus_v2_attended_registry as registry
from s22plus_native_records_v3 import verify

GUARD = OUT/"s22plus-v2-soak12h-reg-h0-20261217"


def local(home, name):
    path = home/name
    require(path.parent == home and path.resolve(strict=True) == path and path.is_dir(), "indirect input")
    return path


def guard_receipt(name, mode):
    folder = local(GUARD, name)
    receipt = pin(folder/"qualification.json")
    value = read(verify(receipt))
    require(value["mode"] == mode and not value["device_authority"] and not value["device_actions"]
            and value["promotions"] == 1 and value["refusals"] == 21 and not value["duplicate_promotion"]
            and 60000 <= value["switch_ms"] < 105000 and value["raw"] == sha(folder/"serial.log")
            and all(sha(SRC/path) == digest for path, digest in value["source"].items()), "RAM witness")
    return receipt


def replay(name, seconds, scale):
    trial = local(HOME, name)
    receipt = pin(trial/"verified.json")
    evidence = read(verify(receipt))
    src = verify(evidence["source"]).parent
    info = read(src/"build-sk02.json")
    require(local(HOME, src.name) == src and info["vm"] is True and not info["authority"]
            and not info["device_actions"] and info["duration"] == seconds and info.get("scale", 1) == scale
            and info["archive"] == sha(src/"init.cpio.gz") and info["kernel"] == build.PERF_SHA
            and evidence["vm"] is True and not evidence["device_actions"] and not evidence["authority"]
            and evidence["elapsed"] >= seconds/scale and evidence["trace"] == pin(trial/"trace.jsonl")
            and evidence["console"] == pin(trial/"console.log"), "VM input or duration")
    for ref in info["sources"]:
        verify(ref)
    verify(evidence["observer"])
    require(evidence["probe_sha256"] == sha(HERE/"probe.py") and
            evidence["classifier_sha256"] == sha(HERE/"classify.py"), "different probe or classifier")
    owner = read(trial/"owner.json")
    value = dict(sta.config(src), lan_plan=owner["network"])
    trace = sta.station.decode(trial, value, owner, virtual=True)
    require(trace == evidence["station"] and trace["send_accepted"] and len(trace["events"]) == 27
            and owner["fixture"] == info["archive"] and not trace["packet_received"], "STA1 chain")
    frame = read(trial/"vm-frame.json")
    expected = bytes.fromhex(read(verify(trace["events"][-1]["ref"]))["body"])[10:]
    raw = bytes.fromhex(frame["raw"])
    address = str(ipaddress.IPv4Interface(owner["network"]["host"]).ip+50)
    sta.station.check_packet(value, trace["boot"], raw, address, expected)
    require(raw in (trial/"lan.pcap").read_bytes() and frame["expected"] == expected.hex(), "STA1 frame")
    boot = uuid.UUID(trace["boot"]).bytes
    key = hmac.digest(verify(value["wifi_key"]).read_bytes(), b"SK02"+boot, "sha256")
    events = [json.loads(line) for line in verify(evidence["trace"]).read_bytes().splitlines()]
    decoder = classify.Replay(events, scale, permit_seconds=100, key=key)
    result = decoder.assess(seconds)
    require(decoder.ring.boot == boot and result == evidence["report"] and result["end"] == seconds
            and result["verdict"] == ("HEALTHY_12H" if scale == 60 else None)
            and result["elapsed_s"] >= seconds/scale and result["samples"] == 1+seconds//30
            and result["counts"] == dict(A=1, H=seconds//60+1, S=seconds//60+1, U=seconds//300+1, W=0),
            "authenticated schedule")
    log = verify(evidence["console"]).read_bytes()
    require(log.count(b"SOAK long ") == 1 and b"SOAK stopped reason=0 disarm=0" in log
            and b"SOAK return active=1 armed=0" in log, "guardian return")
    print(name, result["elapsed_s"], result["samples"], result["counts"], result["usb_rx"])
    return receipt


def package(name):
    folder = local(HOME, name)
    receipt = pin(folder/"carrier.json")
    data = read(verify(receipt))
    board = verify(data["build"]).parent
    require(local(HOME, board.name) == board and data["source"] == pin(HERE/"package_soak.py")
            and data["authority"] is False and not data["device_actions"], "carrier")
    for item in data["loader"]:
        verify(item)
    verify(data["isolation"])
    runtime = carrier.inputs(board)
    ap, network = carrier.inspect(folder, runtime)
    require(ap == data["ap"] and network == data["network"] and runtime == data["runtime_sources"]
            and data["member"] == carrier.member_receipt(ap), "carrier reconstruction")
    carrier.verify_evidence(ROOT, ap, read(verify(data["odin"])))
    return receipt, board, data


def seal(pkg, real, model, system, user):
    records = dict(realtime=replay(real, 1800, 1), model=replay(model, 43200, 60))
    guards = [guard_receipt(system, "standalone"), guard_receipt(user, "user")]
    receipt, board, data = package(pkg)
    donor = carrier.retained()
    identity = pin(IN/"station/lan_plan.json")
    lan = read(verify(identity))
    station = read(ROOT/registry.LISTENER_CATALOG)
    require(identity["sha256"] == donor["lan_identity"]["sha256"] and lan["plan"] == donor["lan_plan"]
            and donor["ap"]["sha256"] == station["ap"], "station LAN provenance")
    static = dict(authority=False, device_actions=0, lan_identity=identity, ap=data["ap"])
    proof = dict(static, schema="SK02", status="H0_ONLY", carrier=receipt, records=records, ram=guards,
                 source=pin(Path(__file__).resolve()), observer=[pin(ROOT/n) for n in registry.SOAK_SOURCES[1:]])
    folder = ROOT/registry.SOAK_BASE
    folder.mkdir(mode=0o700)
    qualification = publish(folder/"qualification.json", proof)
    value = dict(static, schema="s22plus-ram-soak-v1", variant="SK02", station=station["ap"],
                 after=read(ROOT/registry.SOAK_PRIOR_CATALOG)["ap"], duration=43200,
                 port=47649, control_port=48479, lan_plan=lan["plan"], qualification=qualification,
                 qemu=list(records.values()), **sta.config(board),
                 **{k:data[k] for k in ("member", "network", "odin", "runtime_sources")})
    ref = publish(folder/"delivery.json", value)
    print("AP", data["ap"]["sha256"], "seal", ref["sha256"])


if __name__ == "__main__":
    os.umask(0o077)
    require(len(sys.argv) == 6, "package, real VM, modeled VM, system and user RAM trials required")
    seal(*sys.argv[1:])
