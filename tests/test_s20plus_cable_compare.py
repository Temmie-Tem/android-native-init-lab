import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location("cable_compare_wire",
    ROOT/"workspace/public/src/mainline/s20plus_y2q_h0/cable-compare/wire.py")
wire=importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name]=wire
SPEC.loader.exec_module(wire)


class CableCompare(unittest.TestCase):
    def setUp(self):
        self.q=wire.Query.fresh(b"a"*32)
        self.prefix=b"\nY2QC R "+self.q.build+b" "+self.q.nonce+b" "
        self.rows=b"1000,N,081,001,03f 4000,N,000,000,000 7000,D,081,001,009 7500,C,081,001,009"

    def test_fresh_four_phases(self):
        data=self.prefix+b"2 9000 C "+self.rows+b"\n"
        self.assertEqual([r["control1"] for r in self.q.decode(data)["observations"]],[63,0,9,9])
        with self.assertRaises(ValueError):
            wire.Query.fresh(self.q.build).decode(data)

    def test_partial_missing_and_time_bounds(self):
        self.assertIsNone(self.q.decode(self.prefix+b"0 55555 C 5000,N,100,100,100\n")["observations"][0]["control1"])
        for sample in [b"2 2010 C 1000,N,081,001,03f",b"0 56000 C 1000,N,100,100,009",
                       b"2 56000 C 1000,N,081,001,03f 1250,N,000,000,000",
                       b"2 56000 C 1000,N,000,000,000 1500,N,000,000,000"]:
            with self.assertRaises(ValueError):
                self.q.decode(self.prefix+sample+b"\n")

    def test_inconsistent_reconnection(self):
        for old,new in [(b"000,000,000",b"081,001,009"),(b"7500,C",b"7500,N"),
                        (b"7000,D",b"4250,D"),(b"081,001,009",b"081,000,009")]:
            with self.assertRaises(ValueError):
                self.q.decode(self.prefix+b"2 9000 C "+self.rows.replace(old,new)+b"\n")

    def test_host_join_requires_a_new_generation_and_cued_edges(self):
        frame=self.prefix+b"2 9000 C "+self.rows+b"\n"
        subject=dict(cue_ms=12000,confirmed_ms=18000,sent_ms=19000,received_ms=19010,
                     first_generation="pre",query_generation="returned",reply_generation="returned")
        compare=lambda **changes:wire.compare_with_host(self.q,frame,**(subject|changes))["state"]
        self.assertEqual(compare(),"three_phases_timing_compatible")
        self.assertEqual(compare(cue_ms=14005),"edge_timing_unproved")
        self.assertEqual(compare(confirmed_ms=16000),"edge_timing_unproved")
        with self.assertRaises(ValueError):
            compare(first_generation=None)
        self.assertEqual(compare(first_generation=None,baseline_vacant_witnessed=True),
                         "three_phases_timing_compatible")
        no_baseline=frame.replace(b"1000,N,081,001,03f",b"1000,N,100,100,100")
        self.assertEqual(wire.compare_with_host(self.q,no_baseline,**subject)["state"],"initial_cable_power_unproved")
        with self.assertRaises(ValueError):
            compare(reply_generation="other")
        with self.assertRaises(ValueError):
            compare(first_generation="returned")
