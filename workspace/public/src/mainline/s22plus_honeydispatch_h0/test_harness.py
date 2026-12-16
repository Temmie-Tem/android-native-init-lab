"""Host-only regression tests. No VM or network needed."""
import errno
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import cut
import sample
from deploy.units import jobs, unit
from integrity import records, packets
from load import AGENTS, METHODS, PATHS, PHASES, ENDPOINT
from stats import percentile, traffic
import vm


class HarnessTests(unittest.TestCase):
    def test_copy_required(self):
        with tempfile.TemporaryDirectory() as d:
            private = Path(d)
            w = private / "outputs/s22plus-honeydispatch-vm-fixture"
            w.mkdir(parents=True)
            disk = w / "root.ext4"
            src = private / "source"
            src.write_bytes(b"fixture")
            with patch.object(vm, "PRIVATE", private), patch.object(vm, "SOURCE", src):
                with self.assertRaises(ValueError):
                    vm.check(w)
                disk.symlink_to(src)
                with self.assertRaises(ValueError):
                    vm.check(w)
                disk.unlink()
                disk.write_bytes(src.read_bytes())
                vm.check(w)

    def test_mutually_exclusive_relays(self):
        apt, test = vm.network(True), vm.network(False)
        for config in (apt, test):
            self.assertIn("restrict=on,ipv6=off", config)
            self.assertEqual(config.count("guestfwd="), 1)
            self.assertIn("TCP:127.0.0.1:", config)
        self.assertNotIn("hostfwd=", apt)
        self.assertIn("18081", apt)
        self.assertNotIn("18081", test)
        self.assertIn("18082", test)
        self.assertIn("hostfwd=tcp:%s:%s-" % ENDPOINT, test)

    def test_deployment(self):
        for name in jobs:
            text = unit(name)
            self.assertIn("ProtectSystem=strict", text)
            self.assertIn("MemoryDenyWriteExecute=yes", text)
            self.assertIn("NoNewPrivileges=yes", text)
            self.assertIn("BindsTo=nftables.service", text)
        c = unit("collector")
        for option in ("User=hdcollect", "NoExecPaths=/hdstore", "IPAddressDeny=any",
                       "BindsTo=nftables.service hdstore.mount", "ReadWritePaths=/hdstore"):
            self.assertIn(option, c)
        self.assertIn("-C 1 -W 4", unit("pcap"))
        self.assertIn("PrivateNetwork=yes", unit("web"))

    def test_synthetic_mix(self):
        for dist in (METHODS, PATHS, AGENTS):
            self.assertEqual(sum(dist.values()), 9409)
        self.assertEqual(sum(s for _, s, _ in PHASES), 3900)
        self.assertEqual(PHASES[1][2], PHASES[0][2] * 10)
        self.assertFalse(any("?" in p or "://" in p for p in PATHS))

    def test_accounting_includes_errors(self):
        self.assertEqual(percentile([9, 2, 3], 95), 9)
        report = traffic([dict(status=v, ms=i, late=0) for i, v in enumerate([200, 429, "timeout"])])
        self.assertEqual(report["status"], {"200": 1, "429": 1, "timeout": 1})

    def test_disappearing_cgroup(self):
        with patch.object(sample, "counters", side_effect=OSError(errno.ENODEV, "exited")):
            self.assertIsNone(sample.service("hd-summary"))
        with patch.object(sample, "counters", side_effect=PermissionError(errno.EACCES, "denied")):
            with self.assertRaises(PermissionError):
                sample.service("hd-summary")

    def test_integrity_reports_torn_tail(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "sample"
            f.write_bytes(b'{}\n{"partial":')
            self.assertEqual(records(f), {"ok": 1, "bad": 1, "partial": 1})
            f.write_bytes(bytes.fromhex("d4c3b2a1") + bytes(21))
            self.assertTrue(packets(f)["partial"])

    def test_power_cut_writer_is_valid_guest_python(self):
        source = cut.WRITER.split(b"<<'PY'\n")[1].split(b"\nPY\n")[0]
        compile(source, "<guest>", "exec")
        with self.assertRaises(RuntimeError):
            cut.execute(Mock(readline=Mock(return_value=b'{"error":"test"}')), "quit")


if __name__ == "__main__":
    unittest.main()
