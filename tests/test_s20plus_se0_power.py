import importlib.util
from pathlib import Path
import sys
import unittest

source = Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s20plus_y2q_h0/se0-power/wire.py"
spec = importlib.util.spec_from_file_location("power_wire_test", source)
wire = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = wire
spec.loader.exec_module(wire)

class PowerReport(unittest.TestCase):
    def setUp(self):
        self.q = wire.Query.fresh(b"a" * 32)
        self.prefix = self.q.packet().replace(b" Q ", b" R ")[:-1] + b" G3 "
        self.row = b"09010000,04030205,00000002,04000000,01000000,0300005f"

    def frame(self, a, b):
        return self.prefix + b"5000," + a + b" 14000," + b + b"\n"

    def test_supply_and_child_are_independent(self):
        first = self.row.replace(b"04000000,01000000,0300005f",b"03000205,00000000,00000000")
        report = self.q.decode(self.frame(first,self.row))
        self.assertEqual(report["early"]["rsc"], {"phase":"command_db","result":-517})
        self.assertEqual(report["early"]["pd_child"], {"phase":"unseen"})
        self.assertEqual(report["at_request"]["rpmhpd"], {"phase":"register_provider","result":-95})
        self.assertEqual(report["at_request"]["binding"]["supplier"], "power_controller")

    def test_missing_and_impossible(self):
        missing = self.row.replace(b"01000000",b"ffffffff")
        self.assertEqual(self.q.decode(self.frame(self.row,missing))["state"], "power_partial")
        for old, new in ((b"0300005f",b"03000000"),(b"04000000",b"0300005f"),
                         (b"04000000",b"04000005"),(b"0300005f",b"02000005"),(b"0300005f",b"01000000"),
                         (b"0300005f",b"02000000"),(b"01000000",b"00000000"),
                         (b"04000000",b"04010000")):
            with self.subTest(new=new), self.assertRaises(ValueError):
                self.q.decode(self.frame(self.row,self.row.replace(old,new)))

    def test_build_and_usb_identity(self):
        frame = self.frame(self.row,self.row)
        fields = dict(cue_ms=2, confirmed_ms=5, sent_ms=7, received_ms=8,
                      first_generation="first", query_generation="new", reply_generation="new")
        self.assertEqual(wire.compare_with_host(self.q,frame,**fields)["state"], "power_observed")
        for changes in (dict(reply_generation="first"),dict(confirmed_ms=9)):
            with self.assertRaises(ValueError):
                wire.compare_with_host(self.q,frame,**(fields | changes))
        with self.assertRaises(ValueError):
            wire.Query.fresh(self.q.build).decode(frame)
