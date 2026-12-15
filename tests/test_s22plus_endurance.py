"""Offline controls for the S22+ tuple registry and local VM supervisor."""
from copy import deepcopy
import subprocess
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src"
sys.path[:0] = [str(SRC), str(SRC / "scripts/revalidation"), str(SRC / "scripts/host_tools")]
from mainline.s22plus_soak_h0.twelve import dhcp_vm, endurance as e, plan, registry as reg


class ModuleCatalog(unittest.TestCase):
    def test_complete_families_are_distinct(self):
        rows = reg.catalog()
        boards = [r for r in rows.values() if r["kind"] == "board"]
        self.assertTrue({180, 43210} <= {r["seconds"] for r in boards})
        for row in rows.values():
            kind = row["kind"]
            self.assertEqual(len(row["image"]), 64)
            self.assertEqual(set(row["roles"]), set(reg.ROLES[kind]))
            self.assertEqual("ap" in row, kind == "board")
            self.assertEqual(row["seconds"], plan.Plan(row["profile"]).seconds)
            for path, name in reg.REQUIRED[kind].items():
                self.assertEqual(row["modules"][path]["name"], name)
            pins = reg.VM_GUARD if kind == "vm" else reg.boards.cycle.WATCHDOG_MODULES
            for role, module in reg.COMMON.items():
                self.assertIn(row["modules"][role]["sha256"], pins[module])
        for name in reg.COMMON.values():
            self.assertTrue(reg.VM_GUARD[name].isdisjoint(reg.boards.cycle.WATCHDOG_MODULES[name]))

    def test_changed_pair_renamed_extra_partial_or_wrong_type(self):
        rows = reg.catalog()
        first = next(n for n, r in rows.items() if r["kind"] == "board" and r["seconds"] == 180)
        original = rows[first]
        changed = deepcopy(original)
        changed["modules"]["pc-power/pc_service_power.ko"]["sha256"] = "1"*64
        renamed = deepcopy(original)
        renamed["modules"]["alias.ko"] = renamed["modules"].pop("driver.ko")
        extra = deepcopy(original)
        extra["modules"]["extra.ko"] = extra["modules"]["reg.ko"]
        for row in (changed, renamed, extra, dict(original, roles={}), dict(original, seconds=180.0),
                    dict(original, ap="0"*64), dict(original, image="1"*64), dict(original, kind="vm")):
            with patch.object(reg, "describe", return_value=row), self.assertRaises(ValueError):
                reg.match(first)
        with patch.object(reg, "describe", return_value=original):
            self.assertEqual(reg.match(first), original)
            with self.assertRaises(KeyError):
                reg.match("unlisted")
        with self.assertRaises(ValueError):
            e.run(first)

    def test_ambiguous_or_wrong_target(self):
        doc = dict(schema=reg.SCHEMA, target=reg.TARGET, packages=reg.catalog())
        bad = dict(doc["packages"])
        bad["alias"] = next(iter(bad.values()))
        for row in (dict(doc, packages=bad), dict(doc, target="S20+"), dict(doc, extra=True)):
            with patch.object(reg, "read", return_value=row), self.assertRaises(ValueError):
                reg.catalog()

    def test_aliases_and_nested_module(self):
        for alias in ("", "/tmp/unsafe", ".", "../board", "a/b", "pilot/.."):
            with self.assertRaises(ValueError):
                reg.location(alias, "vm")
        def file(name, mode=stat.S_IFREG):
            return dict(name=name, mode=mode, data=b"mock")
        for rows in ([file("init"), file("init")], [file("d//init")], [file("d", stat.S_IFLNK), file("d/a")],
                     [file("reg.ko", stat.S_IFLNK)], [file("driver.ko")]):
            with self.assertRaisesRegex(ValueError, "duplicate|parent|module"):
                reg.members(rows, "vm")
        with patch.object(reg.boards.inspect, "elf_modules", return_value=[(1, b"ock")]):
            with self.assertRaisesRegex(ValueError, "nested module"):
                reg.members([file("init")], "vm")


class Operation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "vm").mkdir()
        self.row = dict(case="normal", profile="check", seconds=180, kind="vm")
        for name in ("package", "preflight"):
            p = patch.object(e, name, return_value=(self.root, self.row))
            p.start()
            self.addCleanup(p.stop)

    def test_no_reissue_on_success_or_incomplete(self):
        with patch.object(e, "supervise") as start, patch.object(e, "verify_evidence", return_value={"ok": True}):
            self.assertEqual(e.status("example")["state"], "UNUSED")
            self.assertEqual(e.run("example")["state"], "VERIFIED")
            self.assertEqual(e.status("example")["state"], "VERIFIED")
            with self.assertRaises(ValueError):
                e.run("example")
            start.assert_called_once()
            with self.assertRaises(ValueError):
                e.stop("example")

    def test_interrupted_claim_and_wrong_identity(self):
        with patch.object(e, "supervise", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            e.run("example")
        self.assertEqual(e.status("example")["state"], "INCOMPLETE")
        with self.assertRaises(ValueError):
            e.replay("example")
        (self.root / e.END).unlink()
        self.assertEqual(e.status("example")["state"], "INTERRUPTED")
        with self.assertRaises(ValueError):
            e.run("example")
        self.row["case"] = "silent"
        with self.assertRaisesRegex(ValueError, "owner"):
            e.status("example")

    def test_stop_before_publication(self):
        def cancel(*args):
            self.assertEqual(e.status("example")["state"], "RUNNING")
            self.assertEqual(e.stop("example")["state"], "STOP_REQUESTED")
            return {"ok": True}
        with patch.object(e, "supervise"), patch.object(e, "verify_evidence", side_effect=cancel):
            with self.assertRaisesRegex(ValueError, "cancelled"):
                e.run("example")
            self.assertEqual(e.status("example")["state"], "CANCELLED")
            with self.assertRaises(ValueError):
                e.run("example")

    def test_single_owner_and_old_output(self):
        with e.locked(self.root):
            with self.assertRaises(BlockingIOError):
                e.run("example")
        (self.root / "normal").symlink_to(self.root / "missing")
        self.assertFalse(e.unused(self.root))
        with self.assertRaisesRegex(ValueError, "unexpected"):
            e.run("example")

    def test_expired_before_launch(self):
        with patch.object(e.guest, "launch", return_value=([], {}, 0)), patch.object(e.subprocess, "Popen") as start:
            with self.assertRaisesRegex(ValueError, "deadline"):
                e.supervise(self.root, {"case": "normal", "end_ns": 0, "binding": "stub"})
            start.assert_not_called()

    def test_stale_after_terminal_replay(self):
        for times, hosts in (([1, 410*plan.NS+1], ["boot"]), ([1, 40], ["boot", "changed"])):
            with self.subTest(times=times):
                with patch.object(e, "supervise"), patch.object(e, "verify_evidence", return_value={}), \
                        patch.object(e, "clock", side_effect=times), patch.object(e, "host_boot", side_effect=hosts):
                    with self.assertRaisesRegex(ValueError, "deadline"):
                        e.run("example")
                self.assertEqual(e.status("example")["state"], "INCOMPLETE")
                (self.root / e.START).unlink()
                (self.root / e.END).unlink()

    def test_parent_change_refuses_exec_and_wrong_namespace(self):
        with self.assertRaises(ValueError):
            e.guarded(["unshare", "--pid"])
        argv = e.guarded(["unshare", "--pid", "--kill-child", "/bin/false"])
        argv[5] = "0"
        result = subprocess.run(argv, timeout=3)
        self.assertEqual(result.returncode, 125)

    def test_sparse_fixture_change(self):
        disk = self.root / "disk"
        with disk.open("wb") as f:
            f.seek(20000)
            f.write(b"test")
        before = e.extents(disk)
        with disk.open("r+b") as f:
            f.write(b"x")
        self.assertNotEqual(before, e.extents(disk))

    def test_strict_full_reserve_on_late_departure(self):
        self.assertEqual(e.reserve(0, 0).margins()["spare_ns"], 353*plan.NS)
        with self.assertRaises(ValueError):
            e.reserve(0, 353*plan.NS)


class LeaseContinuity(unittest.TestCase):
    def test_full_timeline_and_missing_lease(self):
        p = plan.Plan("full")
        leases = [f"H0_DHCP generation={i+1} start={t} end={t+120} now={t}\n"
                  for i, t in enumerate(range(2, 43310, 60))]
        line = "DHCPACK(aptlan0) 192.168.73.51 52:54:00:22:07:01 \n"
        def trial(body, n, end=43310000):
            return dhcp_vm.events("".join(body), line*n, "normal", end, p)
        n = len(leases)
        self.assertEqual(trial(leases, n)["renewals"], n-1)
        for rows in (leases[:300]+leases[301:], leases[:-2], leases+[leases[-1]]):
            with self.assertRaises(ValueError):
                trial(rows, len(rows))
        with self.assertRaises(ValueError):
            trial(leases, n-1)
        with self.assertRaises(ValueError):
            trial(leases, n, 43425000)
