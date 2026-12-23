"""Offline SM-G986N IYC2 geometry and power-cut check. No device interfaces."""
import argparse
import fcntl
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib


ROOT = Path(__file__).resolve().parents[5]
LAB = ROOT / "workspace/private/analysis/iyc2-split-1224"
LOCK = Path("/tmp/claude-1000/s/771088834033/scratchpad/vm6.lock")
B = 4096
N = 62_458_880
END = N - 33
LBA = (0, 1, 2, 3, END, END + 1, N - 1)
BACKUP = (END + 1, N - 1)
PRIMARY = (3, 1)
ORDER = BACKUP + PRIMARY
LABELS = ("userdata", "linux_a", "linux_b", "lab_log", "linux_data")
EDGES = (3_015_168, 9_306_624, 12_452_352, 15_598_080, 15_663_616, END)
PINS = {
    "seal.sha256": "8968f52c228628e5f7fe99ca67ebaf5c6cd785484b1c44f22d3d6ac7ad9f2c37",
    "verified/model": "bafa0ff492fd684029159ab6a1541b81b97d35725ff9fccd072e04ff289442fe",
    "verified/image": "4889615392e2ebbef95a1d3360410e152603a4ffe218e37971f450696d36aba9",
    "verified/prefix-results.tsv": "adfe4baf278c7b82b0846c3f5fc448f30f16f65f52534bfd1aecedf3e8b2e9bc",
    "verified/qemu.log": "27e2409ae6a4f21b9dd9b5cd1c40c9ad0638b8b1c5e16a4492e6f8f17250ceaf",
    "route.py": "e82a26b33f59632ed20db6619aedde2e2da22a9d107a3b2dccede4185b7d85ca",
    "routes2.log": "e27a7d325270b5f8b1efc2b9f2119371a54cca112e483109d787e151e84ccd24",
    "format.log": "8b9ef8a6dd413b417568aaec6c73c7b13eecaed719254323ee2ee7a88cff0c75",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(path, digest):
    require(path.is_file() and not path.is_symlink(), "missing private regular file")
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, "digest mismatch")
    return data


def check_pair(blocks):
    require(all(len(b) == B for b in blocks.values()), "block length")
    require(blocks[0][510:512] == b"\x55\xaa", "PMBR")
    require(blocks[2] == blocks[END] and blocks[3] == blocks[END + 1], "array disagreement")
    table = blocks[2] + blocks[3]
    for this, other, array in ((1, N - 1, 2), (N - 1, 1, END)):
        h = blocks[this]
        crc = zlib.crc32(h[:16] + bytes(4) + h[20:92])
        require(h[:8] == b"EFI PART" and struct.unpack_from("<II", h, 12) == (92, crc), "header")
        require(struct.unpack_from("<QQQQ", h, 24) == (this, other, 6, END - 1), "bounds")
        require(struct.unpack_from("<QIII", h, 72) == (
            array, 44, 128, zlib.crc32(table[:5632])), "array CRC")
    return table


def check_seal():
    for name, digest in PINS.items():
        pinned(LAB / name, digest)
    files = {}
    for line in (LAB / "seal.sha256").read_text().splitlines():
        digest, name = line.split()
        files[name] = pinned(LAB / "seal" / name, digest)
    old, new = ({k: files[f"{variant}-{k}"] for k in LBA} for variant in ("original", "target"))
    a, b = check_pair(old), check_pair(new)
    require({k for k in LBA if old[k] != new[k]} == set(ORDER), "changed set")
    for k in (1, N - 1):
        for i in range(B):
            if not (16 <= i < 20 or 88 <= i < 92):
                require(old[k][i] == new[k][i], "header slack")
    u = 36 * 128
    require(struct.unpack_from("<QQQ", a, u + 32) == (EDGES[0], END - 1, 59_443_200), "stock")
    require(not any(a[u + 128:5632]), "occupied slot")
    require(a[:u + 40] == b[:u + 40] and a[u + 56:u + 128] == b[u + 56:u + 128]
            and a[41 * 128:] == b[41 * 128:], "preserved fields")
    for j, name in enumerate(LABELS):
        base = u + j * 128
        first, last, attr = struct.unpack_from("<QQQ", b, base + 32)
        require((first, last + 1, attr) == (EDGES[j], EDGES[j + 1], 6_291_456 if not j else 0),
                "final layout")
        require(b[base + 56:base + 128].decode("utf-16le").rstrip("\0") == name, "label")
    return old, new


def compact(blocks):
    # The fixture maps just six head and 33 tail blocks. Uncaptured gaps are sentinels.
    return b"".join(blocks.get(k, b"\xa5" * B) for k in (*range(6), *range(END, N)))


def rehearse(old, new, tmp):
    src, dst = tmp / "input", tmp / "output"

    def simulate(state, expected, fault=None):
        src.write_bytes(compact(state))
        cmd = ["qemu-aarch64", LAB / "verified/model", LAB / "verified/image", src, dst, "cut"]
        if fault is not None:
            cmd.append(str(fault))
        raw = subprocess.run(cmd, cwd=tmp, capture_output=True, timeout=6, check=True).stdout
        output = dst.read_bytes()
        dst.unlink()
        count = 36 if expected == old else 40
        require(b"RESULT status=0 " in raw and f"children={count} outside=0".encode() in raw,
                "unexpected publication")
        if fault is None:
            require(output == compact(expected), "post-repair bytes")
        return output

    mixed = 0
    for before, after in ((old, new), (new, old)):
        state = before.copy()
        for cut in range(5):
            if cut:
                k = ORDER[cut - 1]
                state[k] = after[k]
            winner = before if cut < 3 else after
            simulate(state, winner)
            if cut in (1, 2, 3):
                for fault in (0, 1):
                    out = simulate(state, winner, fault)
                    mixed += out not in (compact(old), compact(new))
    require(mixed == 10, "repair-fault baseline changed")

    # Interrupt rollback even when apply stopped before any firmware repair.
    for cut in range(5):
        state = {k: new[k] if k in ORDER[:cut] else old[k] for k in LBA}
        order = PRIMARY + BACKUP if cut == 3 else ORDER
        remaining = [k for k in order if state[k] != old[k]]
        for k in [None, *remaining]:
            if k is not None:
                state[k] = old[k]
            winner = next(t for copy in (PRIMARY, BACKUP) for t in (old, new)
                          if all(state[i] == t[i] for i in copy))
            simulate(state, winner)
        require(state == old, "incomplete inverse")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rehearse", action="store_true", help="repeat the whole-block QEMU cases")
    args = parser.parse_args()
    old, new = check_seal()
    print("IYC2 sealed pair OK | 24 + 12 + 12 GiB | 256 MiB | 46795231 blocks")
    if args.rehearse:
        with LOCK.open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with tempfile.TemporaryDirectory(dir=LAB) as scratch:
                rehearse(old, new, Path(scratch))
        print("QEMU OK | 10 cuts | 15 inverse states | 10/12 repair faults mixed")
    print("H0 only | device HOLD")


if __name__ == "__main__":
    main()
