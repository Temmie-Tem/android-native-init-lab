"""No private fixtures, sockets, or devices needed."""
from ipaddress import IPv4Address
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import UUID

HERE = Path(__file__).resolve().parents[1]/"workspace/public/src/platform/base_v2"
with patch.object(sys, "path", [str(HERE), *sys.path]), patch.dict(sys.modules):
    import build_l1 as lab
    import l1_vm as vm


def fixture_address(segment, host):
    return str(IPv4Address(bytes((10, 0, segment, host))))


class Policy(unittest.TestCase):
    def test_interfaces_and_peers(self):
        lan, usb, router = (fixture_address(1, 8), fixture_address(2, 1), fixture_address(1, 1))
        rules = lab.rules(lan, usb, router, 48479).decode()
        self.assertNotIn("@", rules)
        self.assertNotIn("flush", rules)
        self.assertEqual(3, rules.count("policy drop;"))
        self.assertIn(f'iifname "usb0" ip saddr {usb} tcp dport {{ 47649, 8080 }}', rules)
        self.assertIn(f'iifname "wlan0" ip saddr {lan} tcp dport {{ 2222, 8080 }}', rules)
        self.assertIn(f'oifname "wlan0" ip daddr {lan} udp dport 123', rules)
        self.assertIn(f'iifname "wlan0" ip saddr {router} udp sport 67 udp dport 68', rules)
        self.assertNotIn("2222", next(x for x in rules.splitlines() if "usb0" in x))

    def test_bad_bindings(self):
        lan, usb = fixture_address(1, 8), fixture_address(2, 1)
        for args in [(lan, lan, lan, 48479), (lan, usb, usb, 48479), (lan, usb, lan, 22),
                     (lan, usb, lan+" accept", 48479), (lan, str(IPv4Address(0)), lan, 48479),
                     (fixture_address(1, 255), usb, lan, 48479)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                lab.rules(*args)

    def test_module_aliases_require_complete_matching_bytes(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(lab, "HOME", Path(tmp)):
            folder = Path(tmp)/"module-build"
            folder.mkdir()
            module = folder/"gunyah_wdt.ko"
            module.write_bytes(b"hardware")
            (Path(tmp)/"modules.sha256").write_text(f"{lab.sha(module)}  ./gunyah_wdt.ko\n")
            original = {"driver.ko": (b"hardware",)}
            lab.check_modules(original)
            for bad in [{"driver.ko": (b"model",)}, {}, original | {"reg.ko": (b"extra",)}]:
                with self.assertRaises(ValueError):
                    lab.check_modules(bad)
            module.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                lab.check_modules(original)


class FaultEvidence(unittest.TestCase):
    times = dict(boot1=1, induce=2, panic=14, reset=19.01, boot2=21)
    log = f"""L1 boot {UUID(int=1)}
L1 panic=5
L1 watchdog=1
L1 watchdog_thresh=5
L1 watchdog_cpumask=0-1
L1 soft_watchdog=1
L1 nmi_watchdog=1
L1 softlockup_panic=1
L1 hardlockup_panic=1
L1 hung_task_panic=1
L1 hung_task_timeout_secs=120
L1 induce soft
L1 panic softlockup: hung tasks
arm_psci_call PSCI Call x0=0x0000000084000009 x1=0x0
L1 boot {UUID(int=2)}
"""

    def test_distinct_detection_and_reset_clocks(self):
        result = vm.check_fault("soft", self.log, self.times)
        self.assertEqual(12, result["to_panic"])
        self.assertAlmostEqual(5.01, result["panic_to_reset"])
        direct = self.log.replace("induce soft", "induce direct").replace("softlockup: hung tasks", "L1 direct")
        vm.check_fault("direct", direct, self.times | dict(induce=13.95))

    def test_wrong_reason_missing_detector_or_reset_cannot_pass(self):
        for old, new in [("softlockup: hung tasks", "L1 direct"), ("induce soft", "induce direct"),
                         ("nmi_watchdog=1", "nmi_watchdog=0"), ("cpumask=0-1", "cpumask=0"),
                         ("84000009", "84000000"), (str(UUID(int=2)), str(UUID(int=1)))]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                vm.check_fault("soft", self.log.replace(old, new), self.times)

    def test_missing_duplicate_or_delayed_evidence(self):
        for key in self.times:
            with self.assertRaises(ValueError):
                vm.check_fault("soft", self.log, {k:v for k,v in self.times.items() if k != key})
        for change in (dict(panic=3), dict(reset=14), dict(reset=20.5), dict(boot2=18)):
            with self.assertRaises(ValueError):
                vm.check_fault("soft", self.log, self.times | change)
        with self.assertRaises(ValueError):
            vm.check_fault("soft", self.log*2, self.times)


if __name__ == "__main__":
    unittest.main()
