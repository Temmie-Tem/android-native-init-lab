"""Synthetic diagnostic packets only, no sockets or live identities."""
import hmac
import os
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch
import uuid

HERE = Path(__file__).resolve().parents[1]/"workspace/public/src/platform/load72_h0"
with patch.object(sys, "path", [str(HERE), *sys.path]):
    import load72 as meter

KEY = os.urandom(32)
BOOT = str(uuid.uuid4()).encode()
SLAB = (b"slabinfo - version: 2.1\n# name columns\n"
        b"TCP 10 13 2368 13 8 : tunables 0 0 0 : slabdata 1 1 0\n")


def packet(payload=SLAB, seq=1, stamp=100, elapsed=0, slab=64, kind=b"SL72"):
    head = meter.HEADER.pack(kind, BOOT, seq, stamp, elapsed, slab, 0, len(payload))
    return head+payload+hmac.digest(KEY, head+payload, "sha256")


def phases(**replace):
    records = []
    for i, (direction, workers) in enumerate(meter.STEPS, 1):
        stamp = i*4050
        fields = dict(direction=direction, workers=workers, ms=4000, reason=0, zone=40000, cell=31000,
                      attempts=5 if direction else 0, whole=4 if direction else 0, gap=900 if direction else 0,
                      block0=int(workers>0), block1=int(workers>1), cpu0=1000*int(workers>0),
                      cpu1=1000*int(workers>1), tail=0, longest=60 if workers else 0, gauge=stamp-10)
        if i == 5:
            fields.update(replace)
        records.append(packet(struct.pack("<16I", *fields.values()), i, stamp, 4050, 0, b"LD72"))
    return b"".join(records)


class Slab(unittest.TestCase):
    def test_top_growth_shrink_creation_and_remainder(self):
        now = meter.caches(SLAB)
        self.assertEqual(now["TCP"], (32, 23680))
        before = {str(i): (4, 10) for i in range(10)}
        diff = meter.changes(before, now, -4)
        self.assertEqual(diff["top8"][0], ("TCP", 32, 23680))
        self.assertEqual(diff["other_kib"], -12)
        self.assertEqual(diff["residual_kib"], 4)
        self.assertEqual(meter.changes(now, now, 0)["top8"], [])

    def test_bad_cache_rows(self):
        for data in (SLAB[:-1], SLAB.replace(b"2.1", b"2.0"), SLAB + SLAB.splitlines(True)[2],
                     SLAB.replace(b"10 ", b"14 "), SLAB.replace(b"slabdata", b"x")):
            with self.assertRaises(ValueError):
                meter.caches(data)

    def test_authentication_and_extent(self):
        frame = packet()
        for raw, key, boot in ((frame, os.urandom(32), BOOT), (frame, KEY, BOOT[::-1]),
                               (frame[:-1], KEY, BOOT), (frame+b"x", KEY, BOOT),
                               (frame.replace(b"TCP", b"UDP"), KEY, BOOT),
                               (packet(b"x"*(meter.MAX_SLAB+1)), KEY, BOOT)):
            with self.assertRaises(ValueError):
                list(meter.frames(raw, key, boot, b"SL72"))

    def test_gap_duplicate_wrong_schedule_or_time_reversal(self):
        for other in (packet(seq=241), packet(), packet(seq=121, elapsed=3605001),
                      packet(seq=121, stamp=99, elapsed=3600000)):
            with self.assertRaisesRegex(ValueError, "chronology|schedule"):
                meter.slab_series(packet()+other, KEY, BOOT)

    def test_full_schedule_only(self):
        stream = b"".join(packet(seq=1+120*i, elapsed=i*3600000, stamp=100+i) for i in range(73))
        self.assertEqual(meter.slab_series(stream, KEY, BOOT)[-1]["seq"], 8641)
        with self.assertRaises(ValueError):
            meter.slab_series(stream[:-len(packet())], KEY, BOOT)


class Load(unittest.TestCase):
    def test_phase_counts_exclude_late_body(self):
        rows = meter.load_series(phases(), KEY, BOOT, "load")
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[0]["mbps"], 8.388608)
        self.assertEqual(rows[3]["attempts"], 0)

    def test_incomplete_corrupt_or_reordered(self):
        raw = phases()
        for data in (raw[:-160], raw[160:], raw[:160]*2, raw[:-1], raw.replace(b"LD72", b"SL72")):
            with self.assertRaises(ValueError):
                meter.load_series(data, KEY, BOOT, "load")

    def test_authenticated_failures_cannot_pass(self):
        for fields in (dict(zone=65000), dict(cell=42000), dict(gauge=0), dict(reason=1),
                       dict(cpu1=0), dict(longest=1000), dict(gap=5000), dict(whole=2, attempts=2),
                       dict(ms=300000), dict(direction=2), dict(workers=1), dict(attempts=100001)):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                meter.load_series(phases(**fields), KEY, BOOT, "load")


if __name__ == "__main__":
    unittest.main()
