"""Cold, byte-exact FYG8 image validation. No device handles, no extraction to disk."""
import gzip
from hashlib import md5
import io
from pathlib import Path
import struct
import subprocess
import tarfile
from lab.files import load, read, require, sha
from archive import ROOTS, anchor, pinned

STOCK = "d2373bf88dda342709440dc3db468f11d80a4593856768a4d8ae402bef215a56"
NATIVE = "1651d9e3cdf196ceb5f63466e78531974cadef8f91e001d5414cade3eaa88433"
STOCK_BOOT = "2e541703951dc725bad35850faf7028c2d910dd5f21166449b63f1248c29967e"
NATIVE_BOOT = "5a5dc34fdd5efae897c2f90520ef454db50a82f5d2dbee7e11597b0d6b4e7d75"
SIZE = 96 << 20


def unpack(ap, original):
    require(sha(ap) == (STOCK if original else NATIVE), "unregistered AP")
    tar = ap[:-41]
    require(ap[-41:] == md5(tar, usedforsecurity=False).hexdigest().encode()+b"  AP.tar\n",
            "Odin footer")
    with tarfile.open(fileobj=io.BytesIO(tar), mode="r:") as tf:
        members = tf.getmembers()
        require(len(members) == 1 and members[0].name == "boot.img.lz4" and
                members[0].isreg() and members[0].offset_data == 512, "expected BOOT only")
        data = tf.extractfile(members[0]).read()
        require(not any(tar[512+len(data):]), "unexpected trailing payload")
    boot = subprocess.run(["/usr/bin/lz4", "-dc"], input=data, stdout=subprocess.PIPE,
                          check=True, timeout=20, env={"LANG": "C"}).stdout
    require(len(boot) == SIZE and boot.startswith(b"ANDROID!") and
            struct.unpack_from("<I", boot, 40)[0] == 4 and
            sha(boot) == (STOCK_BOOT if original else NATIVE_BOOT), "wrong BOOT bytes")
    return boot, dict(name="boot.img.lz4", size=len(data), sha256=sha(data))


def cpio(blob, components):
    data = gzip.decompress(blob)
    pos, found = 0, set()
    while True:
        require(data[pos:pos+6] == b"070701", "newc header")
        fields = [int(data[i:i+8], 16) for i in range(pos+6, pos+110, 8)]
        n = pos+110
        name = data[n:n+fields[11]-1].decode("ascii").removeprefix("./")
        start = (n+fields[11]+3) & ~3
        end = start+fields[6]
        require(end <= len(data) and end > pos and data[n+fields[11]-1] == 0, "newc bounds")
        if name == "TRAILER!!!":
            break
        if name in components:
            require(name not in found and fields[1] & 0o170000 == 0o100000 and
                    sha(data[start:end]) == components[name], "runtime mismatch")
            found.add(name)
        pos = (end+3) & ~3
    require(found == set(components) and not any(data[end:]), "missing runtime or unexpected archive")


def check(pilot, original):
    anchor(pilot, read(ROOTS)["pilot"])
    board = pilot/"build/board"
    meta = read(board/"image.json")
    build = read(board/"build.json")
    require(meta["authority"] is meta["physical"] is build["vm"] is False and
            build["target"] == "SM-S906N/g0q/FYG8" and build["cpu"] == "lan180"
            and build["device_actions"] == 0, "pilot profile")
    stock = pinned(original["ap"], SIZE)
    restored, member = unpack(stock, True)
    require(member == original["member"] and sha(restored) == original["partition_sha256"]["boot"],
            "original A does not match Android health")
    ap = pinned(meta["ap"], SIZE, board)
    for pack in ("pack-a", "pack-b"):
        require(load(pilot/"pack-scratch/package"/pack/"odin4/AP.tar.md5", SIZE) == ap,
                "dual packaging disagrees")
    accepted = read(pilot/"odin/result.json")
    require(accepted["status"] == "ODIN_ACCEPTED_AP_NO_DEVICE" and
            accepted["ap"] == meta["ap"] and accepted["device_actions"] == 0, "isolated AP check")
    pinned(accepted["capture"], inside=pilot)
    boot, candidate = unpack(ap, False)
    size = struct.unpack_from("<I", boot, 8)[0]
    loader = boot[4096:4096+size]
    for folder, status in (("entry-tests", "PASS_H0_QEMU_ACTUAL_EXCEPTION_LEVELS"),
                           ("loader-tests", "PASS_H0_ACTUAL_ARM64_LOADER")):
        test = read(board/folder/"result.json")
        require(test["loader_sha256"] == sha(loader) and test["status"] == status and
                test["physical_entry_proved"] is False and test["device_actions"] == 0, "loader test")
    for role in ("kernel", "dtb", "initramfs"):
        content = pinned(meta[role], SIZE)
        require(loader.count(content) == 1, "wrong loader input")
    components = {k: sha(pinned(ref, SIZE)) for k, ref in meta["runtime"].items()}
    require(components == build["components"], "component provenance")
    cpio(content, components)
    return dict(candidate=NATIVE, original=STOCK, original_boot=STOCK_BOOT, candidate_boot=NATIVE_BOOT,
                candidate_member=candidate, original_member=member, loader=sha(loader),
                native_producer=components["init"], power_driver=components["pc-power/pc_service_power.ko"],
                sensor_abi="L1", separate_reader_in_ap=False), ap, stock
