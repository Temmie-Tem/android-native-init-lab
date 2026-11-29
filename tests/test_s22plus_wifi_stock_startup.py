import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workspace/public/src/mainline/s22plus_wifi_h0"))
from stock_startup import HEADERS, summarize


def trace(*messages):
    return [b"[%d.000000] %s\n" % (second, msg) for second, msg in enumerate(messages, 1)]


RELEASE = b"dhdpcie_bus_download_state: Took ARM out of Reset"
RING = b"dhd_send_d2h_ringcreate ringid: 3 idx: 46 max_h2d: 43"
SEND = b"dhd_send_d2h_ringcreate: sending d2h EDL ring create:"
REPLY = b"dhd_prot_process_d2h_ring_create_complete ring create Response status = 0 ring 3, id 0xfffc"


class StockStartupTest(unittest.TestCase):
    def test_correlates_one_request_and_response(self):
        lines = trace(RELEASE, RING, SEND, REPLY.replace(b"ring 3,", b"ring 4,"),
                      REPLY.replace(b"0xfffc", b"0xfffd"), REPLY, REPLY)
        result, = summarize([HEADERS["current"], *lines], "current")
        self.assertEqual(result["edl_request_us"], 2_000_000)
        self.assertEqual(result["edl_reply_us"], 5_000_000)
        self.assertEqual(result["edl_round_trip_us"], 3_000_000)

    def test_incomplete_or_failed_attempts_remain_incomplete(self):
        lines = trace(RELEASE, RING, SEND, REPLY.replace(b"status = 0", b"status = 1"), REPLY,
                      RING, SEND, RELEASE, REPLY,
                      b"dhdpcie_readshared: addr=0x1234 nvram_csm=0x1234")
        result = summarize([HEADERS["current"], *lines, HEADERS["previous"],
                            *trace(RELEASE, RING, SEND, REPLY)], "current")
        self.assertEqual(result, [{"release_uptime_us": 1_000_000}, {"release_uptime_us": 8_000_000}])


if __name__ == "__main__":
    unittest.main()
