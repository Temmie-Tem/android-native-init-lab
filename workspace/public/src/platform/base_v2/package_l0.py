"""Package the short board with the retained offline loader/boot-v4 harnesses."""
import os
from pathlib import Path
import shutil
import sys

import build_l0 as lab
from build_l0 import HOME, PRIVATE, OUT, ROOT, SRC, KERNEL, DTB, sk, sha, read, require, publish, pin
from s22plus_native_records_v3 import verify

TOOLS = OUT/"s22plus-mainline-loader-h0-20261028-1"
sys.path.insert(0, str(TOOLS/"python-deps"))
import package_soak as pkg


def inputs(board):
    info = read(board/"build-sk02.json")
    require(info["vm"] is False and info["wire"]=="BV21" and
            info["credentials"]=="INERT_BOARD" and info["duration"] == lab.SECONDS and
            info["kernel"] == sha(KERNEL) and info["dtb"] == sha(DTB) and
            info["init"] == sha(board/"init") and info["archive"] == sha(board/"init.cpio.gz"),
            "L0 board profile")
    for ref in info["sources"]:
        verify(ref)
    ram = sk.assemble(board, False)
    lab.overlay(ram, False, board)
    require(sk.archive(ram) == (board/"init.cpio.gz").read_bytes(), "L0 reconstruction")
    carrier = lab.DONOR/"pkg-run2/carrier.json"
    require(sha(carrier)=="e65fe5bdab081cd000e1186c015a32cab946a8e7ffd741f4d6af622f3a72b02b",
            "SK02 run 2 carrier")
    runtime = dict(kernel=pkg.big(KERNEL), dtb=pkg.big(DTB), initramfs=pkg.big(board/"init.cpio.gz"),
                   init=pkg.big(board/"init"), transport=pkg.big(board/"transport"))
    old = read(carrier)["runtime_sources"]
    require({k for k in runtime if runtime[k]["sha256"]!=old[k]["sha256"]}=={"init","initramfs"},
            "station binding")
    return runtime


def mirror(root):
    # The unchanged harness resolves tools and its private output beneath
    # one root. Mirror just its read inputs locally, never link output trees.
    private = root/"workspace/private"
    qemu = Path("tools/qemu-arm64-10.2.1/root")
    shutil.copytree(PRIVATE/qemu, private/qemu, symlinks=True)
    for path in ("tools/magisk-v30.7/magiskboot", "tools/lz4/root/usr/bin/lz4",
                 "outputs/s22plus_magisk_root_boot_only/boot.img"):
        (private/path).parent.mkdir(parents=True)
        shutil.copy2(PRIVATE/path, private/path)
    profile = Path("workspace/public/src/device-action/profiles/s22plus_fyg8.json")
    (root/profile).parent.mkdir(parents=True)
    shutil.copyfile(ROOT/profile, root/profile)
    return private


def package(folder, stage):
    board = folder/"board"
    dest = folder/"carrier"
    runtime = inputs(board)
    pkg.OUT, pkg.IN = OUT, sk.IN
    if stage == "loader":
        dest.mkdir(mode=0o700)
        prep, case = pkg.prepare(dest, runtime)
        pkg.build_loader.build(OUT/"s22plus-mainline-canary-h0-20261027-1",
                               prep, case, dest/"loader", kernel_label="session")
        pkg.qualify_loader.qualify(dest/"loader", dest/"loader-tests")
        return
    gdb = TOOLS/"gdb-deps/root/usr/bin/gdb-multiarch"
    require(sha(gdb)=="450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039","entry helper")
    private = mirror(dest)
    pkg.loader_entry_vm.ROOT = pkg.package_loader.ROOT = dest
    pkg.loader_entry_vm.qualify(dest/"loader",gdb,private/"entry-tests")
    pkg.package_loader.package(dest/"loader",dest/"loader-tests",private/"entry-tests",private/"package")
    packed = read(private/"package/result.json")
    ap = packed["copies"][0]["ap"]
    boot = packed["copies"][0]["boot"]
    blob = pkg.usb_identity.unpack_boot(verify(ap,maximum=pkg.LIMIT).read_bytes())["kernel"]
    for key in ("kernel","dtb","initramfs"):
        require(blob.count(verify(runtime[key],maximum=pkg.LIMIT).read_bytes())==1, "embedded "+key)
    publish(dest/"carrier.json",dict(runtime=runtime, ap=ap, boot=boot, authority=False,
            device_actions=0, source=pin(Path(__file__)), build=pin(board/"build-sk02.json"),
            evidence=[pin(p/"result.json") for p in (dest/"loader",dest/"loader-tests",
                                                       private/"entry-tests",private/"package")]))


if __name__=="__main__":
    os.umask(0o077)
    lab.configure()
    require(len(sys.argv)==3 and sys.argv[1] in ("loader","package"),"loader|package BOARD_DIRECTORY")
    folder=HOME/sys.argv[2]
    require(folder.parent==HOME and folder.resolve()==folder,"direct private directory only")
    package(folder,sys.argv[1])
