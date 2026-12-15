"""Portable controls. No current grant, handset, private corpus or service required."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src"
sys.path[:0] = [str(SRC / "scripts" / k) for k in ("revalidation", "host_tools", "analysis")] + [str(SRC)]
from s22plus_platform import archive as a, campaign as c, integration, studies as s


def plan():
    return a.read(s.DEFAULT)


def service(key, cpu, latency, i):
    return dict(index=i, task=str(i), closure=str(i), operation=str(i), ap=str(i), boot=str(i),
                initial_close=[], host_variant="local", producer="same", composition=key, terminal=a.HEALTHY,
                label=a.AUTH, proof="REPRODUCED", auto_transfer=True, auto_recovery=False,
                claims={"cpu": {"status": "MEASURED", "seconds": 52, "mean_mps": cpu},
                        "http_local": {"scope": "unix_socket", "requests": 52, "p95_us": latency}})


class RecipeTests(unittest.TestCase):
    def test_no_commands_or_authority(self):
        data = plan()
        for key, value in (("target", "A90"), ("command", "false"), ("grant", True), ("studies", [])):
            with self.assertRaises(ValueError):
                s.compile_plan(dict(data, **{key: value}))
        for key, value in (("driver", "codex"), ("route", "live"), ("axis", "arbitrary"),
                           ("id", "../test"), ("metrics", ["release"]), ("metrics", ["work", "work"]),
                           ("arms", ["unsupported"]), ("family", "unknown"), ("arms", [True])):
            bad = plan()
            bad["studies"][0][key] = value
            with self.assertRaises(ValueError):
                s.compile_plan(bad)

    def test_no_cycle_or_ambiguous_id(self):
        data = plan()
        data["studies"][0]["when"] = {"id": "service", "state": "MIXED"}
        with self.assertRaises(ValueError):
            s.compile_plan(data)
        data = plan()
        data["studies"].append(data["studies"][0])
        with self.assertRaises(ValueError):
            s.compile_plan(data)
        data = plan()
        data["studies"][2]["arms"] = ["service48"]
        with self.assertRaises(ValueError):
            s.compile_plan(data)

    def test_conflicting_claims_activate_followup(self):
        primary, follow = s.compile_plan(plan())[:2]
        x, y = [m[0] for m in primary["combinations"].values()]
        pair = [service(x, 100, 500, 1), service(y, 150, 900, 2)]
        result = s.evaluate(primary, pair, {})
        self.assertEqual(result["state"], "MIXED")
        self.assertEqual(result["second_vs_first_pct"], {"work": 50, "http_p95": 80})
        off = s.evaluate(follow, pair, {"service": {"state": "OBSERVED"}})
        self.assertEqual(off["state"], "SKIPPED")
        self.assertNotEqual(s.evaluate(follow, pair, {"service": result})["state"], "SKIPPED")
        self.assertEqual(s.evaluate(primary, pair[:1], {})["state"], "PARTIAL")
        for mutation in ("producer", "scope", "requests"):
            bad = deepcopy(pair)
            if mutation == "producer":
                bad[0]["producer"] = "another"
            else:
                bad[0]["claims"]["http_local"][mutation] = "different"
            self.assertEqual(s.evaluate(primary, bad, {})["state"], "NOT_COMPARABLE")

    def test_no_imputation(self):
        self.assertEqual(s.sample(dict(claims={}, label="NO_PROOF"), "lan_rate"), (None, "NO_PROOF"))
        row = dict(claims=dict(lan=dict(status="INCOMPLETE", mbps=500), cpu=dict(status="MEASURED", mean_mps=3)),
                   label=a.AUTH)
        self.assertEqual(s.sample(row, "work"), (3, None))
        self.assertEqual(s.sample(row, "lan_rate"), (None, "INCOMPLETE"))
        self.assertEqual(s.sample(row, "lan_worst_10s"), (None, "INCOMPLETE"))

    def test_descriptive_windows(self):
        series = [100]*52
        series[10:13] = [510, 505, 500]
        m = a.window_check(series)
        self.assertEqual((m["windows"], m["span_s"], m["leave5_min_us"]), (48, 2, 100))
        self.assertEqual(m["worst_slots"], [11, 12, 13])
        self.assertTrue(a.window_check([200]*52)["third_tied"])
        for series in ([1]*51, [1]*53, [True]*52):
            with self.assertRaises(ValueError):
                a.window_check(series)


class Anchors(unittest.TestCase):
    def test_interruptions_and_observations_bound(self):
        rows = [dict(run_id=1, result="STOP_NO_HEALTHY_CLOSE"), dict(run_id=1, result="CLOSED_HEALTHY")]
        expected = a.identity(rows)
        a.check_lifecycle(rows+[dict(run_id=2)], {1}, expected)
        for altered in (rows[1:], rows[::-1], rows+[dict(run_id=1, result="PASS")]):
            with self.assertRaises(ValueError):
                a.check_lifecycle(altered, {1}, expected)

    def test_release_owner_and_attempt(self):
        base = Path("/fixture")
        case = dict(base=base, root=a.cycle.ROOT/"other/task-1", registration="current", attempt=4)
        with patch.object(a, "pin", return_value={"sha256": "current"}), patch.object(a.m4, "registration") as check:
            check.return_value = {"owner": "old"}
            with self.assertRaisesRegex(ValueError, "owner"):
                a.registration(case, {})
            check.return_value = dict(owner="other", denylist_review={}, qualification={})
            with patch.object(a, "bound", side_effect=[None, ValueError("attempt")]) as bound:
                with self.assertRaisesRegex(ValueError, "attempt"):
                    a.registration(case, {})
                self.assertEqual(bound.call_args.args[1], base/"cycle-qualify/attempt-0004.json")

    def test_no_collapsed_boot(self):
        x = service("k", 10, 10, 1)
        for field in ("task", "closure", "ap", "operation", "boot"):
            y = service("k", 30, 30, 2)
            y[field] = x[field]
            with self.assertRaises(ValueError):
                s.report([x, y], {})

    def test_remote_schema_is_not_client_authority(self):
        name = "run_autonomous_candidate"
        self.assertIsNone(integration.transport_view(None)["client_reports"])
        self.assertIn(name, integration.transport_view(["task_status"])["missing"])
        self.assertTrue(integration.transport_view([name])["client_reports"])


class CampaignTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)/"new"
        self.base = root/"test"
        self.recipe = plan()
        self.recipe["studies"] = self.recipe["studies"][:1]
        self.cases = [dict(index=i, seal=str(i)) for i in (1, 2)]
        keys = list(s.compile_plan(self.recipe)[0]["combinations"].values())
        self.rows = [service(k[0], 100+i, 100+i, i+1) for i,k in enumerate(keys)]
        for obj, field, f in ((c, "ROOT", root), (a, "cohort", lambda: self.cases),
                              (a, "resolve", lambda case: self.rows[case["index"]-1]),
                              (integration.registry, "catalog", lambda: {}),
                              (c, "version", lambda: {"reader": "frozen"})):
            p = patch.object(obj, field, f)
            p.start()
            self.addCleanup(p.stop)
        c.create("test", self.recipe)

    def test_idempotent_end_to_end(self):
        first = c.drive("test", "start", 1)
        self.assertEqual(first["completed"], 1)
        self.assertEqual(c.stop("test")["state"], "STOP_REQUESTED")
        self.assertEqual(c.drive("test", "start")["completed"], 1)
        immutable = (self.base/"unit-000000.json").read_bytes()
        result = c.drive("test", "resume")
        self.assertEqual(result["state"], "COMPLETE")
        self.assertEqual(immutable, (self.base/"unit-000000.json").read_bytes())
        self.assertEqual(c.drive("test", "verify")["digest"], result["digest"])
        self.assertFalse(result["authority"])
        self.assertEqual(result["device_actions"], 0)
        self.assertEqual(c.status("test")["state"], "RECORDED")

    def test_refuse_resume_drift(self):
        c.drive("test", "start", 1)
        self.rows[0]["claims"]["cpu"]["mean_mps"] += 3
        with self.assertRaisesRegex(ValueError, "replay disagreement"):
            c.drive("test", "resume")
        with patch.object(c, "version", return_value={"reader": "changed"}), self.assertRaises(ValueError):
            c.drive("test", "resume")
        self.cases[0]["seal"] = "drift"
        with self.assertRaises(ValueError):
            c.drive("test", "resume")

    def test_stop_during_derivation(self):
        def interrupt(*_):
            c.stop("test")
            return {}
        with patch.object(c, "derive", side_effect=interrupt):
            self.assertEqual(c.drive("test", "resume")["completed"], 0)
        self.assertEqual(c.status("test")["state"], "STOP_REQUESTED")

    def test_torn_or_reordered_checkpoint(self):
        c.drive("test", "start", 2)
        path = self.base/"unit-000000.json"
        row = a.read(path)
        path.unlink()
        with self.assertRaisesRegex(ValueError, "gap"):
            c.drive("test", "resume")
        row["result"]["terminal"] = "wrong"
        path.write_text(json.dumps(row))
        with self.assertRaisesRegex(ValueError, "mismatch"):
            c.drive("test", "resume")

    def test_no_reissue_or_arbitrary_paths(self):
        with self.assertRaises(FileExistsError):
            c.create("test", self.recipe)
        for x in (".", "/tmp/test", "../escape", "foreign/run"):
            with self.assertRaises(ValueError):
                c.directory(x)
        with c.lock(self.base), self.assertRaises(BlockingIOError):
            c.drive("test", "resume")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            c.drive("test", "verify")


class WorkerReadiness(unittest.TestCase):
    def test_read_only_observation_without_an_owner(self):
        import s22plus_approved_terminal_persistent_v1 as transport
        reply = {"ok": True, "value": dict(worker_connected=True, fresh_backend_per_request=True,
                                            device_authority=False, bridge_review={})}
        with patch.object(transport, "forward", return_value=reply) as f, \
                patch.object(transport, "selected_review", return_value=(None, {"sha256": "review"})), \
                patch.object(integration.workflow, "session_issue", return_value="open"):
            self.assertEqual(integration.observe_closed_worker({})["owner"], "NOT_COMPARED")
            f.assert_called_once_with("bridge_status", {})

    def test_unsupported_delivery_never_dispatches(self):
        import s22plus_approved_terminal_persistent_v1 as transport
        with patch.object(transport, "forward", return_value={"ok": False}) as f:
            with self.assertRaisesRegex(ValueError, "unavailable"):
                integration.observe_closed_worker({})
            f.assert_called_once_with("bridge_status", {})

    def test_thermal_marker_is_not_a_completed_trial(self):
        item = next(x for x in s.compile_plan(plan()) if x["id"] == "thermal")
        record = service(item["combinations"]["soak"][0], 1, 2, 1)
        record["claims"]["cpu"] = dict(status="STOPPED", stop_ms=3594)
        self.assertEqual(s.evaluate(item, [record], {})["state"], "PROTECTIVE_STOP")


class VirtualBuildTests(unittest.TestCase):
    def test_unconditional_inputs_only(self):
        import s22plus_vm_recipe as vm
        src = plan()
        for study, allowed in (("service", ["little52", "service52"]), ("display", ["hold", "icc", "mmcx"])):
            rows = vm.inputs(src, study, None)
            self.assertEqual([r["arm"] for r in rows], allowed)
            for row in rows:
                self.assertEqual(set(row["builder"]), {"idle_mode", "performance", "cpu", "panel_power"})
                self.assertNotIn("vm", row["builder"])
                self.assertNotIn("authority", row["builder"])
        row, = vm.inputs(src, "continuity", ["lan610"])
        self.assertEqual(row["expected"]["options"]["panel_window"], 642)
        for args in [("continuity", ["lan180"]), ("service-tail", None), ("display", ["shell"]),
                     ("service", ["little52", "little52"]), ("unknown", None)]:
            with self.assertRaises(ValueError):
                vm.inputs(src, *args)

    def test_invalid_window_and_conflict(self):
        import s22plus_vm_recipe as vm
        row = dict(idle_mode="deep", performance="current", cpu="lan610", panel_window=642)
        for extra in (dict(panel_window=82), dict(panel_power="icc"), dict(cpu="not-supported"),
                      dict(idle_mode="wfi"), dict(performance="domains")):
            with self.assertRaises(ValueError):
                vm.options(dict(row, **extra))

    def test_guest_only(self):
        import s22plus_vm_recipe as vm
        with tempfile.TemporaryDirectory() as tmp, patch.object(vm, "OUT", Path(tmp)), \
                patch.object(vm.build, "build", side_effect=RuntimeError("intercept before compilation")) as build:
            with self.assertRaisesRegex(RuntimeError, "intercept"):
                vm.generate("fixed", plan(), "service", ["service52"])
            self.assertIs(build.call_args.kwargs["vm"], True)
            self.assertEqual(build.call_args.args[0], Path(tmp)/"fixed/vm-1")
            with self.assertRaises(FileExistsError):
                vm.generate("fixed", plan(), "service", ["service52"])
            with self.assertRaises(ValueError):
                vm.generate("../elsewhere", plan(), "service", ["service52"])
            build.assert_called_once()
