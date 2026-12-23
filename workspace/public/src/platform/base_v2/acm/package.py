"""Inert H0 carrier. Use the retained loader and audit the final embedded ELF layout."""
import os
from pathlib import Path
import struct

if not __package__:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from acm.board import (BOARD, DONOR, DTB, HERE, IMAGE, KERNEL, OUT, donor, gadget,
                   archive, kernel, layout, pin, publish, read, require, sha)
import package_l0 as base
from package_l0 import pkg, verify


def inputs():
    donor()
    result = read(BOARD/"result.json")
    require(result["kernel"] == kernel() and result["credentials"] == "INERT_BOARD"
            and verify(result["init"]) == BOARD/"init", "board identity")
    for item in result["sources"] + result["generated"]:
        verify(item)
    require((BOARD/"board.inc").read_text() == gadget((DONOR/"board.inc").read_text()),
            "unexpected gadget")
    raw = (BOARD/"init.cpio.gz").read_bytes()
    require(sha(BOARD/"init.cpio.gz") == result["archive"] and archive() == raw,
            "board reconstruction")
    return dict(kernel=pkg.big(IMAGE), dtb=pkg.big(DTB), initramfs=pkg.big(BOARD/"init.cpio.gz"),
                init=pkg.big(BOARD/"init"), transport=pkg.big(DONOR/"transport"))


def prepare(dest, runtime):
    # prepare_l1 records the L1 build script. Bind this image's producer instead.
    original = base.lab.DONOR/"inputs/station/prepared/prepared.json"
    require(sha(original) == "4fa98676e02f8d616a3ff694669d80ec42828dc42f015241128604813de76bb8",
            "FYG8 layout")
    layout = read(original)
    fdt = pin(base.OUT/"s22plus-abl-dt-d0-20261027-1/live.fdt")
    require(fdt["sha256"] == layout["live_fdt"]["sha256"] and
            runtime["dtb"]["sha256"] == layout["dtb_sha256"], "FYG8 DT")
    header = IMAGE.read_bytes()[:64]
    offset, size, flags = struct.unpack_from("<QQQ", header, 8)
    require(header[56:60] == b"ARM\x64" and offset == 0 and size >= IMAGE.stat().st_size
            and flags == 10, "Image geometry")
    work, case = dest/"prepared", dest/"loader-input"
    work.mkdir()
    case.mkdir()
    setup = {k: layout[k] for k in ("candidate_reservations", "memory_banks", "dtb_sha256")}
    config = pin(KERNEL/".config")
    identity = publish(work/"prepared.json", dict(setup, retained_layout=pin(original),
                       kernel_build=str(KERNEL), live_fdt=fdt, config_sha256=config["sha256"]))
    publish(work/"session-result.json", dict(status="H0_BASE_V2_ACM", image=str(IMAGE),
            config_sha256=config["sha256"], device_actions=0, file_size=IMAGE.stat().st_size,
            text_offset=offset, runtime_size=size, flags=flags, sha256=runtime["kernel"]["sha256"],
            command=dict(prepared_sha256=identity["sha256"], script=pin(HERE/"build.sh"))))
    publish(case/"result.json", dict(vm=False, dtb=runtime["dtb"], initrd_address=pkg.build_loader.INITRD,
            kernel_release=(KERNEL/"include/config/kernel.release").read_text().strip(),
            initramfs=runtime["initramfs"], inputs=[config, runtime["init"], runtime["transport"]]))
    return work, case


def package():
    dest = OUT/"carrier-r167"
    require(dest.resolve() == dest, "private output")
    runtime = inputs()
    dest.mkdir()
    prep, case = prepare(dest, runtime)
    pkg.build_loader.build(base.OUT/"s22plus-mainline-canary-h0-20261027-1",
                           prep, case, dest/"loader", kernel_label="session")
    pkg.qualify_loader.qualify(dest/"loader", dest/"loader-tests")
    private = base.mirror(dest)
    pkg.loader_entry_vm.ROOT = dest
    gdb = base.TOOLS/"gdb-deps/root/usr/bin/gdb-multiarch"
    require(sha(gdb) == "450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039", "GDB")
    pkg.loader_entry_vm.qualify(dest/"loader", gdb, private/"entry-tests")
    finish(dest, private, runtime)


def finish(dest, private, runtime):
    pkg.package_loader.ROOT = dest
    pkg.package_loader.package(dest/"loader", dest/"loader-tests", private/"entry-tests", private/"package")
    packed = read(private/"package/result.json")["copies"][0]
    blob = pkg.usb_identity.unpack_boot(verify(packed["ap"], maximum=pkg.LIMIT).read_bytes())["kernel"]
    for key in ("kernel", "dtb", "initramfs"):
        require(blob.count(verify(runtime[key], maximum=pkg.LIMIT).read_bytes()) == 1, "embedded " + key)
    proof = dict(runtime_sources=runtime, ap=packed["ap"], boot=packed["boot"])
    report = layout.final_ap(proof)
    require(report == dict(read(BOARD/"result.json")["layout"], archive=runtime["initramfs"]["sha256"]),
            "embedded layout mismatch")
    print(report)
    publish(dest/"carrier.json", dict(**proof, layout=report,
            authority=False, device_actions=0, source=pin(HERE/"package.py"), build=pin(BOARD/"result.json"),
            evidence=[pin(p/"result.json") for p in (dest/"loader", dest/"loader-tests",
                                                       private/"entry-tests", private/"package")]))


if __name__ == "__main__":
    os.umask(0o077)
    os.environ.update(GIT_OPTIONAL_LOCKS="0", DEBUGINFOD_URLS="")
    package()
