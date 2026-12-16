"""Build the offline LINK_02 carrier from its retained ARM64 qualification.

The partial result is neither a delivery nor parser evidence. No device tools.
"""
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/"link")]
import qualify_link02 as checks
from build_link02 import OUT, LINK, SRC, sha, require
from s22plus_native_records_v3 import pin, publish, read, verify

BASE = OUT/"s22plus-v2-link02-h0-j53hb0rx"
DEST = OUT/"s22plus-v2-link02-qualification-20261217/02"
TOOLS = OUT/"s22plus-mainline-loader-h0-20261028-1"
sys.path[:0] = [str(SRC/"mainline/s22plus_canary_h0"), str(TOOLS/"python-deps")]
import build_loader
import qualify_loader
import loader_entry_vm
import package_loader
import usb_identity


def checked(path, digest):
    require(sha(path) == digest, "changed retained input "+path.name)
    return read(path)


def inputs():
    require(__debug__ and sys.flags.isolated and DEST.resolve() == DEST, "isolated private H0 only")
    os.umask(0o077)
    board = BASE/"link02"
    receipt = checked(BASE/"qualification.json", "67fca92bcba8aa2326d0bf1c4ee9854397cd0ff1cfab9d26bdb83716c3281832")
    require(receipt["sources"] == checks.source_check(board) and receipt["archive"] == checks.archive_check(board)
            and not receipt["authority"] and not receipt["device_actions"], "LINK_02 RAM qualification")
    donor = checked(LINK.parents[1]/"delivery.json", "33748ec7cee1843bb031f1b24e90d60d93fd9d300f868126955624ba9fad6e59")
    manifest = checked(LINK/"loader-input/result.json", "e9c5092cd5c00067e41545de5af445841474812646eb2fc5ce28c0dcf44cd319")
    prep = LINK/"prepared"
    checked(prep/"prepared.json", "4fa98676e02f8d616a3ff694669d80ec42828dc42f015241128604813de76bb8")
    checked(prep/"session-result.json", "4df6e94c798d7fe628713f2f855fd55d36f242ce9331ed8aebe04198d27017ac")
    runtime = dict(donor["runtime_sources"])
    for name in ("init", "transport"):
        idx = manifest["inputs"].index(runtime[name])
        runtime[name] = pin(board/name, maximum=128 << 20)
        manifest["inputs"][idx] = runtime[name]
    manifest["initramfs"] = runtime["initramfs"] = receipt["archive"]["image"]
    for ref in runtime.values():
        verify(ref, maximum=128 << 20)
    require(runtime["dtb"] == manifest["dtb"] and
            {k for k in runtime if runtime[k]["sha256"] != donor["runtime_sources"][k]["sha256"]}
            == {"init", "initramfs"}, "runtime scope")
    gdb = TOOLS/"gdb-deps/root/usr/bin/gdb-multiarch"
    require(sha(gdb) == "450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039"
            and sha(checks.vm.lab.vm.QEMU) == checks.vm.machine.inventory()["qemu-system-aarch64"],
            "retained emulator inputs")
    return board, donor, manifest, prep, runtime, gdb


def build():
    board, donor, manifest, prep, runtime, gdb = inputs()
    DEST.mkdir(mode=0o700, parents=True)
    case = DEST/"loader-input"
    case.mkdir(mode=0o700)
    publish(case/"result.json", manifest)
    loader, placement, entry = (DEST/n for n in ("loader", "loader-tests", "entry-tests"))
    build_loader.build(OUT/"s22plus-mainline-canary-h0-20261027-1", prep, case, loader, kernel_label="session")
    qualify_loader.qualify(loader, placement)
    loader_entry_vm.qualify(loader, gdb, entry)
    finish(entry)


def finish(entry):
    board, donor, manifest, _, runtime, _ = inputs()
    loader, placement = DEST/"loader", DEST/"loader-tests"
    require(entry.parent == DEST and read(DEST/"loader-input/result.json") == manifest,
            "different loader input")
    package_loader.package(loader, placement, entry, DEST/"package")
    copies = read(DEST/"package/result.json")["copies"]
    ap = copies[0]["ap"]
    require(ap["sha256"] == copies[1]["ap"]["sha256"], "AP copies differ")
    candidate = dict(ap=ap, runtime_sources=runtime)
    network = usb_identity.packaged_inputs(candidate, (board/"board.inc").read_text())
    usb_identity.require_match(donor["network"], network)
    kernel = usb_identity.unpack_boot(verify(ap, maximum=128 << 20).read_bytes())["kernel"]
    for key in ("kernel", "dtb"):
        require(kernel.count(verify(runtime[key], maximum=128 << 20).read_bytes()) == 1, "carrier "+key)
    import qualify_link as prior
    candidate.update(network=network, port=donor["port"])
    positive = prior.replay(prior.old.prior.PREV, "network-W/usb-after-connect.capture.json", candidate, True)
    negative = prior.replay(prior.old.PREVIOUS, "station/network/usb-tls.capture.json", candidate, False)
    proof = dict(**candidate, authority=False, device_actions=0, status="H0_CARRIER_ONLY",
                 qualification=pin(BASE/"qualification.json"), packaging=pin(Path(__file__).resolve()),
                 loader=[pin(d/"result.json") for d in (loader, placement, entry, DEST/"package")],
                 usb_identity=dict(fields=sorted(network), header=pin(board/"board.inc"),
                                   network_digest=prior.network_digest(network), positive=positive, negative=negative))
    publish(DEST/"carrier.json", proof)
    print("H0 carrier", ap["sha256"], flush=True)


if __name__ == "__main__":
    build()
