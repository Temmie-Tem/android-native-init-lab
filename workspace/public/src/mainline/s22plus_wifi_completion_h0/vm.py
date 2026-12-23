"""S22+ Wi-Fi completion-recheck H0: ARM64 QEMU guest + vfio-user BCM4389 peer.

Host-only. Run from the repository root; every output stays under
workspace/private/analysis/s22plus-wifi-completion-20261217/. No device action.

    python3 workspace/public/src/mainline/s22plus_wifi_completion_h0/vm.py build
    python3 .../vm.py run TAG --driver stock|rebuilt|fixed [--stats] [--recheck-off] [--unbind] CASE...
"""
import argparse
import concurrent.futures
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import tempfile
import time

HERE = Path(__file__).resolve().parent
PRIVATE = Path.cwd() / "workspace/private"
WIFI = PRIVATE / "analysis/s22plus-wifi-20261129"
FOLLOW = WIFI / "followup"
PORT = FOLLOW / "station-pool-reserve/port"
PERF = PRIVATE / "outputs/s22plus-performance-h0-20261214"
KERNEL = PERF / "kernel"
IMAGE = KERNEL / "arch/arm64/boot/Image"
OUT = PRIVATE / "analysis/s22plus-wifi-completion-20261217"
QEMU = PRIVATE / "tools/qemu-arm64-10.2.1/root/usr"
STOCK = "2bdde2fb8c49e5d478006f0477d8b826ff9ae962d40239316d5ca0334945a335"
IMAGE_SHA = "3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c"
VERMAGIC = "7.2.11-g0q-ram-h0 SMP preempt mod_unload aarch64"
CASES = ["none", "index", "quick", "marker", "markerlate", "bell"]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(*args, **kw):
    return sp.run([str(a) for a in args], check=True, **kw)


def edit(source, needle, replacement):
    if source.count(needle) != 1:
        raise ValueError(needle)
    return source.replace(needle, replacement)


def kbuild(directory, *extra):
    run("make", "-s", "-C", KERNEL, f"M={directory}", "ARCH=arm64",
        "CROSS_COMPILE=aarch64-linux-gnu-", "-j6", *extra, "modules")


def extra_symbols():
    """The performance tree built only the Image. cfg80211, brcmutil and rfkill
    are the shipped donor-build modules (same 7.2.11 source and config apart
    from the command line and one unrelated module); take only their exports."""
    keep = ("net/wireless/cfg80211", "net/rfkill/rfkill",
            "drivers/net/wireless/broadcom/brcm80211/brcmutil/brcmutil")
    rows = [l for l in (WIFI / "donor-build/Module.symvers").read_text().splitlines()
            if l.split("\t")[2] in keep]
    out = OUT / "extra.symvers"
    out.write_text("\n".join(rows) + "\n")
    return out


def check_module(ko):
    info = run("file", ko, stdout=sp.PIPE, text=True).stdout
    if "ARM aarch64" not in info or "relocatable" not in info:
        raise RuntimeError(info)
    vermagic = run("modinfo", "-F", "vermagic", ko, stdout=sp.PIPE, text=True).stdout.strip()
    if vermagic != VERMAGIC:
        raise RuntimeError(f"vermagic {vermagic!r}")
    return vermagic


def driver_tree(name, patch):
    """Copy the shipped port sources (no build products) and optionally patch."""
    dst = OUT / f"build-{name}"
    if dst.exists():
        shutil.rmtree(dst)
    for src in PORT.rglob("*"):
        if src.is_file() and (src.suffix in (".c", ".h") or src.name == "Makefile") \
                and not src.name.endswith(".mod.c"):
            out = dst / src.relative_to(PORT)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, out)
    (dst / "include").mkdir(exist_ok=True)
    if patch:
        run("patch", "-p1", "--no-backup-if-mismatch", "-i", HERE / patch, cwd=dst)
    kbuild(dst / "brcmfmac", f"KBUILD_EXTRA_SYMBOLS={extra_symbols()}")
    ko = dst / "brcmfmac/brcmfmac.ko"
    return dict(path=str(ko), sha256=digest(ko), vermagic=check_module(ko))


def build():
    OUT.mkdir(exist_ok=True)
    if digest(PORT / "brcmfmac/brcmfmac.ko") != STOCK or digest(IMAGE) != IMAGE_SHA:
        raise ValueError("baseline changed")
    guest = OUT / "guest"
    guest.mkdir(exist_ok=True)
    shutil.copy(HERE / "burst.c", guest)
    (guest / "Makefile").write_text(
        f"obj-m := burst.o\nccflags-y += -I{PORT}/brcmfmac -I{PORT}/include\n")
    kbuild(guest)
    check_module(guest / "burst.ko")
    src = FOLLOW / "station-ring-sleep"
    lib = FOLLOW / "cold-pci"
    fixture = FOLLOW / "pcie-link-control/pci"
    peer = (src / "revision-peer.c").read_text()
    peer = edit(peer, "data_calls++;", "watch_index(c, bank+off, write); data_calls++;")
    peer = edit(peer, "if(poll(&fd,1,ms)", """if (next_event) {
            long rem = next_event - now_ms();
            if (rem <= 0) { fault_tick(c); continue; }
            if (ms < 0 || rem < ms) ms = rem;
        }
        if(poll(&fd,1,ms)""")
    peer = edit(peer, 'printf("WORD_PEER', 'fault_end(); printf("WORD_PEER')
    peer = edit(peer, "umask(0077);", "setvbuf(stdout, NULL, _IOLBF, 0); fault_init(); umask(0077);")
    (OUT / "peer.c").write_text(peer)
    shutil.copy(src / "revision-protocol.inc", OUT)
    shutil.copy(HERE / "fault.inc", OUT)
    net = (src / "revision-net.inc").read_text()
    net = edit(net, "static bool run_data", '#include "fault.inc"\nstatic bool run_data')
    # The burst is 802 EX1 frames to a non-peer address: complete, do not echo.
    net = edit(net, "if(!exchange(c,row+8,buffer+off,len-off))return false;",
               "if(be16(row+20)!=0x88b5)other++;")
    net = edit(net, "if(!transfer(c,get64(descriptors+3*16+8)",
               """if (marker_case() && !txframes && phase == FILL)
                put32(done+tx_size()-4, 0);
            if(!transfer(c,get64(descriptors+3*16+8)""")
    net = edit(net, "*signal=true;", "*signal = phase == RUN;")
    # Do not overrun the 1024-slot TX completion ring; resume on host read.
    net = edit(net, "while(fl->rd!=prod){", """while(fl->rd!=prod){
            if ((tx_out + 1) % 1024 == get16(tx_read)) { tx_backlog = 1; break; }""")
    net = edit(net, "if(!net_idx(c,1,fl->id,", """if (phase != RUN) { fill_check(); continue; }
        if(!net_idx(c,1,fl->id,""")
    (OUT / "revision-net.inc").write_text(net)
    run("cc", "-O2", "-Wall", "-Wno-unused", "-I", OUT, "-I", src, "-I", fixture,
        "-I", lib / "vendor-lib/include", OUT / "peer.c", "-L", lib, "-lvfio-user",
        f"-Wl,-rpath,{lib}", "-o", OUT / "peer")
    record = dict(stock=dict(path=str(PORT / "brcmfmac/brcmfmac.ko"), sha256=STOCK,
                             vermagic=check_module(PORT / "brcmfmac/brcmfmac.ko")),
                  rebuilt=driver_tree("rebuilt", None),
                  fixed=driver_tree("fixed", "completion-recheck.patch"),
                  burst=digest(guest / "burst.ko"), peer=digest(OUT / "peer"),
                  image=IMAGE_SHA, patch=digest(HERE / "completion-recheck.patch"))
    (OUT / "build.json").write_text(json.dumps(record, indent=1) + "\n")
    print(json.dumps(record, indent=1))


def pack(d, driver, param, unbind):
    root = d / "root"
    for sub in ("bin", "dev", "sys", "proc", "lib/firmware/brcm"):
        (root / sub).mkdir(parents=True)
    shutil.copy(WIFI / "vm-root/bin/busybox", root / "bin")
    for mod in ["net/rfkill/rfkill.ko", "net/wireless/cfg80211.ko",
                "drivers/net/wireless/broadcom/brcm80211/brcmutil/brcmutil.ko"]:
        shutil.copy(WIFI / "donor-build" / mod, root)
    shutil.copy(driver, root / "brcmfmac.ko")
    shutil.copy(PORT / "brcmfmac/wcc/brcmfmac-wcc.ko", root / "wcc.ko")
    shutil.copy(OUT / "guest/burst.ko", root)
    tree = FOLLOW / "debian-wifi/tree/usr"
    shutil.copy(tree / "sbin/iw", root)
    for name in ("libnl-genl-3.so.200", "libnl-3.so.200", "libc.so.6", "ld-linux-aarch64.so.1"):
        shutil.copy(tree / "lib/aarch64-linux-gnu" / name, root / "lib")
    shutil.copy(FOLLOW / "join-station/listen", root / "scan-listen")
    shutil.copy(FOLLOW / "join-station/connect-listen", root)
    for name, suffix in [("bcmdhd_sta.bin", "bin"), ("bcmdhd_clm.blob", "clm_blob"),
                         ("nvram.txt", "samsung,g0q.txt")]:
        shutil.copy(WIFI / name, root / f"lib/firmware/brcm/brcmfmac4389c1-pcie.{suffix}")
    init = (HERE / "init").read_text().replace("@PARAM@", param).replace("@SAMPLES@", "24")
    (root / "init").write_text(init.replace("@UNBIND@", "yes" if unbind else "no"))
    (root / "init").chmod(0o700)
    names = sorted(str(path.relative_to(root)) for path in root.rglob("*"))
    ram = run("cpio", "--quiet", "-o", "-H", "newc", cwd=root,
              input=("\n".join(names) + "\n").encode(), stdout=sp.PIPE).stdout
    (d / "ram.gz").write_bytes(gzip.compress(ram, 1))
    shutil.rmtree(root)


def boot(d, mode, case):
    with tempfile.TemporaryDirectory() as tmp, (d / "endpoint.log").open("wb") as log:
        sock = Path(tmp) / "peer"
        endpoint = dict(driver="vfio-user-pci", socket=dict(path=str(sock), type="unix"),
                        bus="rp", addr="0")
        env = dict(os.environ, WIFI_H0_SIGNAL="msi" if mode == "msi" else "pin",
                   WIFI_H0_CAUSE="normal" if mode == "msi" else "level")
        peer = sp.Popen([OUT / "peer", sock, case, WIFI / "bcmdhd_sta.bin",
                         FOLLOW / "nvram-framing/retail.frame", WIFI / "bcmdhd_clm.blob"],
                        env=env, cwd=d, stdout=log, stderr=sp.STDOUT)
        status = "ok"
        try:
            for _ in range(500):
                if sock.exists():
                    break
                if peer.poll() is not None:
                    raise RuntimeError("peer failed")
                time.sleep(.01)
            with (d / "serial").open("wb") as serial:
                try:
                    run(QEMU / "bin/qemu-system-aarch64", "-nodefaults", "-object",
                        "memory-backend-memfd,id=vmram,size=768M,share=on", "-machine",
                        "virt,gic-version=3,memory-backend=vmram", "-cpu", "cortex-a76",
                        "-m", "768M", "-smp", "2", "-display", "none", "-serial", "stdio",
                        "-monitor", "none", "-nic", "none", "-no-reboot", "-device",
                        "pcie-root-port,id=rp,bus=pcie.0,addr=1,chassis=1", "-device",
                        json.dumps(endpoint), "-kernel", IMAGE, "-initrd", d / "ram.gz",
                        "-dtb", FOLLOW / "probe-identity/target.dtb", stdout=serial,
                        stderr=sp.STDOUT, timeout=120,
                        env=dict(os.environ, LD_LIBRARY_PATH=str(QEMU / "lib/x86_64-linux-gnu")))
                except sp.TimeoutExpired:
                    status = "guest-timeout"
            try:
                peer.wait(4)
            except sp.TimeoutExpired:
                peer.terminate()
                peer.wait(4)
        finally:
            if peer.poll() is None:
                peer.kill()
                peer.wait()
    return status


def summarize(d):
    serial = (d / "serial").read_text(errors="replace")
    peer = (d / "endpoint.log").read_text(errors="replace")
    pick = lambda pat, text: [l for l in text.splitlines() if re.match(pat, l)]
    return dict(
        done="VM_DONE" in serial,
        fail=pick(r"FAIL ", serial),
        samples=pick(r"(S\d+|FINAL|BURST_START|IRQ_|STATS |UNBOUND|UNLOADED)", serial),
        peer=pick(r"(FILLED|FAULT|READ|PUBLISH|DRAIN|FAULT_END)", peer),
    )


def run_matrix(args):
    build_rec = json.loads((OUT / "build.json").read_text())
    driver = Path(build_rec[args.driver]["path"])
    if digest(driver) != build_rec[args.driver]["sha256"]:
        raise ValueError("driver changed since build")
    batch = OUT / args.tag
    batch.mkdir()
    params = ["completion_stats=1"] if args.stats else []
    if args.recheck_off or (args.driver == "fixed" and args.stats):
        params.append(f"completion_recheck={int(not args.recheck_off)}")
    param = " ".join(params)

    def one(pair):
        mode, case = pair
        d = batch / f"{mode}-{case}"
        d.mkdir()
        pack(d, driver, param, args.unbind)
        status = boot(d, mode, case)
        result = dict(mode=mode, case=case, driver=args.driver,
                      sha256=build_rec[args.driver]["sha256"], status=status,
                      stats=args.stats, unbind=args.unbind, recheck_off=args.recheck_off,
                      **summarize(d))
        (d / "result.json").write_text(json.dumps(result, indent=1) + "\n")
        print(f"{d.name} status={status} done={result['done']}", flush=True)
        return result

    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(one, [(m, c) for c in args.cases for m in ("msi", "intx")]))
    (batch / "matrix.json").write_text(json.dumps(results, indent=1) + "\n")


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    r = sub.add_parser("run")
    r.add_argument("tag")
    r.add_argument("cases", nargs="+", choices=CASES)
    r.add_argument("--driver", choices=["stock", "rebuilt", "fixed"], required=True)
    r.add_argument("--stats", action="store_true")
    r.add_argument("--unbind", action="store_true")
    r.add_argument("--recheck-off", action="store_true")
    r.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.cmd == "build":
        build()
        return
    if not re.fullmatch(r"[a-z0-9-]+", args.tag):
        parser.error("invalid tag")
    run_matrix(args)


if __name__ == "__main__":
    main()
