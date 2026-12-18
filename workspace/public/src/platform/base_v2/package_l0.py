"""Package the short board with the retained offline loader/boot-v4 harnesses."""
import os
from pathlib import Path
import shutil
import struct
import sys

import build_l0 as lab
from build_l0 import HOME, PRIVATE, OUT, ROOT, SRC, KERNEL, DTB, sk, sha, read, require, publish, pin
from s22plus_native_records_v3 import verify

TOOLS = OUT/"s22plus-mainline-loader-h0-20261028-1"
sys.path.insert(0, str(TOOLS/"python-deps"))
import package_soak as pkg


def prepare_l1(dest, runtime):
    """Reuse the pinned FYG8 layout only. Derive new Image geometry from its header."""
    original = sk.IN/"station/prepared/prepared.json"
    require(sha(original) == "4fa98676e02f8d616a3ff694669d80ec42828dc42f015241128604813de76bb8",
            "FYG8 layout provenance")
    layout = read(original)
    image = verify(runtime["kernel"], maximum=pkg.LIMIT)
    tree = image.parents[3]
    fdt = pin(OUT/"s22plus-abl-dt-d0-20261027-1/live.fdt")
    require(fdt["sha256"] == layout["live_fdt"]["sha256"] and
            runtime["dtb"]["sha256"] == layout["dtb_sha256"], "L1 DT identity")
    header = image.read_bytes()[:64]
    offset, size, flags = struct.unpack_from("<QQQ", header, 8)
    require(header[56:60] == b"ARM\x64" and offset == 0 and size >= image.stat().st_size
            and flags == 10, "L1 Image geometry")
    work, case = dest/"prepared", dest/"loader-input"
    work.mkdir()
    case.mkdir()
    setup = {k: layout[k] for k in ("candidate_reservations", "memory_banks", "dtb_sha256")}
    config = pin(tree/".config")
    identity = publish(work/"prepared.json", dict(setup, retained_layout=pin(original),
                       kernel_build=str(tree), live_fdt=fdt, config_sha256=config["sha256"]))
    publish(work/"session-result.json", dict(status="H0_BASE_V2_L1", image=str(image),
            config_sha256=config["sha256"], device_actions=0, file_size=image.stat().st_size,
            text_offset=offset, runtime_size=size, flags=flags, sha256=runtime["kernel"]["sha256"],
            command=dict(prepared_sha256=identity["sha256"], script=pin(lab.HERE/"build_l1_kernel.sh"))))
    publish(case/"result.json", dict(vm=False, dtb=runtime["dtb"], initrd_address=pkg.build_loader.INITRD,
            kernel_release=(tree/"include/config/kernel.release").read_text().strip(),
            initramfs=runtime["initramfs"], inputs=[config, runtime["init"], runtime["transport"]]))
    return work, case


def inputs(board, integrated=False):
    info = read(board/"build-sk02.json")
    kernel = KERNEL
    if integrated:
        import build_l1 as l1
        l1.bind()
        kernel = l1.IMAGE
    require((info.get("layer") == "L1") == integrated and info["vm"] is False and info["wire"]=="BV21" and
            info["credentials"]=="INERT_BOARD" and info["duration"] == lab.SECONDS and
            info["kernel"] == sha(kernel) and info["dtb"] == sha(DTB) and
            info["init"] == sha(board/"init") and info["archive"] == sha(board/"init.cpio.gz"),
            "L0 board profile")
    for ref in info["sources"]:
        verify(ref)
    if integrated:
        donor = verify(info["donor"])
        name, digest = l1.DONORS["board"]
        require(donor == HOME/name/"board/build-sk02.json" and sha(donor) == digest and
                info["config"] == sha(kernel.parents[3]/".config"), "L1 donor and config")
        archive = donor.parent/"init.cpio.gz"
        require(sha(archive) == read(donor)["archive"], "L1 base archive")
        ram = sk.unpack(archive.read_bytes())
        l1.add_service(ram, board, False)
    else:
        ram = sk.assemble(board, False)
        lab.overlay(ram, False, board)
    require(sk.archive(ram) == (board/"init.cpio.gz").read_bytes(), "L0 reconstruction")
    carrier = lab.DONOR/"pkg-run2/carrier.json"
    require(sha(carrier)=="e65fe5bdab081cd000e1186c015a32cab946a8e7ffd741f4d6af622f3a72b02b",
            "SK02 run 2 carrier")
    runtime = dict(kernel=pkg.big(kernel), dtb=pkg.big(DTB), initramfs=pkg.big(board/"init.cpio.gz"),
                   init=pkg.big(board/"init"), transport=pkg.big(board/"transport"))
    old = read(carrier)["runtime_sources"]
    changed = {"init","initramfs","kernel"} if integrated else {"init","initramfs"}
    require({k for k in runtime if runtime[k]["sha256"]!=old[k]["sha256"]}==changed,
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


def package(folder, stage, integrated=False):
    board = folder/"board"
    dest = folder/"carrier"
    if integrated and folder.parent == HOME/"activation":
        from bv2_12h import runtime as duration_runtime
        runtime = duration_runtime(folder)
    else:
        runtime = inputs(board, integrated)
    pkg.OUT, pkg.IN = OUT, sk.IN
    if stage == "loader":
        dest.mkdir(mode=0o700)
        prep, case = (prepare_l1 if integrated else pkg.prepare)(dest, runtime)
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
    integrated = sys.argv[2].startswith("integrated-kernel/")
    root = HOME/"integrated-kernel" if integrated else HOME
    folder=HOME/sys.argv[2]
    require(folder.parent==root and folder.resolve()==folder,"direct private directory only")
    package(folder,sys.argv[1],integrated)
