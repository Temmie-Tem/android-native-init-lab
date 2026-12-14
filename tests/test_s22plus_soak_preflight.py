"""Offline negative cases for the isolated timer/HTTP rehearsal and drift study."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src"
sys.path.insert(0, str(SRC))
from mainline.s22plus_soak_h0 import cadence
from mainline.s22plus_soak_h0 import preflight as vm
from s22plus_native_records_v3 import SessionError, pin, read, publish, verify


class GaugeTiming(unittest.TestCase):
    def test_no_drift(self):
        old, aligned = cadence.project([5_000_000_000], 0)
        self.assertEqual(old, aligned)
        self.assertEqual(len(old), 541)
        self.assertEqual(aligned[-1], 32_400_000_000_000)

    def test_accumulation_does_not_change_slot_count(self):
        old, aligned = cadence.project([5_022_000_000], 0)
        self.assertEqual(len(aligned), 541)
        self.assertEqual(sum(t > 32_442_000_000_000 for t in old), 2)
        self.assertLessEqual(abs(aligned[-1]-32_400_000_000_000), 3_000_000_000)
        self.assertTrue(all(55*cadence.NS <= b-a < 65*cadence.NS
                            for a,b in zip(aligned,aligned[1:])))

    def test_read_start_is_separate_from_ack(self):
        n = cadence.NS
        self.assertIsNone(cadence.guarded_stamp(56*n, 0, 1, 0))
        # Only 54.9 s have elapsed since the last actual read.
        start, hold = cadence.guarded_stamp(117*n, 62_100_000_000, 2, 0)
        self.assertEqual(hold, 100_000_000)
        self.assertEqual(start, 117_100_000_000)
        with self.assertRaises(ValueError):
            cadence.guarded_stamp(117*n, 62_100_000_000, 2, 1_900_000_000)
        with self.assertRaises(ValueError):
            cadence.guarded_stamp(123*n, 58*n, 2, 0)
        with self.assertRaises(ValueError):
            cadence.guarded_stamp(60*n, 0, 1, -1)

    def test_alternating_delay_survives_a_long_schedule(self):
        gaps = [5_009_000_000]
        _, old = cadence.project(gaps,0)
        early = []
        for parity in (0,1):
            missed, shortest, longest, hold = cadence.stress(gaps,old,0,1000,parity)
            self.assertGreaterEqual(shortest, 55*cadence.NS)
            self.assertLess(longest, 65*cadence.NS)
            self.assertLess(hold, cadence.NS)
            early.append(missed)
        self.assertTrue(any(early))

    def test_no_catchup(self):
        ns = cadence.NS
        self.assertFalse(cadence.choose(57*ns, 0, 1))
        self.assertTrue(cadence.choose(60*ns, 0, 1))
        for args in ((65*ns,0,1), (63*ns+1,0,1), (0,0,1), (1,0,541)):
            with self.assertRaises(ValueError):
                cadence.choose(*args)
        for seq in ([], [0], [-1], [8*ns], [5*ns,9*ns]):
            with self.assertRaises(ValueError):
                cadence.project(seq,0)


class OfflineTrial(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.path = Path(self.td.name)/"samples"
        self.boot = b"00000000-0000-4000-8000-000000000001"
        self.rows = [f"P9 timer {n}" for n in range(8)] + ["P9 early", "P9 verified", "P9 switched"]
        self.digest = hashlib.sha256(self.boot + b"\n" + b"Z"*(65536-37)).digest()

    def test_private_consumption_exclusive(self):
        self.assertTrue(vm.consume(self.path,self.boot))
        self.assertFalse(vm.consume(self.path,b"second"))
        self.assertEqual(self.path.read_bytes(),hashlib.sha256(self.boot).digest())

    def test_never_create_taps_in_current_network(self):
        with mock.patch.dict("os.environ", {"OLD_NET":vm.os.readlink("/proc/self/ns/net")}), \
                mock.patch.object(vm.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "isolation"):
                vm.isolated()
            run.assert_not_called()

    def test_timer_order_and_stall_floor(self):
        rows = self.rows + ["P9 guardian CONTROL_OR_TIMER 10000"]
        self.assertEqual(vm.evaluate("L",rows,self.boot,self.path,2,8.01)["work"],"none")
        for trace,elapsed in [(rows,7), (rows,12), (rows + ["P9 ERROR 0 0"],8),
                              (rows[1:],8), (rows + ["P9 switched"],8),
                              (rows[:9] + [rows[10],rows[9]] + rows[11:],8)]:
            with self.assertRaises(ValueError):
                vm.evaluate("L",trace,self.boot,self.path,2,elapsed)

    def test_refusal_and_drop_are_distinct(self):
        refused = self.rows[:9] + ["P9 refused","P9 guardian CONTROL_OR_TIMER 3000"]
        self.assertFalse(vm.evaluate("X",refused,self.boot,self.path,2,.1)["consumed"])
        with self.assertRaises(ValueError):
            vm.evaluate("X",self.rows + refused[-1:],self.boot,self.path,2,.1)
        broken = self.rows + ["P9 work CONTROL_FAIL 10002 900 3 0",
                              "P9 guardian CONTROL_OR_TIMER 12345"]
        self.assertEqual(vm.evaluate("H",broken,self.boot,self.path,3,10.03)["control_responses"],1)
        with self.assertRaises(ValueError):
            vm.evaluate("H",broken,self.boot,self.path,2,10.03)

    def test_early_loss_must_not_retire_late_case(self):
        trace = self.rows + ["P9 progress 154 825410", "P9 work CONTROL_FAIL 773050 800 155 1",
                             "P9 guardian CONTROL_OR_TIMER 833440"]
        self.assertEqual(vm.evaluate("D",trace,self.boot,self.path,155,773.06)["control_responses"],153)
        for trace2 in [trace[:-3]+trace[-2:], [s.replace("825410","824990") for s in trace],
                       [s.replace("773050","770000") for s in trace],
                       [s.replace("155 1","155 0") for s in trace]]:
            with self.assertRaises(ValueError):
                vm.evaluate("D", trace2, self.boot, self.path, 155, 773.06)

    def test_missing_long_proof(self):
        # A shorter trace with a success label cannot qualify as the boundary fixture.
        trace = self.rows + ["P9 meter 1 10 10 10 10", "P9 guardian END_REQUEST 93000",
                             "P9 work NORMAL 90000 60 19 0"]
        with self.assertRaises(ValueError):
            vm.evaluate("B",trace,self.boot,self.path,19,90.05)

    def check_web(self, records, trace):
        self.path.write_bytes(b"".join(records))
        return vm.evaluate("N",trace,self.boot,self.path,19,90.05)

    def test_verified_body_identity_and_timing(self):
        trace = self.rows + ["P9 meter 1 10 10 10 10", "P9 guardian END_REQUEST 93000",
                             "P9 work NORMAL 90000 60 19 0"]
        records = [vm.http.LAN_ROW.pack(t,t+1,t+100,1000,self.digest)
                   for t in range(1,87_000_000_000,250_000_000)]
        self.assertEqual(self.check_web(records, trace)["bodies"],348)
        for broken in (records[:-10], records[:4]+records[10:], records[:2]+records,
                       records[:-1]+[records[-1][:-1]+b"!"],
                       records[:-1]+[vm.http.LAN_ROW.pack(1,1,2,1,self.digest)]):
            with self.assertRaises(ValueError):
                self.check_web(broken, trace)
        with self.assertRaises(ValueError):
            self.check_web(records, trace[:-1]+["P9 work NORMAL 89999 60 19 0"])


class StorageEnvelope(unittest.TestCase):
    """Exercise existing receipt primitives only, with generated in-memory times."""

    def test_bounded_pages_and_missing_or_mixed_records(self):
        row = vm.http.LAN_ROW
        size, period, length, width = 65536, 250_000_000, (32410+18)*4, 240
        digest = hashlib.sha256(b"fixture only").digest()
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d).resolve()
            full = folder/"full.bin"
            # No actual HTTP traffic or multi-gigabyte body files.
            with full.open("xb") as stream:
                for k in range(length):
                    start = 1+k*period
                    stream.write(row.pack(start, start+2, start+500_000, 1000, digest))
            self.assertEqual(full.stat().st_size, 7523296)
            with self.assertRaises(SessionError):
                pin(full, maximum=row.size*vm.http.LAN_LIMIT)
            pages = []
            with full.open("rb") as stream:
                while data := stream.read(row.size*width):
                    f = folder/f"page-{len(pages):04}.bin"
                    with f.open("xb") as page:
                        page.write(data)
                    pages.append(pin(f))
            manifest = publish(folder/"index.json", pages)
            self.assertEqual(len(pages), 541)

            def count(index):
                self.assertEqual(len(index),len(pages))
                n = 0
                for j,receipt in enumerate(index):
                    f = verify(receipt)
                    self.assertEqual(f, folder/f"page-{j:04}.bin")
                    for begin,conn,end,port,value in row.iter_unpack(f.read_bytes()):
                        self.assertEqual(begin, 1 + n*period)
                        self.assertTrue(begin < conn < end and port and value==digest)
                        n += 1
                self.assertEqual(n,length)
                return n*size

            index = read(verify(manifest))
            self.assertEqual(count(index), length*size)
            self.assertGreater(length*size, 2**32)
            with self.assertRaises(AssertionError):
                count(index[:-1])
            with self.assertRaises(AssertionError):
                count(index[:3]+[index[2]]+index[4:])
            Path(index[-1]["path"]).write_bytes(b"partial")
            with self.assertRaises(SessionError):
                verify(index[-1])


if __name__ == "__main__":
    unittest.main()
