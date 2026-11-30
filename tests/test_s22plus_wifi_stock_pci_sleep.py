import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workspace/public/src/mainline/s22plus_wifi_h0"))
from stock_pci_sleep import STAGES, WAKE_HEADER, collect, summarize


def line(us, msg):
    return b"[%d.%06d]I[0: worker: 1] %s\n" % (us // 1_000_000, us % 1_000_000, msg)


def source(name, active_ms=1):
    return b"PM: %s: active_count(1), active_time(%d), total_time(22)" % (name, active_ms)


def cycle(rows):
    # RC0 reset is held from 400 to 200000 microseconds on this fixture.
    times = (10, 100, 200, 300, 400, 200000, 200100, 200200, 200300)
    messages = list(STAGES)
    messages[-1] = b"dhd_runtimepm_state : " + messages[-1]
    trace = [line(t, msg) for t, msg in zip(times, messages)]
    return trace[:5] + rows + trace[5:]


class StockPciSleepTest(unittest.TestCase):
    def test_shared_report_deduplication(self):
        rows = [line(500, WAKE_HEADER), line(550, source(b"usb_notify")),
                line(590, source(b"a600000.ssusb"))]
        trace = cycle(rows)
        result = summarize(collect(trace + [b"------ second section ------\n"] + trace))
        self.assertEqual(result["runtime_pm_cycles"], 1)
        self.assertEqual(result["cycles_with_both_usb_sources_active_during_reset"], 1)
        self.assertEqual(result["distinct_active_wake_samples_in_reset"], 1)

    def test_disjoint_inactive_or_outside_reset(self):
        for rows in (
            [line(400, WAKE_HEADER), line(450, source(b"usb_notify")), line(460, source(b"a600000.ssusb"))],
            [line(500, WAKE_HEADER), line(510, source(b"usb_notify")), line(200000, source(b"a600000.ssusb"))],
            [line(500, WAKE_HEADER), line(510, source(b"usb_notify")), line(130000, source(b"a600000.ssusb"))],
            [line(500, WAKE_HEADER), line(510, source(b"usb_notify", 0)), line(520, source(b"a600000.ssusb"))],
            [line(500, WAKE_HEADER), line(510, source(b"usb_notify")), line(520, WAKE_HEADER), line(530, source(b"a600000.ssusb"))],
            [line(500, WAKE_HEADER), line(510, source(b"usb_notify")), line(520, b"other"), line(530, source(b"a600000.ssusb"))],
        ):
            with self.subTest(rows=rows):
                groups, = collect(cycle(rows)).values()
                self.assertEqual(groups, set())

    def test_partial_chains_do_not_cross_section_or_clock_reset(self):
        for divider in ([b"------ new section ------\n"], [line(20, b"clock reset")]):
            with self.subTest(divider=divider):
                self.assertFalse(collect(cycle(divider)))


if __name__ == "__main__":
    unittest.main()
