"""Replay each early-console trial against both independent byte streams."""
import os
import re
import sys
from pathlib import Path

from build_early import HERE, OUT, acm, pin, publish, read, require, sha
from s22plus_early_station_v1 import early_receipt
from s22plus_native_records_v3 import verify

BOUND = "VM bound usb0=down"
OBSERVE = "VM observer usb0=down"
CHALLENGE = "VM challenge usb0=down"
REQUEST = "VM guardian Download request"
RETURN = "VM return usb0=down"


def ordered(data, tokens):
    require(all(data.count(t) == 1 for t in tokens), "missing or duplicate evidence")
    indices = [data.index(t) for t in tokens]
    require(indices == sorted(indices), "wrong order")


def events(mode, lines, data):
    require(mode in ("normal", "deny", "missing"), "unknown fixture")
    require("ACM failure" not in lines and "malformed end" not in lines and
            b"Kernel panic" not in data, "unexpected failure")
    # RX comes only from the read-only ttyACM relay, after the virtio write.
    stages = [BOUND, "ACM open", "RX kernel", "VM COM_USB", "VM receipt ", OBSERVE]
    notes = [b"Booting Linux on physical CPU", b"BV2 pid=1 guardian=1\n", b" observer=1\n"]
    if mode == "missing":
        require("L1 nft" not in lines and CHALLENGE not in lines and
                len(re.findall(rb"BV2 pid=[2-9]\d* exec-errno=2\n|BV2 pid=1\d+ exec-errno=2\n", data)) == 1,
                "missing interpreter witness")
        notes.append(b" exec-errno=2\n")
        stages.append("RX exec-errno=2\n")
    else:
        require(b"exec-errno" not in data, "unexpected exec failure")
        stages += ["L1 nft rc=0", CHALLENGE]
    if mode == "normal":
        stages += ["BV21 route accepted", "VM allowed usb0=down", "VM configured usb0=up",
                   "SOAK VM listening", "SOAK wire ready", "BASE_V2 panel DONE 4/4",
                   "SOAK long ", "SOAK stopped reason=0 disarm=0", "SOAK observer 0\n",
                   "SOAK return active=1 armed=0 rows=11 ", REQUEST]
        # Unlike the board, virtual WLAN need not wait for BOOTTIME +32 s.
        ordered(data, [b" observer=1\n", b"BV2 pid=1 guardian-observer=1\n", b"BV2 pid=1 service=1\n"])
        notes += [b" usb-peer=1\n", b"BV2 pid=1 service=1\n"]
    else:
        require(not any(t in lines for t in ("route accepted", "VM allowed", "usb0=up",
                "SOAK VM listening", "SOAK wire ready", "SOAK long ", "panel DONE"))
                and b"usb-peer=" not in data and b" service=" not in data, "premature service")
        if mode == "deny":
            stages.append("SOAK observer 8\n")
        stages += ["SOAK return active=0 armed=0 rows=0 ", REQUEST, RETURN]
    ordered(lines, stages)
    ordered(data, notes)


def check(folder):
    require(folder.parent == OUT and folder.resolve() == folder, "trial directory")
    source = folder/"build-sk02.json"
    info = read(source)
    mode = info["mode"]
    require(info["vm"] and not info["authority"] and info["device_actions"] == 0 and
            info["kernel"] == sha(acm.IMAGE) and info["archive"] == sha(folder/"init.cpio.gz"),
            "VM identity")
    for ref in [info["donor"], *info["sources"]]:
        verify(ref)
    evidence = {}
    console = folder/"console.log"
    if mode == "normal":
        result, = folder.glob("trial-*/verified.json")
        v = read(result)
        console = verify(v["console"])
        require(verify(v["source"]) == source and console == result.parent/"console.log"
                and verify(v["trace"]) == result.parent/"trace.jsonl" and v["vm"]
                and v["station"]["send_accepted"] and len(v["station"]["events"]) == 27
                and v["report"]["samples"] == 11 and v["report"]["end"] == 300
                and v["shutdown"]["kicks"] >= v["report"]["kicks"], "parity")
        evidence["parity"] = pin(result)
    lines = console.read_text()
    data = (folder/"acm.log").read_bytes()
    events(mode, lines, data)
    raw, = re.findall(r"^VM receipt ([0-9a-f]{1664})$", lines, re.M)
    packet = bytes.fromhex(raw)
    receipt = early_receipt(packet)
    require(receipt["writes"] == 1 and receipt["fsa_mask"] == 7, "mux receipt")
    if mode == "normal":
        require(v["station"]["early_mux"] == receipt, "signed mux summary changed")
        for marker in (b" fsa-mask=7", b" mux-decision=3", b" old-veto=1"):
            require(marker in data, "missing diagnostic snapshot")
    publish(folder/"result.json", dict(mode=mode, authority=False, device_actions=0,
            source=pin(source), checker=pin(HERE/"check.py"), acm=pin(folder/"acm.log"),
            console=pin(console), write_ms=int.from_bytes(packet[48:52],"little"), early_mux=receipt, **evidence))
    print(mode, "PASS", len(data), "ACM bytes")


if __name__ == "__main__":
    os.umask(0o077)
    check(OUT/sys.argv[1])
