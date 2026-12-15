"""Isolated offline tests. All device and owner inputs here are synthetic."""
import ast
import base64
import json
from dataclasses import replace
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

PLATFORM = Path(__file__).resolve().parents[1]/"workspace/public/src/platform"
FY = PLATFORM/"targets/s22plus_fyg8"
sys.path[:0] = [str(PLATFORM/"v2"), str(FY)]
from lab.files import encode, fingerprint, load, lock, publish, sha
import archive
import images
import sensors
import study
from terminal import Action, Evidence, Owner, observe, propose, reconcile, submit_once
import virt


def frame():
    data = bytearray(2052)
    struct.pack_into("<12I8H", data, 0, 79000, 0, 259000, 63000, *([179000]*4), *([0]*4),
                     8, 0, 17, 931, 210, 19, 15, 4)
    struct.pack_into("<12H", data, 64, *([3000, 28000, 3000, 24000]*3))
    struct.pack_into("<17H", data, 88, *([482]*17))
    struct.pack_into("<3H", data, 134, 6, 0, 180)
    for i in range(4):
        struct.pack_into("<IIii", data, 140+16*i, 63000+60000*i, 63020+60000*i, 25762, 245)
    for i in range(19):
        struct.pack_into("<II10H", data, 316+28*i, 79000+10000*i, i*1590, 482 if i else 400,
                         *([12500, 13750, 24000]*3))
    return data


def decode(data, seconds=180, steps=48):
    return sensors.decode(b"I1 1 L1 "+base64.b64encode(data)+b"\n", seconds, steps, {25762: 245})


class Sensors(unittest.TestCase):
    def test_native_units(self):
        sample = decode(frame())
        self.assertEqual(sample["samples"][0]["policies_khz"][1], [1250000, 1375000, 2400000])
        self.assertEqual(sample["zone_peaks_deci_c"], [482]*17)
        self.assertEqual(sample["battery"][0]["deci_c"], 245)
        self.assertNotIn("current", sample["battery"][0])

    def test_cutoffs_and_padding(self):
        for offset, value in [(4, 1), (48, 10), (50, 1), (52, 16), (54, 930), (56, 750),
                              (58, 18), (60, 255), (62, 5), (64, 29999), (88, 700), (90, 690),
                              (134, 45), (136, 1), (138, 179), (148, 200), (152, 246),
                              (204, 1), (324, 450), (326, 50000), (330, 29000), (2048, 1)]:
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                data = frame()
                struct.pack_into("<H", data, offset, value)
                decode(data)

    def test_progress_and_stale(self):
        for offset, value in ((0, 81000), (8, 260000), (16, 0), (32, 1), (144, 66001),
                              (156, 100000), (188, 239999), (344, 89500), (348, 0)):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                data = frame()
                struct.pack_into("<I", data, offset, value)
                decode(data)

    def test_abi(self):
        for args in [(frame()[:-1],), (frame(), 360), (frame(), 180, True), (frame(), 180, 40)]:
            with self.assertRaises(ValueError):
                decode(*args)
        with self.assertRaises(ValueError):
            sensors.calibration(b"{25762,245},\n")

    def test_full_stream(self):
        rows = []
        for i in range(901):
            row = ["READ", i+1, 300+i*200, *range(36000, 37700, 100)]
            if i % 50 == 0:
                row.extend(virt.FREQ)
            rows.append(" ".join(map(str, row)))
        log = ("BEGIN abc full\n"+"\n".join(rows)+"\nEND abc 0 901\n").encode()
        self.assertEqual(virt.parse(log, "full", "abc")["elapsed_ms"], 180000)
        for bad in [log.replace(b"300 36000", b"300 36001", 1),
                    log.replace(b"READ 3 700 ", b"READ 3 1500 "),
                    log.replace(b" 844800 ", b" 844800000 "), log[:-4], log+log]:
            with self.assertRaises(ValueError):
                virt.parse(bad, "full", "abc")

    def test_vm_exit_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp).resolve()
            serial = b"BEGIN abc warm\nEND abc 4 0\n"
            ram = virt.ram(b"exe", "warm", "abc")
            (d/"serial.log").write_bytes(serial)
            (d/"ram.cpio").write_bytes(ram)
            valid = dict(start=100, ended=900000001, exit_code=0, reason="EXIT", case="warm",
                         nonce="abc", ram=sha(ram), serial=sha(serial))
            for diff in ({}, dict(nonce="bad"), dict(case="full"), dict(ram="bad"),
                         dict(serial="bad"), dict(exit_code=1), dict(ended=100)):
                data = encode({**valid, **diff})
                (d/"exit.json").write_bytes(data)
                if not diff:
                    self.assertEqual(virt.check(d, "warm", "abc", b"exe")["exit_sha256"], sha(data))
                else:
                    with self.assertRaises(ValueError):
                        virt.check(d, "warm", "abc", b"exe")

    def test_impossible_host_elapsed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp).resolve()
            ram = virt.ram(b"exe", "full", "abc")
            (d/"ram.cpio").write_bytes(ram)
            (d/"serial.log").write_bytes(b"fixture")
            publish(d/"exit.json", dict(start=1, ended=1500000000, exit_code=0, reason="EXIT",
                                        case="full", nonce="abc", ram=sha(ram), serial=sha(b"fixture")))
            with patch.object(virt, "parse", return_value=dict(elapsed_ms=179998, serial=sha(b"fixture"))):
                with self.assertRaises(ValueError):
                    virt.check(d, "full", "abc", b"exe")

    def test_fault_is_not_completion(self):
        line = b"BEGIN abc warm\r\nEND abc 4 0\r\n"
        self.assertEqual(virt.parse(line, "warm", "abc")["fault"], 4)
        for case, token in [("missing", "abc"), ("full", "abc"), ("warm", "other")]:
            with self.assertRaises(ValueError):
                virt.parse(line, case, token)


class Fake:
    def __init__(self, facts):
        self.facts = facts
        self.calls = []
        self.interrupt = False

    def evidence(self, owner):
        return self.facts

    def call(self, tool, **kwargs):
        self.calls.append((tool, kwargs))
        if self.interrupt:
            raise TimeoutError()
        return {"synthetic_ack": True}


class Terminal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name).resolve()/"s22plus-fixture-h0-20261216-1"
        (folder/"task-1").mkdir(parents=True)
        (folder/"v2-journal").mkdir()
        binding = dict(target=dict(serial="test", topology="fixture"), lane=dict(target=archive.TARGET))
        task = dict(**binding, N=dict(ap=dict(sha256=images.NATIVE)), A=dict(ap=dict(sha256=images.STOCK)),
                    operations=["mainline-ram"], operation_budget=1, seconds=2100, E=None,
                    recovery_mode="attended", review="synthetic")
        self.task = folder/"task-1/task.json"
        publish(self.task, task)
        pin = dict(path=str(self.task), size=len(encode(task)), sha256=fingerprint(task))
        conn = dict(task=pin, review=task["review"])
        publish(folder/"connector-preparation.json", conn)
        self.owner = Owner(folder, pin["sha256"], fingerprint(conn), fingerprint(binding),
                           images.NATIVE, images.STOCK)
        self.start = Evidence(self.owner, "UNUSED", True, True, True, True)
        self.restore = replace(self.start, state="STOPPED", stopped_recovery_verified=True, download_confirmed=True, n_intent=True)
        self.health = replace(self.restore, original_intent=True, original_complete=True,
                              download_confirmed=False)

    def test_handoff(self):
        port = Fake(self.start)
        for state, action in [(self.start, Action.START), (self.restore, Action.RECOVER),
                              (self.health, Action.HEALTH)]:
            port.facts = state
            self.assertEqual(submit_once(port, self.owner, action), "OBSERVE_ONLY")
            self.assertEqual(port.calls[-1], (action.value, dict(preparation_directory=str(self.owner.folder))))
            with self.assertRaises((FileExistsError, ValueError)):
                submit_once(port, self.owner, action)
        self.assertEqual(len(port.calls), 3)

    def test_a_interrupted_cannot_retry(self):
        port = Fake(replace(self.restore, state="WAITING_DOWNLOAD", stopped_recovery_verified=False))
        port.interrupt = True
        with self.assertRaises(TimeoutError):
            submit_once(port, self.owner, Action.CONTINUE)
        port.facts = self.restore
        with self.assertRaises((FileExistsError, ValueError)):
            submit_once(port, self.owner, Action.RECOVER)
        self.assertEqual(len(port.calls), 1)

    def test_recovery_after_settled_no_effect(self):
        normal = replace(self.restore, state="WAITING_DOWNLOAD", stopped_recovery_verified=False)
        port = Fake(normal)
        submit_once(port, self.owner, Action.CONTINUE)
        port.facts = self.restore
        with self.assertRaises(ValueError):
            submit_once(port, self.owner, Action.RECOVER)
        port.facts = replace(self.restore, within_window=False, continuation_settled_no_a=True)
        submit_once(port, self.owner, Action.RECOVER)
        self.assertEqual(len(port.calls), 2)

    def test_recovery_only_after_expiry(self):
        for state in (self.start, replace(self.restore, state="WAITING_DOWNLOAD", stopped_recovery_verified=False)):
            with self.assertRaises(ValueError):
                propose(self.owner, replace(state, within_window=False))
        for state, action in ((self.restore, Action.RECOVER), (self.health, Action.HEALTH)):
            self.assertEqual(propose(self.owner, replace(state, within_window=False)), action)
            with self.assertRaises(ValueError):
                propose(self.owner, replace(state, stopped_recovery_verified=False))

    def test_health_is_not_recovery(self):
        for e, a in ((self.health, Action.RECOVER), (self.restore, Action.HEALTH),
                     (self.start, Action.HEALTH), (self.health, Action.START)):
            fake = Fake(e)
            with self.assertRaises(ValueError):
                submit_once(fake, self.owner, a)
            self.assertFalse(fake.calls)

    def test_ambiguous_or_stale(self):
        for change in [dict(state="UNCERTAIN"), dict(state="CLOSED"), dict(state="RUNNING"),
                       dict(approval=1), dict(stopped_recovery_verified=False), dict(attended=False),
                       dict(current_target=False), dict(download_confirmed=False),
                       dict(original_intent=True), dict(original_complete=True), dict(n_intent=False)]:
            with self.assertRaises(ValueError):
                propose(self.owner, replace(self.restore, **change))

    def test_binding(self):
        for key in ("candidate", "original", "target", "task", "bundle", "binding"):
            owner = replace(self.owner, **{key: "different"})
            fake = Fake(replace(self.start, owner=owner))
            with self.assertRaises(ValueError):
                submit_once(fake, owner, Action.START)
            self.assertFalse(fake.calls)
        with self.assertRaises(ValueError):
            propose(replace(self.owner, task="foreign"), self.restore)

    def test_race(self):
        fake = Fake(self.start)
        with lock(self.owner.folder/"v2-journal"), self.assertRaises(BlockingIOError):
            submit_once(fake, self.owner, Action.START)
        with patch.object(fake, "evidence", side_effect=[self.start, replace(self.start, within_window=False)]):
            with self.assertRaises(ValueError):
                submit_once(fake, self.owner, Action.START)
        with self.assertRaises((FileExistsError, ValueError)):
            submit_once(fake, self.owner, Action.START)
        self.assertFalse(fake.calls)

    def test_bridge_snapshot(self):
        past = archive.Historical("x", {}, {}, dict(android_healthy=True))
        bridge = dict(worker_connected=True, device_authority=False, fresh_backend_per_request=True)
        status = dict(task_sha256="x", operation="mainline-ram", closed=True, grant_opened=True,
                      terminal_state=archive.HEALTHY, dispatch=dict(state="CLOSED_BY_ORIGINAL_OWNER"),
                      autonomous_request=dict(state="CLOSED_HEALTHY"),
                      continuations={k.value: dict(state="NOT_DISPATCHED") for k in Action if k!=Action.START})
        self.assertEqual(reconcile(bridge, status, past), "CLOSED_HISTORICAL_NO_REPLAY")
        for diff in (dict(closed=False), dict(task_sha256="other"), dict(terminal_state=None),
                     dict(dispatch=dict(state="DISPATCH_UNCERTAIN")), dict(continuations={})):
            with self.assertRaises(ValueError):
                reconcile(bridge, {**status, **diff}, past)
        with self.assertRaises(ValueError):
            reconcile(bridge, status, self.start)

    def test_timeline(self):
        events = [dict(event=name, seconds=i) for i, name in enumerate(archive.EVENTS)]
        events[-1]["status"] = "DURABLE_SESSION_CLOSE"
        self.assertEqual(archive.timeline(events, False), 2000)
        events[3].update(seconds=None, status="NOT_PROVED")
        self.assertEqual(archive.timeline(events, True), 2000)
        with self.assertRaises(ValueError):
            archive.timeline(events, False)
        events[5]["seconds"] = 3
        with self.assertRaises(ValueError):
            archive.timeline(events, True)


class Preparation(unittest.TestCase):
    def test_frozen_import_boundary(self):
        for path in FY.glob("*.py"):
            for node in ast.walk(ast.parse(load(path))):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    modules = [node.module] if isinstance(node, ast.ImportFrom) else [x.name for x in node.names]
                    for name in modules:
                        self.assertNotIn("s22plus", name)
                        self.assertNotIn("legacy", name)

    def test_unregistered_worker_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = root/"obs"
            publish(path, dict(bridge={}))
            with self.assertRaisesRegex(ValueError, "observation changed"):
                observe(path, None, root)

    def test_worker_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()

            def pin(name, data):
                (root/name).write_bytes(data)
                return dict(path=str(root/name), size=len(data), sha256=sha(data))
            a, b = pin("a", b"a"), pin("b", b"b")
            for resident, sources, verdict in (([a,a], [a,b], "PASS_GO"), ([a,a], [a,a], "PASS_GO"),
                                                ([a,b], [a,b], "HOLD")):
                review = pin("review", encode(dict(schema="s22plus-approved-terminal-review-v1",
                                                   scope="HOST_APPROVED_TASK_DISPATCH",
                                                   verdict=verdict, worker_sources=sources)))
                obs = pin("obs", encode(dict(bridge=dict(root=str(root), resident_sources=resident,
                                                       bridge_review=review))))
                pin("anchors", encode(dict(observation=obs["sha256"], review=review["sha256"])))
                with patch("terminal.ROOTS", root/"anchors"), self.assertRaisesRegex(ValueError, "worker review"):
                    observe(root/"obs", None, root)

    def test_wrong_ap(self):
        for original in (True, False):
            with self.assertRaises(ValueError):
                images.unpack(b"not a BOOT package", original)

    def test_staging(self):
        plan = dict(state="PREPARED_UNAUTHORIZED", vm="example", target=archive.TARGET,
                    transport="UNREGISTERED", missing=study.NEEDS)
        with tempfile.TemporaryDirectory() as tmp, patch.object(study, "STORE", Path(tmp).resolve()), \
                patch.object(study, "collect", return_value=(plan, {"ok": True}, b"N", b"A")):
            stage = study.stage("test", "example")
            self.assertFalse(stage["authority"])
            self.assertEqual(stage["physical_actions"], 0)
            self.assertEqual(stage["transport"], "UNREGISTERED")
            with self.assertRaises(ValueError):
                study.stage("test", "example")
            directory = study.STORE/"test"
            self.assertEqual(set(x.name for x in directory.iterdir()),
                             {"N.ap", "A.ap", "packet.json", "evidence.json"})
            (directory/"A.ap").unlink()
            (directory/"A.ap").write_bytes(b"foreign")
            with self.assertRaises(ValueError):
                study.verify("test")


def replay_pilot(name):
    """Optional on the original host. Replay real VM logs with simulated owner events."""
    status = study.verify(name)
    d = study.VM/status["vm"]
    proof = virt.replay(study.HOME, d)
    if encode(proof) != load(d/"verified.json"):
        raise ValueError("VM evidence drift")
    cases = {}
    for case, row in proof["cases"].items():
        t = Terminal()
        t.setUp()
        try:
            fake = Fake(t.start)
            submit_once(fake, t.owner, Action.START)
            # Supply explicit synthetic controller observations separately from the VM result.
            fake.facts = t.restore if row["fault"] else replace(
                t.restore, state="WAITING_DOWNLOAD", stopped_recovery_verified=False)
            selected = propose(t.owner, fake.facts)
            t.assertEqual(selected, Action.RECOVER if row["fault"] else Action.CONTINUE)
            submit_once(fake, t.owner, selected)
            fake.facts = replace(t.health, original_complete=False)
            with t.assertRaises(ValueError):
                submit_once(fake, t.owner, Action.RECOVER)
            fake.facts = t.health
            submit_once(fake, t.owner, Action.HEALTH)
            t.assertEqual(len(fake.calls), 3)
            t.assertEqual(fake.calls[-1][0], Action.HEALTH.value)
            cases[case] = dict(vm_samples=row["samples"], vm_fault=row["fault"],
                               simulated_only=[c[0] for c in fake.calls], uncertain_held=True)
        finally:
            t.doCleanups()
    return dict(scope="H0_VM_REAL_LOG_SYNTHETIC_OWNER", handset_effects=0, cases=cases)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--replay-pilot":
        print(json.dumps(replay_pilot(sys.argv[2]), indent=2))
    else:
        unittest.main()
