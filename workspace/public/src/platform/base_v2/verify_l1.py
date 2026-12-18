"""Collect the recheck-only L0 delta and the integrated BV21/L1 H0 evidence."""
import hmac
import os
from pathlib import Path
import sys
import uuid

import verify_l0 as audit
import build_l0 as base
import build_l1 as l1
import host_tail
import l1_vm
import panel_refusal
from build_l0 import HERE, require, sha, read, pin, publish
from s22plus_native_records_v3 import verify


def usb_tails(proof, folder, retained=False):
    raw = verify(proof["trace"]).read_bytes()
    vm = verify(proof["source"]).parent
    require(read(vm/"build-sk02.json")["credentials"] == "PUBLIC_VM", "VM fixtures only")
    boot = uuid.UUID(proof["station"]["boot"]).bytes
    key = hmac.digest((vm/"keys/wifi.key").read_bytes(), b"SK02"+boot, "sha256")
    with base.battery.observer():
        if retained:
            # Reconstruct in a new directory. Never alter the older receipt.
            evidence = {}
            decoder = host_tail.Replay(raw, key, evidence.__setitem__)
            require(decoder.assess(base.SECONDS) == proof["report"] and decoder.ring.boot == boot,
                    "L0 trace replay")
            folder.mkdir(mode=0o700)
            for name, value in evidence.items():
                publish(folder/name, value)
        return host_tail.check_tail(folder, raw, key)


def wifi_delta():
    old = base.HOME/"telemetry-board01/manifest.json"
    require(sha(old) == "a70c0ac1903d19f34d0e6d34fc209fe3ecd717efc7121d8f47205ddc1694e8ff",
            "telemetry reference")
    previous = read(old)
    folder = base.HOME/l1.DONORS["board"][0]
    board = audit.check_build(folder,"board")
    require(board["sha256"] == l1.DONORS["board"][1], "L0 build")
    original = verify(previous["board"]).parent/"init.cpio.gz"
    require(sha(original) == read(verify(previous["board"]))["archive"], "L0 baseline")
    ram = base.sk.unpack(original.read_bytes())
    base.replace_wifi(ram)
    require(base.sk.archive(ram) == (folder/"board/init.cpio.gz").read_bytes(), "other L0 delta")
    record = audit.check_package(folder, board)
    proof = read(verify(previous["qualification"]))
    require(proof["source"] == previous["vm"], "VM identity")
    tails = usb_tails(proof, folder/"retained-vm-tail", retained=True)
    return publish(folder/"manifest.json", dict(layer="L0", authority=False, device_actions=0,
        previous=pin(old), board=board, carrier=pin(folder/"carrier/carrier.json"),
        boot=record["boot"], ap=record["ap"], only_changed_member=base.WIFI_MEMBER,
        before=base.SHIPPED, after=pin(base.WIFI), members=len(ram), retained_vm=previous["qualification"],
        usb_tails=tails, source=pin(Path(__file__)), observer=pin(HERE/"host_tail.py")))


def fixture(folder, mode, source):
    receipt = folder/("refusal.json" if mode=="refusal" else "result.json")
    info = read(receipt)
    require(info["source"] == source and not info["authority"] and not info["device_actions"],
            "wrong case source")
    log = verify(info["console"]).read_bytes()
    if mode == "refusal":
        negative = read(verify(info["fixture"]))
        require(info["result"] == "UNPROMOTED_ARMED_RETURN" and
                negative["negative"] == "error-packet2" and
                negative["archive"] == sha(folder/"vm/init.cpio.gz"), "wrong refusal")
        panel_refusal.verify_stop(log)
    else:
        require(info["kernel"] == sha(l1.IMAGE) and info["archive"] == sha(folder/"init.cpio.gz")
                and info["mode"] == mode, "wrong kernel, archive or mode")
        text = log.decode(errors="replace").replace("\r\n","\n")
        if mode == "network":
            require("L1 network PASS\n" in text and l1_vm.check_time(text) == info["result"],
                    "network or time case")
        else:
            checked = l1_vm.check_fault(mode, text, info["times"])
            boots = [s.split()[-1] for s in text.splitlines() if s.startswith("L1 boot ")]
            require(info["result"] == dict(checked, previous_boot=boots[0], next_boot=boots[1],
                    panic_reason=l1_vm.REASONS[mode], reason_source="QEMU_PL011", usb_tail=None),
                    "fault attribution")
    return pin(receipt)


def integrated(trial):
    l1.bind()
    root = l1.HOME
    board, vm = root/"board01", root/"vm02"
    result = audit.collect(board, vm, trial, l1.IMAGE)
    proof = read(verify(result["qualification"]))
    log = verify(proof["console"]).read_bytes()
    require(log.count(b"L1 nft rc=0") == 1 and log.index(b"L1 nft rc=0") < log.index(b"SOAK VM listening")
            and proof["report"]["renew"] == 1 and log.count(b"L1 NTP unavailable") == 5,
            "filter, renewal or silent time peer")
    result["usb_tails"] = usb_tails(proof, vm/trial)
    result["cases"] = {mode:fixture(root/name, mode, result["vm"]) for mode, name in
                       dict(network="net02", direct="direct01", soft="soft01",
                            hard="hard01", refusal="refusal01").items()}
    result["layer"] = "L0+L1"
    result["l0"] = pin(base.HOME/"recheck-board01/manifest.json")
    require(read(verify(result["l0"]))["board"] == read(verify(result["board"]))["donor"],
            "wrong L0 board")
    paths = [root/n for n in ("kernel.sha256", "modules.sha256", "inputs.sha256",
                               "module-inputs.sha256", "recheck.patch", "config.diff")]
    paths += [HERE/n for n in ("l1_vm.py", "l1_vm_init.sh", "l1_vm_net.c", "l1_vm_fault.c",
                               "panel_refusal.py", "host_tail.py", "verify_l1.py")]
    result["inputs"].update({str(p):sha(p) for p in paths})
    return publish(board/"manifest.json", result)


if __name__ == "__main__":
    os.umask(0o077)
    base.configure()
    require(len(sys.argv)==2, "wifi or integrated VM trial name")
    name = sys.argv[1]
    print((wifi_delta() if name == "wifi" else integrated(name))["sha256"])
