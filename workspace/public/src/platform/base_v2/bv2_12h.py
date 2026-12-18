"""Offline BV2-12H duration build. No provisioning, enrollment or device API."""
import os
from pathlib import Path
import shutil
import sys

import build_l0 as base
import build_l1 as l1
import station_soak_vm  # Resolve the station VM before the loader adds another vm.py.
import package_l0 as carrier
from build_l0 import HERE, SRC, SK, build, only, pin, publish, read, require, sha, sk
from s22plus_native_records_v3 import verify

HOME = base.HOME/"activation"
REFERENCE = l1.HOME/"board01/manifest.json"
REFERENCE_SHA = "43dd972f998efbe969085e5fab5f9c73b4351a4c19ea66a64910a385443bfb9a"
DURATION = 43200
POWER = "pc-power/pc_service_power.ko"
# Match the SK02 owner limits. Keep the BV21 cadence and tighter feed stops.
EDITS = {
    "ram_guard.h": [("epoch+180*NS_S, epoch+520*NS_S", "epoch+820*NS_S, epoch+43420*NS_S"),
                    ("now - w->battery_ms < 65000", "now - w->battery_ms < 35000")],
    "guardian_prefix.inc": [("180000ULL","820000ULL"), ("520000ULL","43420000ULL"),
                            ("525000ULL","43425000ULL"), ("now-stamp < 90000","now-stamp < 35000")],
    "board_guard.inc": [("t>=w.battery_ms+90000","t>=w.battery_ms+35000")],
    "init.c": [("until=460000","until=43360000")],
    "watchdog.inc": [("now<460000ULL","now<43360000ULL")],
    "radio_wire.inc": [("now_ms()<449000","now_ms()<43349000")],
    "board_live.inc": [("now<449000","now<43349000"), ("now>=449000","now>=43349000")],
}


def donor(virtual):
    require(sha(REFERENCE)==REFERENCE_SHA, "different L0+L1 manifest")
    m = read(REFERENCE)
    for name in ("boot", "ap"):
        verify(m[name], maximum=carrier.pkg.LIMIT)
    receipt = m["vm" if virtual else "board"]
    path = verify(receipt)
    info = read(path)
    require(info["vm"] is virtual and info["duration"]==300 and info["wire"]=="BV21"
            and info["credentials"]==("PUBLIC_VM" if virtual else "INERT_BOARD")
            and info["kernel"]==sha(l1.IMAGE) and info["dtb"]==sha(base.DTB)
            and info["archive"]==sha(path.parent/"init.cpio.gz"), "wrong donor")
    for item in info["sources"]:
        verify(item)
    return path.parent, info


def meter(folder):
    from mainline.s22plus_soak_h0 import completion
    dest = folder/"meter"
    dest.mkdir()
    for name, expected in base.battery.METER.items():
        raw = build.checked(sk.IN/"long/meter"/name, expected)
        if name.endswith(".c"):
            text = base.battery.module_source(raw.decode(), only)
            raw = only(text, "#define SAMPLE_COUNT 11\n#define LAST_SAMPLE_MS 410000",
                       f"#define SAMPLE_COUNT {DURATION//30+1}\n#define LAST_SAMPLE_MS 43350000").encode()
        (dest/name).write_bytes(raw)
    # External module only, using the retained kernel build harness and a
    # local copy of generated headers. Never regenerate the donor tree.
    kernel = folder/"headers"
    for name in ("include","scripts","arch/arm64/include"):
        shutil.copytree(l1.HOME/"kernel"/name, kernel/name, symlinks=True)
    for name in (".config","Module.symvers"):
        shutil.copyfile(l1.HOME/"kernel"/name, kernel/name)
    completion.KERNEL = base.KERNEL.parents[4]
    return completion.module(dest, kernel)


def check_delta(old, new, virtual):
    expected = {"init"} if virtual else {"init", POWER}
    require(list(old)==list(new) and {k for k in old if old[k]!=new[k]}==expected and
            all(old[k][1:]==new[k][1:] for k in expected), "unexpected BV2-12H member change")
    if not virtual:
        require(build.sha(new[base.WIFI_MEMBER][0])==base.RECHECK and
                build.sha(new[build.PANEL_MODULE][0])==build.PANEL_SHA and
                new["hostkey"][0]==base.h0_identity.SENTINEL, "wrong radio, panel or credentials")


def construct(folder, virtual):
    src, old = donor(virtual)
    folder.mkdir(mode=0o700)
    for name, digest in old["generated"].items():
        require(sha(src/name)==digest, "changed guest input")
        text = (src/name).read_text()
        for before, after in EDITS.get(name, ()):
            text = only(text,before,after)
        (folder/name).write_text(text)
    require(EDITS.keys() <= old["generated"].keys(), "missing guest source")
    shutil.copyfile(src/"transport", folder/"transport")
    require(sha(folder/"transport")==old["transport"], "relay drift")
    ram = sk.unpack((src/"init.cpio.gz").read_bytes())
    previous = ram.copy()
    if virtual:
        shutil.copytree(src/"keys",folder/"keys")  # Pinned public H0 vectors only.
    else:
        ram[POWER] = (meter(folder).read_bytes(), *ram[POWER][1:])
    duration = base.SECONDS if virtual else DURATION
    flags = ["-DSTATION_VM","-DBACKUP_VM","-DCANARY_H0_VM"] if virtual else []
    cmd = l1.compile_arm(folder, "init", ["-static","-ffunction-sections","-fdata-sections",
        "-Wl,--gc-sections","-Wno-unused-function","-Wno-misleading-indentation",
        "-I",SRC/"native-init","-I",SK,"-I",SRC/"mainline/s22plus_soak_h0",
        f"-DSOAK_DURATION={duration}",*flags,folder/"init.c",folder/"meter.c"])
    ram["init"] = ((folder/"init").read_bytes(), *ram["init"][1:])
    check_delta(previous, ram, virtual)
    blob = sk.archive(ram)
    require(sk.unpack(blob)==ram, "newc roundtrip")
    (folder/"init.cpio.gz").write_bytes(blob)
    sources = [HERE/n for n in ("bv2_12h.py","build_l0.py","build_l1.py","battery.py","panel_gate.inc")]
    if not virtual:
        sources += [folder/"meter"/n for n in base.battery.METER]
    return dict(layer="BV2-12H", reference=pin(REFERENCE), donor=pin(src/"build-sk02.json"),
                vm=virtual, authority=False, device_actions=0, duration=duration,
                credentials=old["credentials"], wire="BV21", command=cmd, kernel=sha(l1.IMAGE),
                config=old["config"], dtb=old["dtb"], transport=old["transport"],
                generated={k:sha(folder/k) for k in old["generated"]}, sources=[pin(p) for p in sources],
                init=sha(folder/"init"), files={k:build.sha(v[0]) for k,v in ram.items()},
                archive=build.sha(blob))


def runtime(folder):
    board = folder/"board"
    info = read(board/"build-sk02.json")
    src, old = donor(False)
    require(info["duration"]==DURATION and info["vm"] is False and
            info["credentials"]=="INERT_BOARD" and info["authority"] is False and
            info["reference"]==pin(REFERENCE) and info["donor"]==pin(src/"build-sk02.json")
            and info["kernel"]==sha(l1.IMAGE) and info["dtb"]==sha(base.DTB), "wrong H0 build")
    for item in info["sources"]:
        verify(item)
    for name,digest in info["generated"].items():
        require(sha(board/name)==digest,"changed rendered source")
    ram = sk.unpack((board/"init.cpio.gz").read_bytes())
    check_delta(sk.unpack((src/"init.cpio.gz").read_bytes()), ram, False)
    require(info["files"]=={k:build.sha(v[0]) for k,v in ram.items()} and
            info["files"]["init"]==sha(board/"init")==info["init"] and
            info["files"][POWER]==sha(board/"meter/pc_service_power.ko") and
            info["archive"]==sha(board/"init.cpio.gz")==sha(folder/"repeat/init.cpio.gz") and
            info["transport"]==old["transport"]==sha(board/"transport"),"duration rebuild drift")
    big = carrier.pkg.big
    return dict(kernel=big(l1.IMAGE),dtb=big(base.DTB),initramfs=big(board/"init.cpio.gz"),
                init=big(board/"init"),transport=big(board/"transport"))


if __name__ == "__main__":
    os.umask(0o077)
    base.configure()
    l1.bind()
    require(len(sys.argv)==3 and sys.argv[1] in ("board","vm","loader","package"),"MODE DIRECTORY")
    mode,name = sys.argv[1:]
    dest = HOME/name
    require(dest.parent==HOME and dest.resolve()==dest,"direct private folder")
    if mode in ("board","vm"):
        dest.mkdir(mode=0o700)
        info = construct(dest/mode,mode=="vm")
        again = construct(dest/"repeat",mode=="vm")
        require(again["archive"]==info["archive"],"non-reproducible archive")
        print(publish(dest/mode/"build-sk02.json",info)["sha256"],flush=True)
        if mode=="vm":
            import host_tail
            with host_tail.capture():
                base.qualify(dest/mode)
    else:
        carrier.package(dest,mode,integrated=True)
