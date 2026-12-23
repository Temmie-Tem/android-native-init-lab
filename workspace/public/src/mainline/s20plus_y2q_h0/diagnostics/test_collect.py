"""Offline checks against the four QEMU captures. Never invoke the real connector."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import collect


class TestCapture(unittest.TestCase):
    def test_sessions(self):
        for case in ("success", "skip", "stall", "absent"):
            fixture = collect.DEST / ("fast-" + case)
            early = (fixture / "early.out").read_bytes()
            self.assertFalse(collect.summarize(early, True)[1])
            for action in ("safe", "last"):
                part = "ordinary" if action == "safe" else "last"
                raw = (fixture / (part + ".out")).read_bytes()
                with self.subTest(case=case, action=action), tempfile.TemporaryDirectory(
                        dir=collect.DEST) as tmp, patch.object(collect, "DEST", Path(tmp)):
                    def reply(args, stdout, stderr):
                        self.assertEqual(args[-2], "ssh")
                        self.assertEqual(args[-1], (collect.HERE/(part+".sh")).read_text())
                        stdout.write(raw)
                        return subprocess.CompletedProcess(args, 0)

                    with patch("subprocess.run", side_effect=reply) as run, patch("builtins.print"):
                        if (case, action) in (("stall", "safe"), ("absent", "last")):
                            with self.assertRaises(SystemExit):
                                collect.main(action)
                        else:
                            collect.main(action)
                        run.assert_called_once()
                    out, = Path(tmp).iterdir()
                    self.assertEqual((out/"raw").read_bytes(), raw)
                    self.assertEqual((out/"raw").stat().st_mode & 0o777, 0o600)
                    summary = (out/"summary").read_text()
                    self.assertNotIn("System RAM", summary)
                    if action == "safe":
                        self.assertIn("pcie GCC only, domain PWR_ON=1", summary)
                        self.assertNotIn("charger", summary)
                    elif case != "absent":
                        self.assertIn("charge mode enabled", summary)

    def test_modes(self):
        for mode in range(16):
            raw = f"begin charger ms=1\nmode_code={mode} mode_changed=0\nend charger ms=2\n"
            msg, ok = collect.summarize(raw.encode(), True)
            self.assertTrue(ok)
            self.assertEqual("mode enabled" in msg[-1], mode in (5, 6, 7, 13, 15))
            self.assertEqual("mode unknown" in msg[-1], mode == 11)
        self.assertFalse(collect.summarize(b"begin charger ms=1\n", True)[1])


if __name__ == "__main__":
    unittest.main()
