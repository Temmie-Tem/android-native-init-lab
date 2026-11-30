import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s22plus_wifi_h0"))
from stock_link_startup import INITIAL, MARKERS, RADIO, collect, read_capture, summarize


def fixture():
    markers = {label: name for name, label in MARKERS.items()}
    return [f"[  18.{i:06d}] ".encode() + markers[k] + b"\n" for i, k in enumerate(INITIAL + RADIO)]


class StockLinkStartupTest(unittest.TestCase):
    def test_two_pass_startup_and_overlapping_sources(self):
        lines = fixture()
        colored = [b"\x1b[32m" + line.rstrip() + b"\x1b[0m\n" for line in lines]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "example.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr("dumpstate.txt", b"------ section ------\n" + b"".join(colored))
            result = summarize([read_capture(path), collect(lines)])
        self.assertEqual(result["distinct_sequences"], {"initial": 1, "radio": 1, "both": 1})
        self.assertEqual(result["firmware_release_to_banner"]["median_us"], 1)

    def test_missing_or_cross_boundary_phase(self):
        lines = fixture()
        for interruption in ([b"------ next ------\n"], [b"[  0.000001] unrelated\n"]):
            with self.subTest(interruption=interruption):
                separate = collect(lines[:len(INITIAL)] + interruption + lines[len(INITIAL):])
                self.assertFalse(separate["both"])
                self.assertTrue(separate["initial"] and separate["radio"])
        tied = lines[-1].replace(b"18.000017", b"18.000016")
        for ending in ([lines[-1]], [lines[-3], lines[-2], lines[-1]], [lines[-2], tied]):
            with self.subTest(ending=ending):
                broken = summarize([collect(lines[:-2] + ending)])
                self.assertEqual(broken["distinct_sequences"], {"initial": 1, "radio": 0, "both": 0})
                self.assertIsNone(broken["radio_flr_duration"])


if __name__ == "__main__":
    unittest.main()
