"""No device or lease. Exercise the held catalog, time bounds and VM evidence."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PLATFORM = ROOT/"workspace/public/src/platform"
with patch.object(sys, "path", [str(PLATFORM/"controllers/fyg8_attended"),
                               str(PLATFORM/"soak12h"), *sys.path]), patch.dict(sys.modules):
    import attended
    import qualify_ram
    import timeline

reg = attended.m4.attended_registry


class Pending(unittest.TestCase):
    def test_no_launch(self):
        for mode in ("prepare", "inspect", "verify-readiness"):
            buf = io.StringIO()
            with patch.object(sys, "argv", ["attended.py", mode, "--study", reg.SOAK_ID]), \
                    patch.object(attended, "prepare", side_effect=AssertionError), \
                    patch.object(attended, "inspect", side_effect=AssertionError), \
                    contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as exit_code:
                attended.main()
            self.assertEqual(exit_code.exception.code, 2)
            status = json.loads(buf.getvalue())
            self.assertEqual(status["state"], "PENDING_CONTRACT")
            self.assertFalse(status["authority"])
            self.assertEqual(status["device_actions"], 0)
        with patch.object(attended, "verify_bridge", side_effect=AssertionError), self.assertRaises(ValueError):
            attended.registration(reg.SOAK_ID)

    def test_held_catalog_is_not_an_activation_switch(self):
        row = reg.read(ROOT/reg.SOAK_CATALOG)
        for key, bad in (("target", "other"), ("after", row["station"]), ("station", row["after"]),
                         ("seal", "ab"*32), ("previous", "aa"*32), ("ap", row["after"]),
                         ("state", "READY"), ("grant_seconds", 2100), ("grant_seconds", 46500.0),
                         ("duration_seconds", 43201)):
            with self.subTest(key=key), patch.object(reg, "read", return_value=dict(row, **{key: bad})), \
                    self.assertRaises(ValueError):
                reg.pending_soak(attended.m4.LINK02, attended.m4.LISTENER)

    def test_grant_headroom(self):
        old = timeline.estimate(45900, 0, 104)
        new = timeline.estimate(46500, 0, 104, grant=46500)
        self.assertEqual((old["spare"], new["spare"]), (353, 953))
        self.assertEqual((new["normal"], new["late_reset"]), (44570, 45547))
        self.assertFalse(new["device_authority"])
        self.assertFalse(timeline.estimate(46500, 3600, 104, grant=46500)["fits"])
        self.assertFalse(timeline.estimate(2100, 0, 104, grant=46500)["fits"])
        with self.assertRaises(ValueError):
            timeline.estimate(90000, 0, 104, grant=90000)

    def test_vm_receipts(self):
        cases = [f"RAM_CASE {i} {int(i==0)}" for i in range(22)]
        def raw(stamp=60000, values=cases):
            return ("\n".join([f"RAM_SWITCH {stamp}", *values, "RAM_DONE 22"])+"\n").encode()
        self.assertEqual(qualify_ram.verify(raw(), False)["refusals"], 21)
        for bad in (raw(59999), raw(105000), raw(values=cases[:-1]), raw(values=cases+cases),
                    raw(values=cases[:1]+["RAM_CASE 1 1"]+cases[2:]), raw()+b"RAM_FAIL 42\n"):
            with self.assertRaises(ValueError):
                qualify_ram.verify(bad, False)


if __name__ == "__main__":
    unittest.main()
