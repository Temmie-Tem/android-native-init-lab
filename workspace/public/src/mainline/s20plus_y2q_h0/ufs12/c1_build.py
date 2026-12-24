"""Build in a new private s20-c1 directory using the retained run 39 U7w source."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
base = here.parent / "debian1"
sys.path.insert(0, str(base))
import ramdisk as r

d, c = r.d, r.c
u = Path(sys.argv[4]).resolve(strict=True)
if not __debug__ or d.name != "s20-c1" or u.name != "s20-u7cw":
    raise SystemExit("C1 requires a private output and its run 39 donor")
lock = Path("/tmp/claude-1000/s/771088834033/scratchpad/jobs/kbuild.lock")
config = {
    "board": "c63d548c51c8e2b0cbb930a14b5638081ddd035caf332ae06a4bd0fa010ee04c",
    "model": "aec39599fca4f221c7271a1fd843054a247f2b2aa569bf52d7ac03a5cfb2cab2",
}
pinned = {
    "init/y2q-read.c": "d9209c90c483fba7db893a53369e08d2bf5ea7660deb430ee5f33ff1222835d0",
    "init/gate7.inc": "1b325c6d9120bff3fb2e41dc93965938dd015a6631b06164c5e2bdea7bbcf14d",
    "block/blk-core.c": "1231eff772ba134c19f031b7624bc2326b60603a6800b56dc02accf84f8fb9aa",
    "block/ioctl.c": "be66beed045fda9d5375fa8e6a1707e0ab853f86f592b5657593007bd01b6b1c",
    "drivers/scsi/sd.c": "44acbe8301d80f310cb481f63b8c706a79ac1459e3c97dcbccaa1a0af6356eb0",
}


def once(text, before, after):
    assert text.count(before) == 1, before
    return text.replace(before, after)


def prepare():
    r.read(u / "packaged/AP.tar.md5", "87f7756dc4c9c441fb6572b92d009a959703cdb7950a979e9a1dbcecc1e4655e")
    origin = r.read(u / "candidate/resident.inc",
                    "0fb268ca9dcced77dcb73f1aa55b4106f69621534e303342c6558201c7367d3d").decode()
    (c / "resident.inc").write_text(once(origin, '"U7 "', '"C1 "'))
    r.init()
    (c / "board.dtb").write_bytes(r.read(u / "candidate/board.dtb",
        "49586a661d1f1463f8bd035e7424c89e6a80422ec5fd65d37d65d733298ea750"))
    # The original Debian1 archive is private and already has this build's own keys.
    shutil.copyfile(c / "initrd.gz", d / "tmp/debian.zst")
    from u7 import inputs
    (d / "reference/init").mkdir(parents=True, exist_ok=True)
    inputs(d / "reference", Path(sys.argv[6]))


def kernel(mode):
    obj, src = d / ("obj-" + mode), d / ("linux-" + mode)
    donor = u / src.name
    if not src.exists():
        sp.run(["cp", "-a", donor, src], check=True)
    obj.mkdir(exist_ok=True)
    (obj / ".config").write_bytes(r.read(u / obj.name / ".config", config[mode]))
    for name, digest in pinned.items():
        r.read(donor / name, digest)
        if name != "init/y2q-read.c":
            r.read(src / name, digest)
    for name in ("guardian.h", "stop.h"):
        assert (src / "init" / name).read_bytes() == (base / name).read_bytes()
    for name in ("gate7.inc", "reply.inc", "reply_model.inc", "reply_log.inc"):
        assert (src / "init" / name).read_bytes() == (here / name).read_bytes()
    for name in ("peers.h", "y2q-trial-data.h"):
        shutil.copyfile(c / name, src / "init" / name)
    # Preserve host template, transport, control acknowledgements and read-only path.
    s = (donor / "init/y2q-read.c").read_text()
    s = once(s, '"U7 %u %s', '"C1 %u %s')
    s = once(s, '"partitions","identify","qd1","qd4"', '"superblocks","checkpoints","space"')
    s = once(s, '/usr/bin/u7-observe', '/usr/bin/c1-observe')
    s = once(s, '        if (!rc && i == 3 && READ_ONCE(peak) < 2) rc = -ENODATA;', '')
    (src / "init/y2q-read.c").write_text(s)
    if mode == "board":
        from addresses import check
        check(src, c / "board.dtb")
    env = dict(os.environ, KBUILD_BUILD_USER="lab", KBUILD_BUILD_HOST="y2q",
               KBUILD_BUILD_VERSION="1", KBUILD_BUILD_TIMESTAMP="2026-12-23 00:00:00 UTC")
    with lock.open("a") as fp:
        fcntl.flock(fp, fcntl.LOCK_EX)
        sp.run(["timeout", "-k", "10", "1800", "make", "-j6", "-C", src, f"O={obj}",
                "ARCH=arm64", "CROSS_COMPILE=aarch64-linux-gnu-", "Image"],
               env=env, stdin=sp.DEVNULL, check=True)
    r.read(obj / ".config", config[mode])
    image = obj / "arch/arm64/boot/Image"
    sp.run(["file", image, obj / "init/base.o", obj / "init/y2q-read.o"], check=True)
    print(mode, r.sha(image))


def ram():
    binary = d / "tmp/c1-observe"
    sp.run(["aarch64-linux-gnu-gcc", "-static", "-Wall", "-Wextra", "-Werror", "-Os", "-s",
            here / "c1.c", "-o", binary, "-lm"], check=True)
    sp.run(["file", binary], check=True)
    rows = r.unpack(sp.check_output(["zstd", "-dc", d / "tmp/debian.zst"]))
    for key in list(rows):
        if key.startswith("usr/lib/firmware") or key in (
            "etc/station.conf", "usr/bin/station", "usr/bin/stage", "usr/bin/iw", "usr/bin/lease",
            "usr/bin/wpa_cli", "usr/bin/wpa_supplicant", "etc/systemd/system/resident-station.service"):
            del rows[key]
    unit = "etc/systemd/system/resident.target"
    rows[unit] = (rows[unit][0].replace(b'Wants=resident-station.service\n', b''), *rows[unit][1:])
    name = "usr/bin/status"
    rows[name] = (rows[name][0].split(b'echo "station=')[0], *rows[name][1:])
    rows["init"] = ((c / "ramfs/init").read_bytes(), *rows["init"][1:])
    rows["usr/bin/klog"] = ((here / "klog").read_bytes(), 0o100755, 0, 0, 0)
    rows["usr/bin/c1-read"] = ((here / "c1-read").read_bytes(), 0o100755, 0, 0, 0)
    rows["usr/bin/c1-observe"] = (binary.read_bytes(), 0o100700, 0, 0, 0)
    raw = r.archive(rows)
    assert r.unpack(raw) == rows and b"resident-station.service" not in raw
    rd = c / "initrd.gz"
    rd.write_bytes(sp.check_output(["zstd", "-q", "-T1", "-15", "--check", "-c"], input=raw))
    assert sp.check_output(["zstd", "-dc", rd]) == raw
    meta = c / "kernel-inputs.json"
    values = json.loads(meta.read_text())
    values.update(board=r.sha(c / "board.dtb"), initrd=r.sha(rd))
    meta.write_text(json.dumps(values, indent=2) + "\n")
    (d / "connect.sh").write_bytes(r.read(u / "connect.sh",
        "b4be5eebb2931272ec9cfdd3e18ac300ac23b8d2b6ab8a635ca79e9babcd6dd6"))
    shutil.copyfile(here / "c1-client.py", d / "c1-client.py")
    for item in ("connect.sh", "c1-client.py"):
        (d / item).chmod(0o700)
    print("C1 archive", len(raw), rd.stat().st_size, r.sha(rd))


if __name__ == "__main__":
    op = sys.argv[5]
    if op == "prepare":
        prepare()
    elif op in config:
        kernel(op)
    elif op == "ram":
        ram()
    else:
        raise ValueError(op)
