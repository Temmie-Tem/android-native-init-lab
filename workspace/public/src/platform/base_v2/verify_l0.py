"""Offline replay and private SHA-256 inventory for one board and one VM."""
import os
import json
import hmac
import uuid
from pathlib import Path
import sys

import build_l0 as lab
from build_l0 import HOME, OUT, SRC, KERNEL, DTB, SK, HERE, build, sk, require, sha, read, pin, publish
import station_soak_vm
import package_l0 as carrier
import seal_soak
from s22plus_native_records_v3 import verify


def panel_order(log):
    stages = [b"SESSION_PANEL bytes=", b"BASE_V2 panel DONE 4/4", b"SOAK long ",
              b"SOAK stopped reason=0 disarm=0", b"SOAK return active=1 armed=0 rows=11 "]
    require(all(log.count(s)==1 for s in stages) and
            [log.index(s) for s in stages]==sorted(log.index(s) for s in stages),
            "panel, guardian or shutdown order")


def check_build(folder, kind, kernel=KERNEL):
    src = folder/kind
    info = read(src/"build-sk02.json")
    for ref in info["sources"]+[info["donor"]]:
        verify(ref)
    for name, digest in info["generated"].items():
        require(sha(src/name)==digest,"changed generated source")
    require(info["vm"] is (kind=="vm") and info["duration"]==lab.SECONDS and
            info["wire"]=="BV21" and info["credentials"]==("PUBLIC_VM" if kind=="vm" else "INERT_BOARD") and
            info["kernel"]==sha(kernel) and info["dtb"]==sha(DTB) and
            info["archive"]==sha(src/"init.cpio.gz")==sha(folder/"repeat/init.cpio.gz") and
            info["init"]==sha(src/"init")==sha(folder/"repeat/init"),"build or repeat")
    ram = sk.unpack((src/"init.cpio.gz").read_bytes())
    require(info["files"]=={k:build.sha(v[0]) for k,v in ram.items()} and
            info["files"]["init"]==info["init"],"member hashes")
    if kind=="board":
        name="pc_service_power.ko"
        require(info["files"]["pc-power/"+name]==sha(src/"meter"/name)==sha(folder/"repeat/meter"/name),
                "changed power module")
    return pin(src/"build-sk02.json")


def battery_rows(rows):
    require(len(rows)==lab.SECONDS//30+1, "telemetry coverage")
    readings=[]
    for i,r in enumerate(rows):
        require(r["seq"]==i+1 and (i==0 or 25000<=r["gauge_ms"]-rows[i-1]["gauge_ms"]<=35000),
                "missing or repeated acquisition")
        readings.append(dict(seq=r["seq"], sample_ms=r["boot"], gauge_ms=r["gauge_ms"],
                             voltage_uv=r["voltage_uv"], current_ua=r["current"], soc_pct=r["soc"],
                             battery_mc=r["battery"], charger_detail=r["charger_detail"],
                             charger_status=r["charger_status"]))
    return readings


def replay(vm_dir, trial, model):
    seal_soak.HOME = vm_dir
    with lab.battery.observer():
        evidence = seal_soak.replay(trial,lab.SECONDS,1)
        proof = read(verify(evidence))
        require(proof["source"]==model, "different VM")
        panel_order(verify(proof["console"]).read_bytes())
        boot=uuid.UUID(proof["station"]["boot"]).bytes
        key=hmac.digest((vm_dir/"vm/keys/wifi.key").read_bytes(),b"SK02"+boot,"sha256")
        events=[json.loads(line) for line in verify(proof["trace"]).read_bytes().splitlines()]
        decoder=seal_soak.classify.Replay(events,1,key=key,permit_seconds=100)
        require(decoder.assess(lab.SECONDS)==proof["report"] and decoder.ring.boot==boot,"replay mismatch")
        return evidence, proof, battery_rows(decoder.ring.rows)


def check_package(board_dir, board, integrated=False):
    package = board_dir/"carrier/carrier.json"
    record = read(package)
    require(record["build"]==board and record["runtime"]==carrier.inputs(board_dir/"board", integrated),
            "carrier inputs")
    for ref in record["evidence"]+[record["source"],record["ap"],record["boot"]]:
        verify(ref, maximum=128<<20)
    return record


def collect(board_dir, vm_dir, trial, kernel=KERNEL):
    board = check_build(board_dir,"board",kernel)
    model = check_build(vm_dir,"vm",kernel)
    package = board_dir/"carrier/carrier.json"
    record = check_package(board_dir, board, kernel != KERNEL)
    evidence, proof, readings = replay(vm_dir,trial,model)
    loader = board_dir/"carrier/loader"
    paths = [kernel, DTB, kernel.parents[3]/".config", kernel.parents[3]/"include/config/kernel.release",
             lab.R4/"module"/build.PANEL_MODULE,lab.R4/"kernel-result.json",loader/"command.json",
             lab.DONOR/"pkg-run2/carrier.json",OUT/"s22plus-abl-dt-d0-20261027-1/live.fdt",
             OUT/"s22plus_magisk_root_boot_only/boot.img",carrier.TOOLS/"gdb-deps/root/usr/bin/gdb-multiarch",
             lab.PRIVATE/"tools/qemu-arm64-10.2.1/root/usr/bin/qemu-system-aarch64",
             lab.PRIVATE/"tools/magisk-v30.7/magiskboot",lab.PRIVATE/"tools/lz4/root/usr/bin/lz4",
             build.HERE/"vm.py",sk.CTRL/"early/station_vm.py",sk.CTRL/"early/build_station.py",
             sk.CTRL/"lan/baseline.py", SRC/"scripts/revalidation/s22plus_early_station_v1.py",
             SRC/"mainline/s22plus_root_handoff_h0/panel_off.py",
             sk.IN/"long/meter/pc_service_power.ko",
             Path("/usr/bin/aarch64-linux-gnu-gcc"),lab.CANARY/"uniloader-g0q-entry.patch",
             *(sk.IN/k for k in sk.PINS), *(HERE/name for name in ("build_l0.py","battery.py","battery.inc","h0_identity.py",
                                      "package_l0.py","verify_l0.py","panel_gate.inc")),
             *(SK/n for n in ("station_soak_vm.py","probe.py","classify.py","seal_soak.py","package_soak.py")),
             *(lab.CANARY/n for n in ("build_loader.py","prepare.py","qualify_loader.py","loader_entry_vm.py",
                                       "package_loader.py","sources.json")),
             *(sk.IN/d/n for d in ("station","vm") for n in
               ("board.inc","phase_peer.h","peer_constants.h","transport")),
             *(sk.IN/"station/prepared"/n for n in ("prepared.json","session-result.json"))]
    return dict(target="SM-S906N/g0q/S906NKSS7FYG8", authority=False, device_actions=0,
                board=board, vm=model, qualification=evidence, carrier=pin(package),
                wire="BV21", battery_source="ARM64_VM_FIXTURE", battery_samples=readings,
                credentials=dict(board="INERT_BOARD",vm="PUBLIC_VM"),
                boot=record["boot"], ap=record["ap"], report=proof["report"],
                inputs={str(p):sha(p) for p in paths})


if __name__=="__main__":
    os.umask(0o077)
    lab.configure()
    require(len(sys.argv)==4, "BOARD_DIRECTORY VM_DIRECTORY TRIAL")
    a,b = (HOME/n for n in sys.argv[1:3])
    require(all(p.parent==HOME and p.resolve()==p for p in (a,b)), "direct private directories")
    result = collect(a,b,sys.argv[3])
    print(publish(a/"manifest.json",result)["sha256"])
