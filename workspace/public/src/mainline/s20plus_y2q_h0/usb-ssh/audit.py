"""Audit the final AP offline, including both compressed ramdisk copies."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import subprocess as sp
import sys
import tarfile

from cryptography.hazmat.primitives.serialization import load_ssh_private_key, Encoding, PublicFormat
from build_ssh import BASE, BOARD, PINS, archive, read, sha
from build_uniloader_android import split_boot


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack(data):
    pos, entries = 0, {}
    while True:
        assert data[pos:pos+6] == b"070701"
        fields = [int(data[pos+i:pos+i+8], 16) for i in range(6, 110, 8)]
        mode, uid, gid, size, length = *fields[1:4], fields[6], fields[11]
        pos += 110
        name = data[pos:pos+length-1].decode()
        assert data[pos+length-1] == 0 and name not in entries
        pos = (pos+length+3) & ~3
        content = data[pos:pos+size]
        assert len(content) == size
        pos = (pos+size+3) & ~3
        if name == "TRAILER!!!":
            assert not size and not any(data[pos:])
            return entries
        assert not name.startswith("/") and ".." not in name.split("/")
        entries[name] = mode, uid, gid, content


def check(d):
    assert __debug__ and d.parent == BASE.parent and d.name.startswith("s20plus-y2q-usb-ssh-")
    p, c, k = d/"packaged", d/"candidate", d/"keys"
    pair = json.loads((p/"pair.json").read_bytes())
    ref = json.loads((BASE/"packaged/pair.json").read_bytes())
    assert pair.keys() == ref.keys() and pair["target"] == ref["target"]
    assert pair["archives"]["rollback"] == ref["archives"]["rollback"]
    assert pair["offline_reader_sha256"] == ref["offline_reader_sha256"]
    candidate = pair["archives"]["candidate"]
    ap = (p/"AP.tar.md5").read_bytes()
    assert ap[-41:] == hashlib.md5(ap[:-41]).hexdigest().encode() + b"  AP.tar\n"
    with tarfile.open(fileobj=io.BytesIO(ap[:-41]), mode="r:") as tf:
        item, = tf.getmembers()
        assert item.isfile() and item.name == "boot.img.lz4" and not any(ap[tf.offset:-41])
        frame = tf.extractfile(item).read()
    boot = sp.check_output(["lz4", "-dc"], input=frame)
    for label, data in (("ap", ap), ("only_member", frame), ("decoded_boot", boot)):
        assert len(data) == candidate[label]["size"] and digest(data) == candidate[label]["sha256"]
    assert len(boot) == 64 << 20 and boot == (p/"boot.img").read_bytes()
    _, raw, rd, dt = split_boot(boot)
    end = 4096 + sum((len(part)+4095) & ~4095 for part in (raw, rd, dt))
    used, start, size = struct.unpack_from(">3Q", boot, len(boot)-52)
    assert end <= used <= start and start+size <= len(boot)-64
    h = c/"handoff"
    assert digest(raw) == pair["raw"] and raw == (h/"handoff.bin").read_bytes()
    cfg = json.loads((h/"result.json").read_bytes())["layout"]
    image = (c/"kernel-build/arch/arm64/boot/Image").read_bytes()
    assert raw[cfg["KERNEL_OFF"]:] == image == (h/"bound-Image").read_bytes()
    assert len(image) <= cfg["KERNEL_RUNTIME"] == PINS["board"][2]
    assert struct.unpack_from("<3Q", image, 8) == (0, cfg["KERNEL_RUNTIME"], 10)
    for mode, obj in (("model", d/"usb-model-kernel"), ("board", c/"kernel-build")):
        read(obj/".config", PINS[mode][1])
    board = read(c/"board.dtb", BOARD)
    assert raw[cfg["DATA_OFF"]:cfg["DATA_OFF"]+len(board)+len(rd)] == board+rd
    assert len(rd) == cfg["RD_SIZE"] <= 4 << 20 and boot.count(rd) == 2
    assert rd == (c/"initrd.gz").read_bytes() == archive(c/"initramfs.list")
    cpio = gzip.decompress(rd)
    entries = unpack(cpio)
    assert len(entries) == 39 and entries["."][:3] == (stat.S_IFDIR | 0o755, 0, 0)
    assert {n for n, e in entries.items() if stat.S_ISREG(e[0])} == {
        "init", "bin/dropbear", "bin/busybox", "etc/host", "home/lab/.ssh/authorized_keys",
        "etc/passwd", "etc/group", "etc/shells", "etc/nsswitch.conf",
        *("lib/"+x for x in ("libc.so.6", "libcrypt.so.1", "libgmp.so.10", "libtomcrypt.so.1",
                              "libtommath.so.1", "libz.so.1", "ld-linux-aarch64.so.1"))}
    assert entries["init"][3] == (c/"ramfs/init").read_bytes()
    assert entries["bin/dropbear"][3] == (c/"ramfs/dropbear").read_bytes()
    server = (k/"host.dropbear").read_bytes()
    assert entries["etc/host"] == (stat.S_IFREG | 0o600, 0, 0, server)
    assert entries["home/lab/.ssh/authorized_keys"] == (stat.S_IFREG | 0o640, 0, 1000,
                                                         (k/"client.pub").read_bytes())
    assert all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in k.iterdir())
    # The PC keeps the OpenSSH files. The single guest server secret is
    # deliberately present in Dropbear format, once per expanded archive.
    for name in ("client", "host.openssh"):
        private = (k/name).read_bytes()
        key = load_ssh_private_key(private, password=None)
        seed = key.private_bytes_raw()
        public = key.public_key().public_bytes(Encoding.OpenSSH, PublicFormat.OpenSSH)
        assert public == (k/(name+".pub")).read_bytes().strip()
        assert all(private not in blob for blob in (ap, boot, cpio))
        assert all(seed not in blob for blob in (ap, boot))
        assert cpio.count(seed) == server.count(seed) == (name == "host.openssh")
        if name == "host.openssh":
            assert (k/"known_hosts").read_bytes().strip() == b"y2q-ram " + public
        else:
            assert cpio.count(public) == 1
    return dict(ap_bytes=len(ap), ap_sha256=digest(ap), boot_bytes=len(boot), boot_sha256=digest(boot),
                pair_sha256=sha(p/"pair.json"), rollback_matches_run4=True, member_bytes=len(frame),
                handoff_bytes=len(raw), initrd_bytes=len(rd), cpio_bytes=len(cpio), entries=len(entries),
                stock_dtb_bytes=len(dt), pre_avb=end, avb_offset=start, avb_size=size,
                copies=2, key_inventory="guest_server_only_and_one_client_public_key")


if __name__ == "__main__":
    os.umask(0o077)
    path = Path(sys.argv[1]).resolve(strict=True)
    if not __debug__:
        raise ValueError("assertions required")
    result = check(path)
    (path/"final-audit.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result))
