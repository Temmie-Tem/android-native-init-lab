"""Host-only controls for independent live ACM and first-return GPIO evidence."""
from pathlib import Path
import struct
import sys
import unittest

SRC = Path(__file__).resolve().parents[1]/"workspace/public/src/mainline/s20plus_y2q_h0"
sys.path.insert(0, str(SRC))
import tlmm_live_h0 as live
from tlmm_gpio_h0 import digest

KEY = "11" * 16
OLD = "5e7ad80b2e173bd30afe3f2a1e1be471"
BANNER = f"\nS20PLUS_Y2Q_MAINLINE_V1 id={KEY} pid=1 stage=ACM_READY\n".encode()
LINE = f"\nY2Q5 {KEY} 7bb\n".encode()


def make_window(key, gpio, flush):
    head = live.frames(key)["fixed_anchor"]
    mac = digest(head[24:40], bytes.fromhex(key))
    data = b"TLW2" + struct.pack("<5I",1,0,gpio << 25,flush,0)
    return head + bytes(80) + data + digest(data, mac) + bytes(40)


def scan(source):
    return live.return_snapshot(source.ljust(2097136, b"."), KEY)


class Live(unittest.TestCase):
    def test_live_frame(self):
        def decode(stream):
            return live.acm(stream, "y2q-"+KEY, KEY)
        self.assertEqual(decode(BANNER+LINE), live.report(0x7bb))
        self.assertEqual(decode(BANNER+LINE.replace(b"7bb",b"047")), live.report(0x047))
        for incomplete in (BANNER, LINE, BANNER+LINE[:-1]):
            self.assertIsNone(decode(incomplete))
        for bad in (BANNER+LINE.replace(b"7bb",b"73b"), BANNER+LINE.replace(b"7bb",b"2bb"),
                    BANNER+LINE+LINE.replace(KEY.encode(),b"2"*32),
                    LINE.replace(b"7bb",b"047")+BANNER+LINE, BANNER+LINE+LINE.replace(b"7bb",b"zzz"),
                    bytes(513)):
            with self.assertRaises(ValueError):
                decode(bad)
        with self.assertRaises(ValueError):
            live.acm(BANNER+LINE, "y2q-"+OLD, KEY)

    def test_window_provenance(self):
        first = make_window(KEY,7,27)
        second = make_window(KEY,0,187)
        historical = make_window(OLD,7,187)
        facts = scan(first+historical+second)
        self.assertEqual(facts["historical_windows"],1)
        self.assertEqual(facts["windows"],[[live.report(0x71b)],[live.report(0x0bb)]])
        self.assertEqual(scan(b"ordinary log")["windows"],[])
        torn = bytearray(first)
        torn[198] ^= 1
        self.assertEqual(scan(torn),dict(windows=[[]],historical_windows=0,torn_slots=1))
        for malformed in (first*257,historical+b"TLP2", make_window("aa"*16,7,187),
                          make_window(KEY,4,27), first[:-4]+b"TLP2"):
            with self.assertRaises(ValueError):
                scan(malformed)
        with self.assertRaises(ValueError):
            live.return_snapshot(b"", KEY)
