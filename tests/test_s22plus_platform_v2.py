"""V2 tests. Only Python stdlib, this test and the standalone V2 directory are required."""
import ast
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

V2 = Path(__file__).resolve().parents[1] / "workspace/public/src/platform/v2"
sys.path.insert(0, str(V2))
from lab import core, evidence, files, machine, plan

TOKEN = "a"*32


def survey():
    return files.read(V2 / "recipes/survey.json")


def trace(step, token=TOKEN):
    fault = step["fixture"] == "meter-silence"
    start = plan.request(step, token).replace(b"LAB2 ", b"LAB2 START ", 1).decode()
    rows = [start]
    for i in range(1, 4 if fault else 6):
        meters = min(20, i*10) if fault else i*10
        age = i*1000 - (meters-1)*100
        rows.append(f"LAB2 SAMPLE {i} {i*1000} {i*step['duty']} {meters} {age}\n")
    data = "STALE 3 3160 20 1260 2000 1" if fault else "DONE 5 5000 50 100 0 1"
    return ("".join(rows) + f"LAB2 END {token} {data}\n").encode()


class Contracts(unittest.TestCase):
    def test_standalone_imports(self):
        for file in V2.rglob("*.py"):
            for node in ast.walk(ast.parse(file.read_bytes())):
                if isinstance(node, ast.Import):
                    modules = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and not node.level:
                    modules = [node.module]
                else:
                    continue
                for module in modules:
                    self.assertIn(module.split(".")[0], sys.stdlib_module_names | {"lab"})

    def test_plan_determinism(self):
        p = plan.compile_study(survey())
        self.assertEqual(p, plan.compile_study(survey()))
        self.assertEqual(p["budget_s"], 210)
        self.assertFalse(p["device_authority"])
        self.assertNotEqual(p["versions"]["guard"], p["versions"]["workload"])

    def test_no_foreign_commands_or_effects(self):
        for delta in (dict(grant="none"), dict(target="s22plus"), dict(schema="study-v1"),
                      dict(steps=[]), dict(steps=survey()["steps"]*3)):
            with self.assertRaises(ValueError):
                plan.compile_study(dict(survey(), **delta))
        for k, v in (("seconds", 181), ("seconds", True), ("duty", 50), ("id", "../x"),
                     ("workload", "/bin/true"), ("fixture", "fault"), ("guard", 9000),
                     ("when", dict(step="future", outcome="observed")), ("command", "false")):
            r = survey()
            r["steps"][0][k] = v
            with self.subTest(key=k), self.assertRaises(ValueError):
                plan.compile_study(r)

    def test_cross_workload_mismatch_and_budget(self):
        r = survey()
        r["steps"][0]["workload"] = "ram-copy"
        with self.assertRaisesRegex(ValueError, "incomparable"):
            plan.compile_study(r)
        r = survey()
        for item in r["steps"][:4]:
            item["seconds"] = 180
        with self.assertRaisesRegex(ValueError, "budget"):
            plan.compile_study(r)

    def test_skip_and_reverse(self):
        _, higher, again, low, *_ = plan.compile_study(survey())["steps"]
        result = dict(outcome="observed", blocks=2, elapsed_ms=5000)
        r = {"baseline": result, "higher-duty": dict(result, blocks=1)}
        self.assertTrue(plan.selected(higher, r))
        self.assertFalse(plan.selected(again, r))
        self.assertTrue(plan.selected(low, r))
        r["higher-duty"]["outcome"] = "skipped"
        self.assertFalse(plan.selected(low, r))

    def test_no_drives_or_host_network(self):
        cmd = machine.command(Path("/assets"), Path("/test"))
        self.assertTrue({"-nodefaults", "-no-reboot"} <= set(cmd))
        self.assertEqual(cmd[cmd.index("-nic")+1], "none")
        self.assertFalse({"-drive", "-netdev", "-device", "-usb", "-fsdev"}.intersection(cmd))

    def test_known_pins_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"assets"
            folder.mkdir()
            (folder/machine.QEMU).write_bytes(b"wrong emulator")
            with self.assertRaisesRegex(ValueError, "digest differs"):
                machine.assets(folder.parent)


class Wire(unittest.TestCase):
    def setUp(self):
        rows = plan.compile_study(survey())["steps"]
        self.normal, self.fault = rows[0], rows[-1]

    def test_normal_and_stop(self):
        n = evidence.decode(trace(self.normal), self.normal, TOKEN)
        self.assertEqual((n["outcome"], n["blocks"]), ("observed", 125))
        s = evidence.decode(trace(self.fault), self.fault, TOKEN)
        self.assertEqual((s["outcome"], s["trigger_ms"]), ("meter_stop", 2000))

    def test_wrong_context_and_frame(self):
        raw = trace(self.normal)
        for data in (raw[:-1], raw+b"extra\n", raw.replace(TOKEN.encode(), b"b"*32),
                     raw.replace(b" 2 2000 ", b" 1 2000 "), raw.replace(b" 100 0 1", b" 100 0 0"),
                     raw.replace(b" 25 10 100", b" 25 11 1000"),
                     raw.replace(b" 50 20 100", b" 50 12 1000").replace(b" 25 10 100", b" 25 11 0"),
                     raw.replace(b" 50 20 100", b" 50 11 100"), raw.replace(b" 5000 50 ", b" 5100 50 ")):
            with self.subTest(data=data[:115]), self.assertRaises(ValueError):
                evidence.decode(data, self.normal, TOKEN)

    def test_missing_activation_early_or_late_stop(self):
        raw = trace(self.fault)
        for broken in (b"3160 20 1260 0", b"3100 20 1200 2000", b"3160 20 1260 1900",
                       b"3160 20 1260 2250", b"3160 19 1260 2000", b"3160 20 1250 2000"):
            with self.assertRaises(ValueError):
                evidence.decode(raw.replace(b"3160 20 1260 2000", broken), self.fault, TOKEN)

    def test_exit_is_not_proof(self):
        end = dict(reason="EXIT", exit_code=0, ended=6*10**9)
        for terminal in (dict(end, exit_code=-9), dict(end, reason="TIMEOUT"), dict(end, ended=10**10)):
            self.assertEqual(evidence.interpret(self.normal, TOKEN, trace(self.normal), terminal,
                                                0, 10**10)["outcome"], "loss")
        self.assertEqual(evidence.interpret(self.normal, TOKEN, b"ok", end, 0, 10**10)["outcome"], "no_proof")


class Lifecycle(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.home = Path(td.name)
        self.recipe = survey()
        self.p = plan.compile_study(self.recipe)
        self.launches = []

        def build(file):
            files.put(file, b"stub")
            return files.sha(b"stub")

        def vm(home, folder, until, cancelled):
            self.launches.append(folder)
            i = int(folder.name[-2:])
            step = self.p["steps"][i]
            ticket = files.read(folder/"intent.json")
            files.put(folder/"serial.log", trace(step, ticket["token"]))
            return dict(exit_code=0, ended=ticket["start"]+7*10**9, reason="EXIT")
        for attribute, impl in (("assets", lambda home: self.p["versions"]["assets"]),
                                ("build", build), ("boot", vm)):
            p = patch.object(machine, attribute, impl)
            p.start()
            self.addCleanup(p.stop)
        self.root = core.create(self.home, "run", self.recipe)

    def test_pause_resume_replay(self):
        first = core.drive(self.home, self.root, "start", 1)
        self.assertEqual(core.control(self.root, "pause")["state"], "PAUSED")
        complete = core.drive(self.home, self.root, "resume")
        self.assertEqual((complete["state"], complete["boots"]), ("COMPLETE", 5))
        self.assertEqual(first["results"]["baseline"], complete["results"]["baseline"])
        self.assertEqual(complete["digest"], core.drive(self.home, self.root, "verify")["digest"])
        self.assertEqual(len(self.launches), 5)
        with self.assertRaises(ValueError):
            core.drive(self.home, self.root, "resume")
        self.assertEqual(len(self.launches), 5)

    def test_claim_survives_interruption(self):
        with patch.object(machine, "boot", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            core.drive(self.home, self.root, "start")
        self.assertTrue((self.root/"step-00/intent.json").exists())
        self.assertEqual(core.status(self.root)["state"], "INTERRUPTED")
        for action in ("start", "resume", "verify"):
            with self.assertRaises(ValueError):
                core.drive(self.home, self.root, action)
        with self.assertRaises(FileExistsError):
            core.create(self.home, "run", self.recipe)
        self.assertFalse(self.launches)

    def test_source_and_serial_drift(self):
        core.drive(self.home, self.root, "start", 1)
        with patch.object(plan, "versions", return_value={}), self.assertRaises(ValueError):
            core.drive(self.home, self.root, "resume")
        serial = self.root/"step-00/serial.log"
        serial.unlink()
        serial.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            core.drive(self.home, self.root, "resume")
        self.assertEqual(len(self.launches), 1)

    def test_missing_or_reordered_record(self):
        core.drive(self.home, self.root, "start", 2)
        record = self.root/"step-00/record.json"
        record.unlink()
        with self.assertRaisesRegex(ValueError, "gap"):
            core.status(self.root)

    def test_busy_or_cancelled(self):
        with files.lock(self.root), self.assertRaises(BlockingIOError):
            core.drive(self.home, self.root, "start")
        core.control(self.root, "cancel")
        with self.assertRaises(ValueError):
            core.drive(self.home, self.root, "resume")
        self.assertFalse(self.launches)

    def test_asset_changed_after_build(self):
        with patch.object(machine, "assets", return_value="mismatch"), self.assertRaises(ValueError):
            core.drive(self.home, self.root, "start")
        self.assertFalse(self.launches)
        self.assertFalse((self.root/"step-00").exists())

    def test_no_overwrite(self):
        target = self.root/"once"
        files.publish(target, {"v": 1})
        with self.assertRaises(FileExistsError):
            files.publish(target, {"v": 2})
        self.assertEqual(files.read(target), {"v": 1})


class LongShape(unittest.TestCase):
    def test_full_size_synthetic_only(self):
        r = files.read(V2 / "recipes/endurance.json")
        step, = plan.compile_study(r)["steps"]
        self.assertEqual(step["budget_s"], 43240)
        raw = bytearray(plan.request(step, TOKEN).replace(b"LAB2 ", b"LAB2 START ", 1))
        for n in range(1, 43211):
            raw.extend(f"LAB2 SAMPLE {n} {n*1000} {n*100000} {n*10} 100\n".encode())
        raw.extend(f"LAB2 END {TOKEN} DONE 43210 43210000 432100 100 0 1\n".encode())
        self.assertLess(len(raw), step["serial_bytes"])
        self.assertLess(step["serial_bytes"], machine.SERIAL_BOUND)
        result = evidence.decode(raw, step, TOKEN)
        self.assertGreater(result["blocks"], 2**32)
        self.assertEqual(result["samples"], 432100)
        with self.assertRaises(ValueError):
            evidence.decode(raw.replace(b"4321000000 ", b"18446744073709551616 "), step, TOKEN)
        with self.assertRaises(ValueError):
            evidence.decode(raw[:-12], step, TOKEN)

    def test_classes_and_limit(self):
        r = files.read(V2 / "recipes/endurance.json")
        for mode in ("short", "unlimited"):
            with self.assertRaises(ValueError):
                plan.compile_study(dict(r, **{"class":mode}))
        with self.assertRaises(ValueError):
            plan.compile_study(dict(r, steps=r["steps"]*2))
        r["steps"][0]["seconds"] += 1
        with self.assertRaises(ValueError):
            plan.compile_study(r)

    def test_asset_library_substitution(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "assets"
            (folder / "lib").mkdir(parents=True)
            fake = {n: files.sha(b"ok") for n in (machine.QEMU, "Image", *machine.LIBS)}
            for name in fake:
                ((folder/"lib" if name in machine.LIBS else folder)/name).write_bytes(b"ok")
            with patch.object(machine, "inventory", return_value=fake):
                machine.assets(folder.parent)
                (folder/"lib"/machine.LIBS[0]).write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "asset digest"):
                    machine.assets(folder.parent)

    def test_unknown_recipe_key_is_rejected_before_build(self):
        r = survey()
        r["steps"][0]["grant"] = "never"
        with tempfile.TemporaryDirectory() as tmp, patch.object(machine, "assets") as check:
            with self.assertRaises(ValueError):
                core.create(Path(tmp), "reject", r)
            check.assert_not_called()
            self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
