"""Offline early-ACM BV21 A/B build. No enrollment, controller or device I/O."""
import os
import shutil
import subprocess

from rdx import (HERE, INPUT, TREE, early, loader, observation, only, pin, publish,
                 read, render, require, sha, sk, delete_rdx)
import package_loader as pkg
from prepare import run
from s22plus_native_records_v3 import verify

OUT = sk.OUT/"rdx-pair"
SOURCE = sk.ROOT.parent/"android-native-init-lab/workspace/private/outputs/s22plus-bv2-early-fsa-board/sealed"
MAX = 128 << 20
# The page test of a released image: module and PID 1 include with its tick.
MODULE, LATE = "rdx_pages", ("late.inc", "rdx_tick")


def module():
    folder = OUT/"mod"
    folder.mkdir(exist_ok=True)
    shutil.copyfile(HERE/f"{MODULE}.c", folder/f"{MODULE}.c")
    (folder/"Makefile").write_text(f"obj-m := {MODULE}.o\n")
    require(sha(OUT/"kbuild/.config") == sha(INPUT/"kernel/.config"), "different ACM config")
    subprocess.run(["make", "-j4", "-C", OUT/"src", f"O={OUT}/kbuild", f"M={folder}",
                    "ARCH=arm64", "CROSS_COMPILE=aarch64-linux-gnu-", "modules"], check=True)
    path = folder/f"{MODULE}.ko"
    require("ARM aarch64" in subprocess.check_output(["file", path], text=True), "module ABI")
    return path.read_bytes()


def guest(dest, board, release):
    render(dest)
    require(all(sha(dest/k) == digest for k, digest in board["generated"].items()),
            "expected the original early ACM rendering")
    observation(dest)
    init = dest/"init.c"
    code = init.read_text()
    for anchor, note in [('    int console=open("/dev/console",O_RDWR|O_NOCTTY|O_CLOEXEC);', 'rdx-boot'),
                         ('    acm_note("guardian",1);', 'rdx-acm')]:
        code = only(code, anchor, f'    acm_note("{note}",{int(release)});\n' + anchor)
    # Lean receives ACM independently and does not itself request M. Keep
    # addresses and the full snapshot on the authenticated endpoint only.
    radio = dest/"radio_wire.inc"
    radio.write_text(only(radio.read_text(), "    dt_collect();", """    dt_collect();
    if (dt_length) {
        const char *total=strstr(dt_snapshot,"MemTotal:");
        const char *available=strstr(dt_snapshot,"MemAvailable:");
        int n;
        if (total && sscanf(total,"MemTotal: %d",&n)==1) acm_note("mem-total-kib",n);
        if (available && sscanf(available,"MemAvailable: %d",&n)==1) acm_note("mem-available-kib",n);
    }"""))
    if release:
        include, call = LATE
        shutil.copyfile(HERE/include, dest/include)
        main = "int main(int argc,char **argv)"
        code = only(code, main, f'#include "{include}"\n' + main)
        tick = "        pid_t p=waitpid(child_pid,&status,WNOHANG);"
        code = only(code, tick, f"        {call}();\n" + tick)
    init.write_text(code)
    early.compile_init(dest, 1800)


def package(dest, out):
    # Stop at the deterministic BOOT-only packager. No seal or catalog.
    private = sk.ROOT/"workspace/private"
    original = private/"outputs/s22plus_magisk_root_boot_only/boot.img"
    profile = read(sk.SRC/"device-action/profiles/s22plus_fyg8.json")
    tool = private/"tools/magisk-v30.7/magiskboot"
    lz4 = OUT/"tools/lz4"
    require(sha(original) == profile["final_health"]["boot_sha256"] and
            sha(tool) == pkg.carrier.MAGISKBOOT_SHA256 and sha(lz4) == pkg.LZ4_SHA256, "envelope inputs")
    work = dest/"pack"
    work.mkdir()
    shutil.copyfile(original, work/"base.img")
    run([tool, "unpack", "-h", "base.img"], work/"unpack.log", cwd=work)
    raw = dest/"loader/source/uniLoader"
    shutil.copyfile(raw, work/"kernel")
    run([tool, "repack", "base.img", out/"boot.img"], work/"repack.log", cwd=work)
    before, after = original.read_bytes(), (out/"boot.img").read_bytes()
    old, new = map(pkg.boot.parse_boot_v4, (before, after))
    require(len(before) == len(after) == 96 << 20 and new.kernel == raw.read_bytes()
            and before[:8]+before[12:4096] == after[:8]+after[12:4096]
            and old.ramdisk == new.ramdisk and old.signature == new.signature
            and pkg.trailer(before, old) == pkg.trailer(after, new), "BOOT readback")
    info = pkg.packager.package(boot_path=out/"boot.img", lz4_path=lz4, output_dir=work, audit_dir=work)
    shutil.move(work/info["paths"]["ap_tar_md5"], out/"AP.tar.md5")
    (out/"boot.img").chmod(0o600)
    return dict(name="boot.img.lz4", **info["boot_img_lz4"])


def build(label, release=None):
    release = label == "B" if release is None else release
    dest = OUT/label
    require(sha(SOURCE/"delivery.json") == "de62bca04db72530bc3b40c8d9f354d675a8a0a1c5eff1adc0146ec57d6dc648"
            and sha(SOURCE/"board.json") == "b088921ff9b4703f8e7c285b6c4a805e2ed54450e99c1b8758f90862976a7a7c",
            "FYG8 early ACM donor")
    old, board = read(SOURCE/"delivery.json"), read(SOURCE/"board.json")
    guest(dest, board, release)
    out = dest/"delivery"
    out.mkdir()
    tree = out/"dtb"
    if release:
        delete_rdx(tree)
    else:
        shutil.copyfile(TREE, tree)
    archive = verify(old["runtime_sources"]["initramfs"], maximum=MAX)
    require(sha(archive) == board["archive"] and sha(TREE) == board["dtb"], "donor drift")
    ram = sk.unpack(archive.read_bytes())
    for k, path in (("identity/binding","binding"), ("wifi.key","wifi.key")):
        (out/path).write_bytes(os.urandom(32))
        ram[k] = ((out/path).read_bytes(), *ram[k][1:])
    ram["init"] = ((dest/"init").read_bytes(), *ram["init"][1:])
    if release:
        require(f"{MODULE}.ko" not in ram, "duplicate module")
        ram[f"{MODULE}.ko"] = (module(), 0o100400, 0, 0, 0)
    require("identity/client.key" not in ram, "host key in guest")
    for name, ref in old["credentials"].items():
        shutil.copyfile(verify(ref), out/name)
        if name != "client.key":
            require(ram["identity/"+name][0] == (out/name).read_bytes(), "station TLS mismatch")
    shutil.copyfile(verify(old["lan_identity"]), out/"lan_identity.json")
    archive = out/"initramfs"
    archive.write_bytes(sk.archive(ram))
    require(sk.unpack(archive.read_bytes()) == ram, "archive mismatch")
    loader(dest, archive, tree, release=release)
    member = package(dest, out)
    for name in ("init", "transport"):
        (out/name).write_bytes(ram[name][0])
    shutil.copyfile(INPUT/"kernel/kernel", out/"kernel")
    runtime = {name:pin(out/name, maximum=MAX) for name in old["runtime_sources"]}
    value = dict(schema=old["schema"], variant="BV21", duration=1800, acm=True,
                 study="DT-RDX-30M-"+label, authority=False, device_actions=0,
                 member=member, ap=pin(out/"AP.tar.md5", maximum=MAX),
                 boot=pin(out/"boot.img", maximum=MAX), runtime_sources=runtime,
                 credentials={name:pin(out/name) for name in old["credentials"]},
                 lan_identity=pin(out/"lan_identity.json"), binding=pin(out/"binding"),
                 wifi_key=pin(out/"wifi.key"),
                 **{k:old[k] for k in ("network","lan_plan","port","control_port")})
    print(label, early.acm.layout.final_ap(value))
    print(label, publish(out/"delivery.json", value)["sha256"])


if __name__ == "__main__":
    os.umask(0o077)
    for variant in ("A", "B"):
        build(variant)
