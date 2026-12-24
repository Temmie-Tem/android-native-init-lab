"""Offline IYC2 partition replay. Only generated sparse regular files go to QEMU."""
import fcntl
import gzip
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
PRIVATE = ROOT / "workspace/private"
OUT = PRIVATE / "analysis/s20-disk-id-h0"
BUILD = Path(os.environ["ID_BUILD"])
TABLES = PRIVATE / "analysis/s20-c1/tables"
BB = PRIVATE / "analysis/s20-f2fs-h0/vm/clocked/tiny/bin/busybox"
MAIN = ROOT.parent / "android-native-init-lab/workspace/private"
Q = MAIN / "tools/qemu-arm64-10.2.1/root/usr"
B, N, FIRST = 4096, 62458880, 3015168
CAP = (N, 2048, 2048, 15360)
OBSERVED = {
    "085426/u7": "8b0c41fbd164329c451e816bb9e68cff2b07138ab05c3477e75fbcf22c5eaa42",
    "090610/u7": "9ac2c2ffd4c62a58fd4707e124a30e97c73f462234efe72067f2bd35f54a2e75",
    "094015/u8": "7d8770ad0e62823f347007cfd2c31d6b51b5222515be05d90e0ad621ab283d39",
    "104202/u9": "3d13fe081f98aae6a5b65c16d5e416ec75cb42b4bb27946c6552afe4d9c6faec",
    "105351/c1": "3a1433e9cbddecdcb68c986d3b8fde9d479d7fbbfd77cbc14e7ac2841e30fc11",
}
TABLE_HASH = (
    "b98b47c0d13998e7b36f50fe2ec4377b64f47529459b6b80b962270a3ed3c681",
    "edcf9db5fb9589065d1a4325128b0d8db7748099ee5dc61dc7a23d3f3d816bfc",
    "edcf9db5fb9589065d1a4325128b0d8db7748099ee5dc61dc7a23d3f3d816bfc",
    "ba31be5266875bf0cd6b5a3a2f9859378232bc809abbc97fdb81848a6f840dd4",
)


def check(name, measured, limit):
    if measured != limit:
        raise ValueError(f"REFUSE check={name} measured={measured} limit={limit}")


def read_regular(path, digest):
    check("regular_input", path.is_file() and not path.is_symlink(), True)
    buf = path.read_bytes()
    check("input_digest", hashlib.sha256(buf).hexdigest() == digest, True)
    return buf


def evidence():
    for suffix, sha in OBSERVED.items():
        log = read_regular(MAIN / f"raw-logs/s20-ssh-20261224-{suffix}-read.txt", sha).decode()
        if suffix.endswith("c1"):
            census = log
            continue
        for lu, size in enumerate(CAP):
            check("observed_lu", f"disk=sd{chr(97+lu)} lu={lu} ro=1 bytes={size*B}" in log, True)
            check("partition_count", f"lu={lu} partitions={(37,2,2,37)[lu]}" in log, True)
        check("observed_partition", "part=sda37 start512=24121344 bytes=243481309184 ro=1" in log, True)
        check("observed_probe", "probe=sda37 type=f2fs" in log, True)

    # Raw C1 superblocks were never exported. Reconstruct ONLY reported
    # fields for both records. Vary an untested byte to model unequal hashes.
    log = census
    check("observed_pair", "layout copies_equal=0 geometry_matches=1" in log, True)
    check("observed_dirty", "generation=113900 pack_blocks=4 flags=68 clean=0" in log, True)
    check("observed_geometry", "lu=0 slot=37 ro=1 first=3015168 end=62458847 blocks=59443679 sector_bytes=4096" in log, True)
    pair = bytearray(2*B)
    rows = log.split("layout copy=")[1:]
    check("c1_copies", len(rows), 2)
    for i, row in enumerate(rows):
        check("observed_magic", row.startswith(f"{i} magic=1 "), True)
        fields = dict(re.findall(r"(\w+)=(\d+)", row.split("layout valid_copies")[0]))
        off = i*B+1024
        struct.pack_into("<I", pair, off, 0xf2f52010)
        for pos, field in [(16, "block_log"), (20, "segment_log"), (24, "segments_per_section"),
                           (36, "blocks"), (92, "main_first"), (2180, "features")]:
            struct.pack_into("<Q" if pos == 36 else "<I", pair, off+pos, int(fields[field]))
    pair[B] = 1
    return pair


def split():
    # The previously studied alternative is never an accepted identity.
    seal = PRIVATE / "analysis/iyc2-split-1224/seal"
    chunks = {i: (seal / f"target-{i}").read_bytes() for i in (0, 1, 2, 3, N-33, N-32, N-1)}
    sha = hashlib.sha256(b"".join(chunks.values())).hexdigest()
    check("split_snapshot", sha == "293babccf26a211eb90cf867d7a43941a02639838cef42d5a09ff79431cfe980", True)
    return chunks


def tables(lu):
    parts = {}
    for lba in (0, 2, CAP[lu]-33, CAP[lu]-1):
        path = TABLES / f"{lu}-{lba}"
        check("table_regular", path.is_file() and not path.is_symlink(), True)
        parts[lba] = bytearray(path.read_bytes())
    check("table_digest", hashlib.sha256(b"".join(parts.values())).hexdigest() == TABLE_HASH[lu], True)
    return parts


def alter(parts, mode):
    # Updates for CRC-valid negatives are restricted to the in-memory fixture.
    if mode == "torn_header":
        parts[N-1][16] ^= 1
    if mode == "torn_array":
        parts[N-33][0] ^= 1
    if mode == "pmbr":
        parts[0][0] ^= 1
    for base, header, offset in [(2, 0, B), (N-33, N-1, 0)]:
        a, h = parts[base], parts[header]
        if mode == "diverge" and base == 2:
            continue
        edits = {"diverge": 16, "other_row": 16, "type": 36*128, "guid": 36*128+16,
                 "attribute": 36*128+48, "label": 36*128+56, "shift": 36*128+32,
                 "shrink": 36*128+40}
        if mode not in edits:
            continue
        a[edits[mode]] ^= 1 if mode != "shrink" else 2
        struct.pack_into("<I", h, offset+88, zlib.crc32(a[:5632]))
        struct.pack_into("<I", h, offset+16, 0)
        struct.pack_into("<I", h, offset+16, zlib.crc32(h[offset:offset+92]))


def model(work, mode, pair):
    args = ["-device", "virtio-scsi-device,id=ctrl"]
    order = (1, 0, 2, 3) if mode == "wrong_lu" else range(3 if mode == "absent" else 4)
    for lu, src in enumerate(order):
        data = tables(src)
        if src == 0:
            if mode == "split":
                data = split()
            else:
                alter(data, mode)
            data[FIRST] = pair.copy()
            mutations = {"first": 1024, "second": B+1024, "geometry": B+1024+36,
                         "features": 1024+2180}
            if mode in mutations:
                data[FIRST][mutations[mode]] ^= 1
        with (work / f"disk{lu}").open("xb") as disk:
            disk.truncate((CAP[src] + (src == 0 and mode == "oversize"))*B)
            for lba, buf in data.items():
                disk.seek(lba*B)
                disk.write(buf)
        unit = 512 if mode == "sector" and lu == 0 else B
        ro = "off" if mode == "writable" and lu == 0 else "on"
        args += ["-drive", f"if=none,id=d{lu},file=disk{lu},format=raw,readonly={ro}",
                 "-device", f"scsi-hd,bus=ctrl.0,drive=d{lu},scsi-id=0,lun={lu},"
                 f"logical_block_size={unit},physical_block_size={unit}"]
    return args


def pack(work):
    guest = work / "root"
    for name in ["bin", "dev", "sys", "proc"]:
        (guest / name).mkdir(parents=True)
    read_regular(BB, "7d93682be37cf6ed46699f6fff546b80bf133cf8ec342c2d04bc23387f78bc34")
    shutil.copy(BB, guest / "bin/busybox")
    shutil.copy(BUILD / "identify", guest / "bin/identify")
    init = guest / "init"
    init.write_text("""#!/bin/busybox sh
export PATH=/bin
/bin/busybox mount -t devtmpfs devtmpfs /dev
exec </dev/console >/dev/console 2>&1
busybox mount -t sysfs sysfs /sys
busybox mount -t proc proc /proc
# sd letters may change even with the same four drives.
for dev in /sys/bus/scsi/devices/*:*:*:$unit/block/sd*; do
    candidate="${dev##*/}$part"
done
echo BEGIN
identify "$candidate"
echo DONE=$?
if [ "$sweep" = yes ]; then
    for f in /sys/class/block/sd*/partition; do
        p=${f%/partition}
        [ "${p##*/}" = "$candidate" ] && continue
        echo OTHER
        identify "${p##*/}"
        echo OTHER_DONE=$?
    done
fi
busybox poweroff -f
""")
    init.chmod(0o700)
    items = "".join(f"{p.relative_to(guest)}\n" for p in sorted(guest.rglob("*")))
    archive = subprocess.check_output(["cpio", "-o", "--quiet", "-H", "newc"],
                                      input=items.encode(), cwd=guest)
    (work / "ram.gz").write_bytes(gzip.compress(archive, mtime=0))


CASES = {
    "split": "capacity_bytes", "original": None, "cache": "slot", "foreign": "parent_is_lu0", "missing": "node_stat",
    "wrong_lu": "capacity_bytes", "absent": "lu_mask", "oversize": "capacity_bytes",
    "sector": "logical_bytes", "writable": "read_only", "torn_header": "backup_crc",
    "torn_array": "backup_array_crc", "diverge": "arrays_equal", "pmbr": "captured_gpt",
    "other_row": "captured_gpt", "guid": "captured_gpt", "type": "captured_gpt",
    "label": "gpt_label", "attribute": "attributes", "shift": "start512",
    "shrink": "capacity_bytes", "first": "first_magic", "second": "second_magic",
    "geometry": "volume_blocks", "features": "features",
}


def run(work, mode, expected, pair):
    unit = 3 if mode == "foreign" else 0
    part = {"cache": 32, "missing": 38}.get(mode, 37)
    sweep = "yes" if mode == "original" else "no"
    cmd = ["timeout", "-k", "3", "40", Q / "bin/qemu-system-aarch64", "-nodefaults", "-nic", "none",
           "-machine", "virt,gic-version=3", "-cpu", "max", "-m", "1024", "-smp", "2",
           "-no-reboot", "-display", "none", "-serial", "stdio", "-kernel", BUILD / "obj/arch/arm64/boot/Image",
           "-initrd", "../ram.gz", "-append", f"console=ttyAMA0 loglevel=3 rdinit=/init unit={unit} part={part} sweep={sweep}",
           "-trace", "events=../events", *model(work, mode, pair)]
    libs = Q / "lib/x86_64-linux-gnu"
    before = {f: f.stat().st_mtime_ns for f in work.glob("disk*")}
    start = time.monotonic()
    with (OUT / f"{mode}.log").open("wb") as out:
        result = subprocess.run(cmd, cwd=work, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                env=dict(os.environ, LD_LIBRARY_PATH=str(libs), QEMU_MODULE_DIR=str(libs/"qemu")))
    check("vm_status", result.returncode, 0)
    check("changed_backends", sum(f.stat().st_mtime_ns != stamp for f, stamp in before.items()), 0)
    log = (OUT / f"{mode}.log").read_text(errors="replace")
    check("probe_start", log.count("BEGIN"), 1)
    check("read_trace", "blk_co_preadv" in log, True)
    check("write_trace", len(re.findall(r"pwrite|scsi_disk_write", log)), 0)
    reads = [(int(off), int(size)) for off, size in re.findall(
        r"blk_co_preadv .*? offset (\d+) bytes (\d+)", log.split("BEGIN")[-1])]
    want = [(0, 4*B), ((N-33)*B, 2*B), ((N-1)*B, B)]
    if mode in ("original", "first", "second", "geometry", "features"):
        want += [(FIRST*B, 2*B)]*2
    elif mode in ("cache", "foreign", "missing", "wrong_lu", "absent", "oversize", "sector",
                  "writable", "shift", "shrink", "split"):
        want = []
    check("probe_io", reads == want, True)
    answers = re.findall(r"^(MATCH_RO [^\n]+|REFUSE check=\w+ measured=\d+ limit=\d+)$", log, re.M)
    if mode == "original":
        check("all_other_status", re.findall(r"^OTHER_DONE=(\d+)$", log, re.M) == ["1"]*77, True)
        check("sibling_slots", sum(a.startswith("REFUSE check=slot ") for a in answers), 36)
        check("other_lus", sum(a == "REFUSE check=parent_is_lu0 measured=0 limit=1" for a in answers), 41)
        check("sweep_count", len(answers), 78)
        answers = answers[:1]
    check("result_count", len(answers), 1)
    answer = answers[0]
    if expected:
        check("refusal", answer.split()[1], "check="+expected)
    else:
        check("positive", answer == "MATCH_RO lu=0 slot=37 first=3015168 end=62458847", True)
    check("diagnostics", log.count("REFUSE ") + log.count("MATCH_RO "),
          78 if mode == "original" else 1)
    check("status", re.findall(r"^DONE=(\d+)$", log, re.M), ["1" if expected else "0"])
    print(mode, answer, "backend_writes=0", f"s={time.monotonic()-start:.2f}", flush=True)


def main():
    os.umask(0o077)
    OUT.mkdir(parents=True, exist_ok=True)
    pair = evidence()
    with Path(os.environ["VM_LOCK"]).open("a") as lock, tempfile.TemporaryDirectory(dir=OUT) as tmp:
        fcntl.flock(lock, fcntl.LOCK_EX)
        work = Path(tmp)
        pack(work)
        (work / "events").write_text("blk_co_preadv\nblk_co_pwritev\nbdrv_co_pwritev_part\n"
                                     "bdrv_co_pwrite_zeroes\nscsi_disk_write*\n")
        for mode, expected in CASES.items():
            with tempfile.TemporaryDirectory(dir=work) as vm:
                run(Path(vm), mode, expected, pair)
    print(f"PASS boots={len(CASES)} others=77")


if __name__ == "__main__":
    main()
