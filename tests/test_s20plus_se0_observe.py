"""SE0 wire evidence from two epochs and confirmed-return admission."""
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location("s20_se0_test_wire",ROOT/"workspace/public/src/mainline/s20plus_y2q_h0/se0-observe/wire.py")
wire=importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name]=wire
SPEC.loader.exec_module(wire)

class SE0Observation(unittest.TestCase):
    def setUp(self):
        self.q=wire.Query.fresh(b"a"*32)
        self.prefix=self.q.packet().replace(b" Q ",b" R ")[:-1]+b" G1 "
        self.early=b"5000,03000000,05000205,0,0"
        self.late=b"25000,03000000,0c030000,8,0"

    def frame(self,early=None,late=None):
        return self.prefix+(early or self.early)+b" "+(late or self.late)+b"\n"

    def test_deferred_then_registered(self):
        v=self.q.decode(self.frame())
        self.assertEqual(v["state"],"se0_observed")
        self.assertEqual(v["early"]["driver"]["result"],-517)
        self.assertEqual(v["at_request"]["path"],"opened")

    def test_probe_words_and_open_errors(self):
        for w,phase in [(b"08ff0013","protocol_rejected"),(b"09030013","fifo_disabled"),
                        (b"0d030013","fifo_changed"),(b"0700ffff","protocol_read"),(b"00000000","not_entered")]:
            result=self.q.decode(self.frame(late=b"25000,03000000,"+w+b",0,0"))
            self.assertEqual(result["at_request"]["driver"]["phase"],phase)
        for value in (b"1,2",b"2,0",b"3,2",b"4,0",b"5,13",b"6,5",b"7,0",b"8,0"):
            self.q.decode(self.frame(late=b"25000,03000000,0c030000,"+value))
        self.assertEqual(self.q.decode(self.frame(late=b"25000,ffffffff,ffffffff,0,0"))["state"],"se0_partial")

    def test_inconsistent_words(self):
        for row in [b"4999,03000000,00000000,0,0",b"120000,03000000,00000000,0,0",
                    b"25000,01000000,00000000,0,0",b"25000,03000000,07000005,0,0",
                    b"25000,03000000,01000005,0,0",b"25000,03000000,09030016,0,0",
                    b"25000,03000000,0d030000,0,0",b"25000,03000000,08030013,0,0",
                    b"25000,03000000,0c030000,0,0",b"25000,03000000,0c030010,8,0",
                    b"25000,03000000,0c030000,5,0"]:
            with self.subTest(row=row),self.assertRaises(ValueError):
                self.q.decode(self.frame(late=row))

    def test_replay_generation_and_deadline(self):
        frame=self.frame()
        args=dict(cue_ms=1,confirmed_ms=2,sent_ms=3,received_ms=4,first_generation="a",
                  query_generation="b",reply_generation="b")
        self.assertEqual(wire.compare_with_host(self.q,frame,**args)["state"],"se0_observed")
        for change in [dict(first_generation="b"),dict(reply_generation="c"),dict(confirmed_ms=5),dict(first_generation=None)]:
            with self.assertRaises(ValueError):
                wire.compare_with_host(self.q,frame,**(args|change))
        for key in [wire.Query.fresh(self.q.build),wire.Query(b"b"*32,self.q.nonce)]:
            with self.assertRaises(ValueError):
                key.decode(frame)
