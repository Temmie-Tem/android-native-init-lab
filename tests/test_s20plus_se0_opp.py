import importlib.util
from pathlib import Path
import sys
import unittest

path=Path(__file__).resolve().parents[1]/"workspace/public/src/mainline/s20plus_y2q_h0/se0-opp/wire.py"
spec=importlib.util.spec_from_file_location("se0_opp_wire_test",path)
wire=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=wire
spec.loader.exec_module(wire)

class OppObservation(unittest.TestCase):
    def setUp(self):
        self.q=wire.Query.fresh(b"a"*32)
        self.row=b"09010000,0c000000,00000002,04000000,01000000,03000000,0c030000"
        self.header=self.q.packet().replace(b" Q ",b" R ")[:-1]+b" G4 "

    def frame(self, row, control):
        return self.header+b"5000,"+row+b" 15000,"+row+b" "+control+b"\n"

    def test_registered_read_or_mailbox_gap(self):
        v=self.q.decode(self.frame(self.row,b"013f"))
        self.assertEqual(v["control1"],dict(state="read",value=63))
        self.assertEqual(v["at_request"]["adapter"]["result"],0)
        for code, state in ((b"0003","id_unsupported"),(b"0004","mailbox_not_idle"),
                            (b"0005","command_uncertain"),(b"0006","completion_unproved")):
            self.assertEqual(self.q.decode(self.frame(self.row,code))["control1"],dict(state=state))

    def test_reject_crossed_gate(self):
        for position,value in ((0,b"09020000"),(1,b"0c000002"),(2,b"00000001"),
                               (5,b"0300005f"),(6,b"0c030013")):
            parts=self.row.split(b",");parts[position]=value;row=b",".join(parts)
            self.assertEqual(self.q.decode(self.frame(row,b"0000"))["control1"],dict(state="skipped"))
            with self.assertRaises(ValueError):self.q.decode(self.frame(row,b"0109"))
        for invalid in (b"0000",b"0007",b"0200"):
            with self.assertRaises(ValueError):self.q.decode(self.frame(self.row,invalid))

    def test_unavailable_and_identity(self):
        frame=self.frame(self.row.rsplit(b",",1)[0]+b",ffffffff", b"0000")
        self.assertEqual(self.q.decode(frame)["state"],"opp_partial")
        with self.assertRaises(ValueError):wire.Query.fresh(self.q.build).decode(frame)
        with self.assertRaises(ValueError):self.q.decode(frame.replace(b" G4 ",b" G3 "))
