"""FYG8 base v2, offline SK02 integration. No live controller or enrollment."""
import json
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
SK = HERE.parent / "soak12h"
sys.path.insert(0, str(SK))
import build_board as sk
import battery
import h0_identity
from build_board import SRC, ROOT, build, require, only, sha, publish, read, pin

CANARY = SRC / "mainline/s22plus_canary_h0"
sys.path.insert(0, str(CANARY))
from prepare import run
sys.path.remove(str(CANARY))  # station_vm imports the session vm module by basename.
from mainline.s22plus_root_handoff_h0 import panel_off

HOME = sk.OUT / "s22plus-base-v2-h0-20261218"
PRIVATE = ROOT.parent / "android-native-init-lab/workspace/private"
OUT = PRIVATE / "outputs"
DONOR = OUT / sk.HOME.name
R4 = OUT / build.R4.relative_to(sk.OUT)
KERNEL = OUT / build.PERF_KERNEL.relative_to(sk.OUT)
DTB = OUT / build.DTB.relative_to(sk.OUT)
WIFI = PRIVATE/"analysis/s22plus-wifi-completion-20261217/build-fixed/brcmfmac/brcmfmac.ko"
WIFI_MEMBER = "network/modules/brcmfmac.ko"
SHIPPED = "2bdde2fb8c49e5d478006f0477d8b826ff9ae962d40239316d5ca0334945a335"
RECHECK = "a5528bd739c618d1fa70c095b95cfe83b5ffd54c4daf1b106dd82acefe35b63a"
SECONDS = 300
BUILD_IDS = {
    "board": "8397459d2c8404e974015eccde63dffa1d4ca764eabc73a0ba882272c592567e",
    "vm": "7a48e9e1a2a6d076108b318141e520c165929ad803bef668bbb00c2313fc2714",
}


def configure():
    require(ROOT.name == "android-native-init-lab-basev2" and HOME.resolve() == HOME,
            "isolated base-v2 worktree required")
    HOME.mkdir(mode=0o700, exist_ok=True)
    check_inputs(HOME)


def check_inputs(scratch):
    os.environ.update(TMPDIR=str(scratch), GIT_OPTIONAL_LOCKS="0")
    sk.IN = DONOR / "inputs"
    build.PERF_KERNEL, build.DTB = KERNEL, DTB
    require(sha(KERNEL) == build.PERF_SHA and
            sha(DTB) == "2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19",
            "performance kernel or SMP DTB changed")
    for name, digest in sk.PINS.items():
        require(sha(sk.IN/name) == digest, "SK02 donor changed " + name)


def specialize(folder):
    # Keep the reviewed SK02 tree intact. Quote-includes select these local
    # copies first. Shorten the two timerfds and their matching reset guards.
    for name in ("board_guard.inc", "board_live.inc", "radio_wire.inc", "ram_guard.h"):
        shutil.copyfile(SK/name, folder/name)
    for path in (HERE/"panel_gate.inc", build.HERE/"panel.inc"):
        shutil.copyfile(path, folder/path.name)
    changes = {
        "ram_guard.h": [("../../mainline/s22plus_soak_h0/guard.h", "guard.h"),
                        ("epoch+820*NS_S, epoch+43420*NS_S", "epoch+180*NS_S, epoch+520*NS_S")],
        "guardian_prefix.inc": [("820000ULL", "180000ULL"), ("43420000ULL", "520000ULL"),
                                ("43425000ULL", "525000ULL")],
        "init.c": [("until=43360000", "until=460000")],
        "watchdog.inc": [("now<43360000ULL", "now<460000ULL")],
        "radio_wire.inc": [("now_ms()<43349000", "now_ms()<449000")],
        "board_live.inc": [
            ("now<43349000", "now<449000"), ("now>=43349000", "now>=449000"),
            ('#include "watchdog.inc"', '#include "watchdog.inc"\n#include "panel_gate.inc"'),
            ("if (!select_long_timer()", "if (!base_panel() || !within_limits(&m,NULL) || !select_long_timer()"),
        ],
    }
    for name, edits in changes.items():
        path = folder/name
        text = path.read_text()
        for old, new in edits:
            text = only(text, old, new)
        path.write_text(text)


def replace_wifi(ram):
    shipped, *metadata = ram[WIFI_MEMBER]
    require(build.sha(shipped) == SHIPPED, "unexpected station module")
    ram[WIFI_MEMBER] = (build.checked(WIFI, RECHECK), *metadata)


def overlay(ram, virtual, folder=None):
    require(not {build.PANEL_MODULE, "model-panel-result"}.intersection(ram), "duplicate panel")
    if virtual:
        cases = json.loads(build.checked(R4/"kernel-result.json",
            "27531551aa38307511f5f474ba88773f1389826eb2dfe145ce7dfc63a7305ee5"))
        data = cases["raw_lines"]["live-drain"].encode()
        require(panel_off.decode(data, 1)["status"] == "OFF_SEQUENCE_COMPLETED", "panel model")
        name = "model-panel-result"
    else:
        h0_identity.scrub_board(ram)
        replace_wifi(ram)
        module = "pc-power/pc_service_power.ko"
        ram[module] = ((folder/"meter/pc_service_power.ko").read_bytes(), *ram[module][1:])
        name = build.PANEL_MODULE
        data = build.checked(R4/"module"/name, build.PANEL_SHA)
    ram[name] = (data, 0o100400, 0, 0, 0)


def check_delta(ram, previous):
    # Credentials never come from the consumed run. All other SK02
    # members including the radio, executable relay and modules stay exact.
    changed = {k for k in ram.keys() | previous.keys() if ram.get(k) != previous.get(k)}
    require(changed == {"init", "hostkey", *sk.MEMBERS}, "unexpected guest delta")
    require(all(ram[k][1:] == previous[k][1:] for k in changed), "guest metadata drift")


def construct(folder, virtual, reuse=None):
    kind = "vm" if virtual else "board"
    ref = DONOR/(kind+"-run2")
    receipt = ref/"build-sk02.json"
    require(sha(receipt) == BUILD_IDS[kind], "SK02 build receipt")
    info = read(receipt)
    for item in info["sources"]:
        require(sha(ROOT / Path(item["path"]).relative_to(PRIVATE.parents[1])) == item["sha256"],
                "changed SK02 source")
    require(sha(ref/"init.cpio.gz") == info["archive"], "reference archive")
    folder.mkdir(mode=0o700)
    sk.render(folder, virtual)
    for p in folder.iterdir():
        require(sha(p) == sha(ref/p.name), "render drift " + p.name)
    specialize(folder)
    battery.specialize(folder, sk)
    if not virtual:
        battery.module(folder, sk)
    if reuse and virtual:
        # Same public VM fixtures for the repeat. No key import API.
        require(reuse==folder.parent/"vm", "unexpected VM fixture source")
        shutil.copytree(reuse/"keys", folder/"keys")
    else:
        h0_identity.fixtures(folder/"keys", virtual)
    # SK02 static compile recipe through the canary H0 command harness.
    flags = ["-DSTATION_VM","-DBACKUP_VM","-DCANARY_H0_VM"] if virtual else []
    cmd = ["aarch64-linux-gnu-gcc","-std=gnu11","-O2","-static","-s","-ffunction-sections",
           "-fdata-sections","-Wl,--gc-sections","-Wall","-Werror","-Wno-unused-function",
           "-Wno-misleading-indentation","-I",SRC/"native-init","-I",folder,"-I",SK,
           "-I",SRC/"mainline/s22plus_soak_h0",f"-DSOAK_DURATION={SECONDS}",*flags,
           folder/"init.c",folder/"meter.c","-o",folder/"init"]
    run(cmd, folder/"compile.log", env=dict(PATH="/usr/bin:/bin",TMPDIR=str(folder)))
    run(["file",folder/"init"],folder/"file.log")
    require("ARM aarch64" in (folder/"file.log").read_text(), "ABI")
    ram = sk.assemble(folder, virtual)
    check_delta(ram, sk.unpack((ref/"init.cpio.gz").read_bytes()))
    overlay(ram, virtual, folder)
    raw = sk.archive(ram)
    require(sk.unpack(raw) == ram, "archive round trip")
    (folder/"init.cpio.gz").write_bytes(raw)
    sources = [Path(__file__), HERE/"panel_gate.inc", build.HERE/"panel.inc", Path(build.__file__),
               SRC/"native-init/s22plus_fyg8_max77705_result_parser.inc.c",
               *(ROOT/Path(x["path"]).relative_to(PRIVATE.parents[1]) for x in info["sources"])]
    sources.extend(HERE/n for n in ("battery.inc","battery.py","h0_identity.py"))
    if not virtual:
        sources.append(WIFI)
        sources.extend(sk.IN/"long/meter"/name for name in battery.METER)
        sources.extend(folder/"meter"/name for name in battery.METER)
        sources.extend([SRC/"mainline/s22plus_soak_h0/completion.py",
                        KERNEL.parents[3]/"Module.symvers"])
    result = dict(vm=virtual, wire="BV21", credentials="PUBLIC_VM" if virtual else "INERT_BOARD",
                  duration=SECONDS, authority=False, device_actions=0,
                  donor=pin(receipt), command=list(map(str,cmd)), kernel=sha(KERNEL), dtb=sha(DTB),
                  archive=build.sha(raw), init=sha(folder/"init"), transport=sha(folder/"transport"),
                  sources=[pin(p) for p in sources], files={k:build.sha(v[0]) for k,v in ram.items()},
                  generated={p.name:sha(p) for p in folder.iterdir() if p.suffix in (".c",".inc",".h")})
    publish(folder/"build-sk02.json", result)
    print(kind,result["archive"],flush=True)
    return result


def qualify(src):
    import station_soak_vm as vm
    vm.HOME = src.parent
    vm.sta.vm.QROOT = PRIVATE/"tools/qemu-arm64-10.2.1/root"
    vm.sta.vm.QEMU = vm.sta.vm.QROOT/"usr/bin/qemu-system-aarch64"
    with battery.observer():
        vm.run(src)


if __name__ == "__main__":
    os.umask(0o077)
    configure()
    require(len(sys.argv)==3 and sys.argv[1] in BUILD_IDS, "vm|board NEW_DIRECTORY")
    dest = HOME/sys.argv[2]
    require(dest.parent == HOME and dest.resolve()==dest, "direct private directory only")
    dest.mkdir(mode=0o700)
    kind = sys.argv[1]
    src = dest/kind
    first = construct(src, kind=="vm")
    repeat = construct(dest/"repeat", kind=="vm", src)
    require(first["archive"]==repeat["archive"], "rebuild mismatch")
    if kind=="vm":
        qualify(src)
