"""Offline FYG8 single-node comparison using local copies and the inert ACM donor."""
import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"acm_early"))
import build_early as early
from build_early import only, pin, publish, read, require, sha, sk
sys.path.insert(0, str(sk.SRC/"mainline/s22plus_canary_h0"))
import build_loader
from prepare import HOLE, RDX_NODE, RDX, audit_candidate, fixed_reservations, memreserve, nodes, ranges

HOME = sk.OUT/"rdx-h0"
INPUT = HOME/"inputs"
TREE = INPUT/"kernel/dtb"
LIVE = INPUT/"live.fdt"


def delete_rdx(dest):
    require(sha(TREE) == "2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19",
            "ACM DTB changed")
    audit_candidate(LIVE, TREE)
    original = nodes(TREE)
    require(original.pop(RDX_NODE) == {"no-map": b"", "reg": struct.pack(">QQ", RDX[0], 173 << 20)},
            "unexpected retained node")
    shutil.copyfile(TREE, dest)
    subprocess.run(["fdtput", "-r", dest, RDX_NODE], check=True)
    require(nodes(dest) == original and memreserve(dest) == memreserve(TREE), "other DT change")
    audit_candidate(LIVE, dest, rdx_h0=True)


def observation(folder):
    # Extend only the private H0 copy. Capture before dropping uid, in a
    # private read-only debugfs view. No diagnostics on the console or LAN.
    shutil.copyfile(HERE/"memory.inc", folder/"memory.inc")
    radio = folder/"radio_wire.inc"
    code = only(radio.read_text(), '#include "endpoint.inc"', '#include "memory.inc"\n#include "endpoint.inc"')
    anchor = '    check(!drop(),"drop");'
    radio.write_text(only(code, anchor, '''    int mounted=!unshare(CLONE_NEWNS) &&
        !mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL) &&
        !mount("debugfs","/sys/kernel/debug","debugfs",MS_RDONLY|MS_NOSUID|MS_NODEV|MS_NOEXEC,NULL);
    dt_collect();
    if (mounted) (void)umount("/sys/kernel/debug");
''' + anchor))
    endpoint = folder/"endpoint.inc"
    code = only(endpoint.read_text(), "sizeof life->ring + 32", "sizeof dt_snapshot + 32")
    code = only(code, "op != 'U' && op != 'A'", "op != 'U' && op != 'A' && op != 'M'")
    # M passes the existing ready, slot, HMAC and head checks. It never
    # earns contact credit, advances a ring cursor or changes a deadline.
    anchor = "    if (op == 'U' || op == 'W') {"
    code = only(code, anchor, """    if (op == 'M') {
        if (cursor || !dt_length) return 0;
        memcpy(buf+n,dt_snapshot,dt_length);
        n+=dt_length;
    }
""" + anchor)
    endpoint.write_text(only(code, "    return life->failed ?", "    if (op=='M') return 0;\n    return life->failed ?"))


def render(dest):
    dest.mkdir(mode=0o700)
    donor = INPUT/"board-r167"
    require(sha(donor/"result.json") == early.BASE_SHA, "ACM donor")
    info = read(donor/"result.json")
    require(info["credentials"] == "INERT_BOARD" and sha(donor/"init.cpio.gz") == info["archive"],
            "inert archive")
    for item in info["generated"]:
        src = donor/Path(item["path"]).name
        require(sha(src) == item["sha256"], "generated source drift")
        shutil.copyfile(src, dest/src.name)
    early.render(dest, False, 1)
    return donor


def build(name, probe):
    dest = HOME/name
    donor = render(dest)
    if probe:
        observation(dest)
    early.compile_init(dest, 1800)
    ram = sk.unpack((donor/"init.cpio.gz").read_bytes())
    ram["init"] = ((dest/"init").read_bytes(), *ram["init"][1:])
    archive = dest/"init.cpio.gz"
    archive.write_bytes(sk.archive(ram))
    tree = dest/"rdx.dtb"
    delete_rdx(tree)
    loader(dest, archive, tree, release=True)


def loader(dest, archive, tree, *, release):
    kernel = INPUT/"kernel"
    image = kernel/"kernel"
    config = pin(kernel/".config")
    require(sha(image) == "ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591"
            and config["sha256"] == "97274b74568f7b73275557e9a60f708c9f223bd0d6f7e6b17cd8354ecc90c148",
            "ACM kernel/config")
    tree_nodes = nodes(tree)
    banks, = [ranges(n["reg"]) for n in tree_nodes.values() if n.get("device_type") == b"memory\0"]
    prep = publish(dest/"prepared.json", dict(kernel_build=str(kernel), live_fdt=pin(LIVE),
                   config_sha256=config["sha256"], dtb_sha256=sha(tree), memory_banks=banks,
                   candidate_reservations=fixed_reservations(tree_nodes)))
    offset, size, flags = struct.unpack_from("<QQQ", image.read_bytes(), 8)
    publish(dest/"kernel-1-result.json", dict(image=str(image), sha256=sha(image), runtime_size=size,
            text_offset=offset, flags=flags, config_sha256=config["sha256"],
            command=dict(prepared_sha256=prep["sha256"])))
    publish(dest/"result.json", dict(vm=False, dtb=pin(tree), initrd_address=build_loader.INITRD,
            kernel_release=(kernel/"include/config/kernel.release").read_text().strip(),
            inputs=[config, pin(dest/"init")], initramfs=pin(archive, maximum=32 << 20)))
    build_loader.build(INPUT/"base", dest, dest, dest/"loader", rdx_h0=release)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    build("probe" if args.probe else "plain", args.probe)
