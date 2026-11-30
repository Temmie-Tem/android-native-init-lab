import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s22plus_wifi_h0"))
import enumeration_report
from enumeration_report import check_pair, check_report


def sealed(lines, label="REPORT_SHA256"):
    body = ("\n".join(lines) + "\n").encode()
    digest = hashlib.sha256(body).hexdigest()
    return body + f"{label} {digest}\n".encode()


def report(gate_rc, phy_rc, registered=0):
    lines = ["BOOT 11111111-1111-4111-8111-111111111111", "BEGIN pid=55", "GPIO arm_rc=1"]
    if gate_rc is not None:
        lines.append(f"WLAN_GATE insmod_rc={gate_rc}")
    status = f"load_rc={phy_rc} registered={registered}"
    lines.append("QMP " + status)
    for n in range(3):
        lines.extend((f"SAMPLE {n} uptime={n}.5", "TARGET rc=0"))
    lines.append(f"END {status} samples=3")
    return lines


class EnumerationGateStatus(unittest.TestCase):
    def test_legacy_and_observed_outcomes(self):
        for args in [
            (None, 0, 1), (None, 1, 0), (0, 0, 1), (0, 254, 0),
            (22, "unrun", 0), (22, "unrun", 1),
        ]:
            with self.subTest(args=args):
                check_report(sealed(report(*args)), 0)

    def test_contradictions_in_sealed_reports(self):
        for args in [(None, "unrun"), (0, "unrun"), (1, 1), (256, "unrun"), (0, 256), ("bad", 1)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                check_report(sealed(report(*args)), 0)

    def test_gate_record_must_be_unique_and_precede_qmp_status(self):
        lines = report(1, "unrun")
        gate = lines.pop(3)
        for position in (1, 4, len(lines) - 1):
            misplaced = lines.copy()
            misplaced.insert(position, gate)
            with self.subTest(position=position), self.assertRaises(ValueError):
                check_report(sealed(misplaced), 0)
        with self.assertRaises(ValueError):
            check_report(sealed([*lines[:3], gate, gate, *lines[3:]]), 0)


class PairedReceipt(unittest.TestCase):
    def setUp(self):
        self.lines = report(0, 0)
        self.early = sealed(self.lines)
        self.window = "WINDOW start_us=100000 deadline_us=90100000"
        self.snapshot = "rc=0 bridges=0 matches=0 binding=none state=host_unbound"
        self.end = "WINDOW_END observed_us=90105000 scans=447 root=0 endpoint=0"

    def late(self, records, boot=None):
        return sealed([boot or self.lines[0], *records, self.snapshot], "LATE_SHA256")

    def test_closed_window_and_reported_watcher_error(self):
        for records in ([self.window, self.end], ["WATCH_ERROR rc=2"],
                        [self.window, "WATCH_ERROR rc=3"]):
            with self.subTest(records=records):
                late = self.late(records)
                digests = check_pair(self.early, 0, late, 0, self.lines[0][5:])
                self.assertEqual(digests, tuple(x.split()[-1].decode() for x in (self.early, late)))

    def test_transport_identity_and_integrity_failures(self):
        late = self.late([self.window, self.end])
        other_boot = self.lines[0].replace("11111111-", "22222222-")
        for args in (
            (self.early, 75, late, 0), (self.early, 0, late, 255),
            (self.early, 0, late, 0, other_boot[5:]),
            (self.early, 0, self.late([self.window, self.end], other_boot), 0),
            (self.early, 0, late[:-1], 0), (self.early, 0, late.replace(b"447", b"446"), 0),
            (late, 0, self.early, 0), (self.early, 0, self.late([]), 0),
            (self.early, 0, self.late([self.lines[0], self.window, self.end]), 0),
            (self.early, 0, sealed([self.lines[0], self.window, self.end], "LATE_SHA256"), 0),
        ):
            with self.subTest(statuses=(args[1], args[3])), self.assertRaises(ValueError):
                check_pair(*args)

    def test_cli_requires_each_transport_status(self):
        with tempfile.TemporaryDirectory() as root:
            early, late = (Path(root) / name for name in ("early", "late"))
            early.write_bytes(self.early)
            late.write_bytes(self.late(["WATCH_ERROR rc=2"]))
            cmd = [sys.executable, enumeration_report.__file__, str(early), "--ssh-exit", "0"]
            for extra, code, prefix in (
                ([], 0, b"complete samples=3"), (["--late-capture", str(late)], 2, b""),
                (["--late-ssh-exit", "0"], 2, b""),
                (["--late-capture", str(late), "--late-ssh-exit", "0"], 0, b"same_boot=1"),
            ):
                result = subprocess.run(cmd + extra, capture_output=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertTrue(result.stdout.startswith(prefix))


if __name__ == "__main__":
    unittest.main()
