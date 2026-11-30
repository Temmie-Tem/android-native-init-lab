import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s22plus_wifi_h0"))
from enumeration_report import check_report


def sealed(lines):
    body = ("\n".join(lines) + "\n").encode()
    digest = hashlib.sha256(body).hexdigest()
    return body + f"REPORT_SHA256 {digest}\n".encode()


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


if __name__ == "__main__":
    unittest.main()
