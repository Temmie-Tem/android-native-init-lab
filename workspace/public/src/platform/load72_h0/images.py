"""Unregistered FYG8 early ACM overlays. Only local copies of retained renders."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"base_v2"))
import build_l0 as base
from build_l1 import ROOT, SRC, SK, compile_arm, only, sha, sk, read, require, publish
from s22plus_native_records_v3 import verify

HOME = ROOT/"workspace/private/outputs/bv2-load72"
INPUT = HOME/"inputs"
EARLY = "s22plus-bv2-early-fsa-board"
SOURCES = {
    "board02": "b088921ff9b4703f8e7c285b6c4a805e2ed54450e99c1b8758f90862976a7a7c",
    "rt02": "cd7c033cdd8c8b7878e0827f1d8fbaf690fca3923122e55e66f049ccdda8f792",
}
DELIVERY = "de62bca04db72530bc3b40c8d9f354d675a8a0a1c5eff1adc0146ec57d6dc648"
PROFILES = {"load": ("BV2-LOAD-30M", 1800), "slab": ("BV2-SLAB-72H", 259200)}
POWER = "pc-power/pc_service_power.ko"


def edit(root, name, *pairs):
    path = root/name
    text = path.read_text()
    for a, b in pairs:
        text = only(text, a, b)
    path.write_text(text)


def inputs():
    require(sha(INPUT/"delivery.json") == DELIVERY, "early delivery")
    old = read(INPUT/"delivery.json")
    for k in ("kernel", "dtb"):
        require(sha(INPUT/k) == old["runtime_sources"][k]["sha256"], k)
    return old


def deadlines(root, seconds):
    # Keep the original 820 s startup alarm, promotion and 20 s finish
    # margin. The long timers are absolute BOOTTIME from boot.
    cutoff = str((seconds+149)*1000)
    owner = str((seconds+160)*1000)
    edit(root, "board_live.inc", ("now<1949000", "now<"+cutoff),
         ("now>=1949000", "now>="+cutoff), ("step>=8700", "step>=SOAK_DURATION/5+60"))
    edit(root, "radio_wire.inc", ("now_ms()<1949000", "now_ms()<"+cutoff))
    edit(root, "watchdog.inc", ("now<1960000ULL", "now<"+owner+"ULL"))
    edit(root, "init.c", ("until=1960000", "until="+owner))
    edit(root, "ram_guard.h", ("epoch+2020*NS_S", f"epoch+{seconds+220}*NS_S"))
    edit(root, "guardian_prefix.inc", ("2020000ULL", f"{seconds+220}000ULL"),
         ("2025000ULL", f"{seconds+225}000ULL"))


def overlay(root, load):
    for name in ("study.inc", "evidence.inc"):
        shutil.copyfile(HERE/name, root/name)
    edit(root, "board_live.inc", ("static void gauge(void)", '#include "study.inc"\nstatic void gauge(void)'))
    if load:
        edit(root, "board_guard.inc", ("    _Atomic int observing;", """    _Atomic int observing;
    _Atomic unsigned workers, work[2], busy[2], worker_gap, load_done;
    _Atomic uint64_t load_deadline;"""))
        edit(root, "board_live.inc",
             ("    int fd=arm_watchdog(&m);", """    pid_t load=fork();
    if (!load) { helper(parent); run_load(); _exit(98); }
    if (load<0) return 69;
    int fd=arm_watchdog(&m);"""),
             ("battery<45000 && peak>0 && peak<70000", "battery<42000 && peak>0 && peak<65000"),
             ("life->last_cpu=last=now;", """life->last_cpu=last=now;
        if (!load_current(load)) break;"""),
             ("if (result || !life->armed", "if (result || !life->load_done || !life->armed"))
    else:
        edit(root, "board_live.inc",
             ("    int fd=arm_watchdog(&m);", """    int diag[2];
    if (socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,diag)) return 69;
    pid_t sampler=fork();
    if (!sampler) {
        if (prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent ||
            dup2(diag[1],3)<0 || close_range(4,UINT_MAX,0)) _exit(98);
        run_slab(3);
        _exit(0);
    }
    close(diag[1]);
    if (sampler<0) return 69;
    int fd=arm_watchdog(&m);"""),
             ("            life->head=row.seq;", """            life->head=row.seq;
            if ((row.seq-1)%120==0 &&
                send(diag[0],&row,sizeof row,MSG_DONTWAIT|MSG_NOSIGNAL)!=sizeof row)
                acm_note("slab-missing",row.seq);"""))


def meter():
    from mainline.s22plus_soak_h0 import completion
    tree = HOME/"kbuild"
    module = tree/"meter"
    module.mkdir()
    for name, digest in base.battery.METER.items():
        data = base.build.checked(base.DONOR/"inputs/long/meter"/name, digest)
        if name.endswith(".c"):
            text = base.battery.module_source(data.decode(), only)
            data = only(text, "#define SAMPLE_COUNT 11\n#define LAST_SAMPLE_MS 410000",
                        "#define SAMPLE_COUNT 8641\n#define LAST_SAMPLE_MS 259350000").encode()
        (module/name).write_bytes(data)
    require(sha(tree/"kernel/.config") == read(INPUT/"board02/build-sk02.json")["config"],
            "ACM configuration")
    completion.KERNEL = tree
    return completion.module(module, tree/"kernel")


def construct(root, mode, vm, smoke=False):
    study, seconds = PROFILES[mode]
    if smoke:
        require(vm and mode == "load", "only short virtual load")
        seconds = 300
    name = "rt02" if vm else "board02"
    src = INPUT/name
    require(sha(src/"build-sk02.json") == SOURCES[name], "render drift")
    donor = read(src/"build-sk02.json")
    require(donor["vm"] is vm and donor["kernel"] == sha(INPUT/"kernel") and
            donor["dtb"] == sha(INPUT/"dtb") and donor["archive"] == sha(src/"init.cpio.gz")
            and donor["wire"] == "BV21" and donor["duration"] == 1800, "wrong donor")
    root.mkdir(mode=0o700)
    for k, digest in donor["generated"].items():
        require(sha(src/k) == digest, "source drift "+k)
        shutil.copyfile(src/k, root/k)
    require(sha(src/"transport") == donor["transport"], "transport")
    shutil.copyfile(src/"transport", root/"transport")
    deadlines(root, seconds)
    overlay(root, mode == "load")
    flags = ["-DLOAD_STUDY"] if mode == "load" else []
    if vm:
        shutil.copytree(src/"keys", root/"keys")
        flags.extend(["-DSTATION_VM","-DBACKUP_VM","-DCANARY_H0_VM"])
        if mode == "slab":
            from accelerated import model
            model(root)
    compile_arm(root, "init", ["-static", "-ffunction-sections", "-fdata-sections",
        "-Wl,--gc-sections", "-Wno-unused-function", "-Wno-misleading-indentation",
        "-I", SRC/"native-init", "-I", SK, "-I", SRC/"mainline/s22plus_soak_h0",
        f"-DSOAK_DURATION={seconds}", *flags, root/"init.c", root/"meter.c"])
    ram = sk.unpack((src/"init.cpio.gz").read_bytes())
    original = ram.copy()
    def replace(k, data):
        ram[k] = (data, *ram[k][1:])
    if vm:
        require(all(ram[k][0] == (root/"keys"/v).read_bytes() for k,v in sk.MEMBERS.items()),
                "VM credentials")
    else:
        old = inputs()
        require(old["runtime_sources"]["initramfs"]["sha256"] == donor["archive"], "donor binding")
        binding = hashlib.sha256(study.encode()+bytes.fromhex(donor["archive"])).digest()
        replace("identity/binding", binding)
        (root/"binding").write_bytes(binding)
    pc = re.search(r'APT_HOST_IP "([^"]+)"', (root/"peer_constants.h").read_text())[1]
    rule = f'        oifname "wlan0" ip daddr {pc} udp dport '
    nft = ram["l1.nft"][0].decode()
    require(rule+"48479" in nft, "wrong witness")
    replace("l1.nft", only(nft, rule+"48479",
        f'        oifname "wlan0" ip daddr {pc} tcp dport 18080 ct state new counter accept\n'+rule+"48479").encode())
    if mode == "slab":
        replace(POWER, (HOME/"kbuild/meter/pc_service_power.ko").read_bytes())
    replace("init", (root/"init").read_bytes())
    allowed = {"init","l1.nft"} | (set() if vm else {"identity/binding"}) | ({POWER} if mode=="slab" else set())
    require({k for k in ram if ram[k]!=original[k]} == allowed, "ramdisk delta")
    blob = sk.archive(ram)
    require(sk.unpack(blob) == ram, "newc round-trip")
    (root/"init.cpio.gz").write_bytes(blob)
    publish(root/"build.json", dict(vm=vm, study=study, duration=seconds, archive=base.build.sha(blob),
            init=sha(root/"init"), kernel=donor["kernel"], donor=SOURCES[name], changed=sorted(allowed)))


if __name__ == "__main__":
    os.umask(0o077)
    os.environ["TMPDIR"] = str(HOME)
    if sys.argv[1:] == ["meter"]:
        meter()
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("mode", choices=PROFILES)
        parser.add_argument("name")
        parser.add_argument("--vm", action="store_true")
        parser.add_argument("--smoke", action="store_true")
        args = parser.parse_args()
        require(Path(args.name).name == args.name and args.name not in ("", ".", ".."), "basename")
        construct(HOME/args.name, args.mode, args.vm, args.smoke)
