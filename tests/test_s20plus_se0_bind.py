import importlib.util
from pathlib import Path
import sys
import unittest

source=Path(__file__).resolve().parents[1]/"workspace/public/src/mainline/s20plus_y2q_h0/se0-bind/wire.py"
spec=importlib.util.spec_from_file_location("se0_binding_test_wire",source)
wire=importlib.util.module_from_spec(spec);sys.modules[spec.name]=wire;spec.loader.exec_module(wire)


class BindingEvidence(unittest.TestCase):
    def setUp(self):
        self.q=wire.Query.fresh(b"b"*32)
        self.prefix=self.q.packet().replace(b" Q ",b" R ")[:-1]+b" G2 "

    def decode(self,early=b"09010000,04020205,00000002",late=b"09010000,06000016,00000002"):
        return self.q.decode(self.prefix+b"5000,"+early+b" 25000,"+late+b"\n")

    def test_registration_and_supplier(self):
        r=self.decode()
        self.assertEqual(r["early"]["binding"],dict(phase="suppliers",result=-517,supplier="gcc"))
        self.assertEqual(r["at_request"]["binding"],dict(phase="pinctrl",result=-22))
        self.assertEqual(r["early"]["creation"]["resource"],"expected_0x980000_0x4000")
        self.assertEqual(self.decode(late=b"ffffffff,ffffffff,ffffffff")["state"],"binding_partial")
        self.assertEqual(self.decode(early=b"0801ffff,00000000,00000000")["state"],"binding_observed")
        self.assertEqual(self.decode(early=b"ffffffff,ffffffff,ffffffff")["state"],"binding_partial")

    def test_refusals(self):
        for early,late in [
                (b"09010000,00000000,00000000",b"00000000,00000000,00000000"),
                (b"09010000,00000000,00000000",b"09020000,00000000,00000000"),
                (b"09010000,04000005,00000002",b"09010000,00000000,00000000"),
                (b"09010000,04000205,00000002",b"09010000,00000000,00000000"),
                (b"09010000,06010205,00000002",b"09010000,00000000,00000000"),
                (b"09000005,00000000,00000000",b"00000000,00000000,00000000"),
                (b"09010000,00000000,00000003",b"09010000,00000000,00000000")]:
            with self.subTest(early=early,late=late),self.assertRaises(ValueError):
                self.decode(early,late)

    def test_host_binding(self):
        packet=self.prefix+b"5000,09010000,04010205,00000002 7500,09010000,0b000205,00000002\n"
        fields=dict(cue_ms=1,confirmed_ms=2,sent_ms=3,received_ms=4,first_generation=None,
                    query_generation="new",reply_generation="new",baseline_vacant_witnessed=True)
        self.assertEqual(wire.compare_with_host(self.q,packet,**fields)["state"],"binding_observed")
        for changes in (dict(reply_generation="old"),dict(first_generation="new"),dict(baseline_vacant_witnessed=False)):
            with self.assertRaises(ValueError):wire.compare_with_host(self.q,packet,**(fields|changes))
        with self.assertRaises(ValueError):wire.Query.fresh(self.q.build).decode(packet)
