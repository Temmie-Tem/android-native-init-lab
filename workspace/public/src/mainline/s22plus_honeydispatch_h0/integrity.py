"""Guest-side counts and hashes only. Never echo request contents."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import struct

logs = Path("/srv/HoneyDispatch/storage/logs")
root = Path("/var/log/hd")
pcap = Path("/var/lib/hdpcap")


def records(path):
    counts = Counter()
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        for line in stream:
            try:
                assert isinstance(json.loads(line), dict)
                counts["ok"] += 1
            except (ValueError, AssertionError):
                counts["bad"] += 1
            if not line.endswith(b"\n"):
                counts["partial"] += 1
    return counts


def packets(path):
    count = 0
    with path.open("rb") as f:
        header = f.read(24)
        if len(header) != 24 or header[:4] != bytes.fromhex("d4c3b2a1"):
            return {"bad_header": True}
        while h := f.read(16):
            if len(h) != 16:
                return {"packets": count, "partial": True}
            n = struct.unpack("<IIII", h)[2]
            if n > 262144 or len(f.read(n)) < n:
                return {"packets": count, "partial": True}
            count += 1
    return {"packets": count}


if __name__ == "__main__":
    for cat in ("ingest", "archive"):
        files = sorted((logs / cat).glob("*.jsonl"))
        print(cat, len(files), sum((records(f) for f in files), Counter()))
    # File names change when the archiver seals a segment. Compare record bytes.
    digests = sorted(sha256(line).digest() for f in logs.rglob("*.jsonl")
                     for line in f.open("rb"))
    print("application records", len(digests), sha256(b"".join(digests)).hexdigest())
    for canary in sorted(logs.parent.glob("power-*")):
        data = canary.read_bytes()
        n = len(data) // 4096
        prefix = 0
        for i in range(n):
            expected = f"{i:08d}".encode() + b"X" * 4087 + b"\n"
            if data[i*4096:(i+1)*4096] != expected:
                break
            prefix += 1
        print(canary.name, n, "valid prefix", prefix, "partial bytes", len(data) % 4096)
    for file in sorted(root.glob("access.log*")):
        print(file.name, file.stat().st_size, records(file))
    for file in sorted(pcap.glob("ring*")):
        print(file.name, file.stat().st_size, packets(file))
    for file in Path("/hdstore").rglob("body.bin"):
        print("fixture", sha256(file.read_bytes()).hexdigest())
    with sqlite3.connect("file:/hdstore/queue.db?mode=ro", uri=True) as db:
        print("queue", db.execute("pragma integrity_check").fetchall())
        print("status", db.execute("select status,count(*) from url_queue group by status").fetchall())
