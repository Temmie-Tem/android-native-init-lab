"""No live USB. Synthetic companion-port timelines and the public registration."""
import errno
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parents[1]/"workspace/public/src/platform/controllers/fyg8_attended"
sys.path.insert(0, str(HERE/"link"))
import port_trace as trace


class HostTrace(unittest.TestCase):
    def test_pair_and_no_other_port(self):
        lane = trace.access.target.lane
        stock = trace.port_file(lane.SOURCE_TOPOLOGY)
        candidate = trace.port_file(lane.CANDIDATE_TOPOLOGY)
        self.assertNotEqual(stock, candidate)
        for path in (stock, candidate):
            self.assertTrue(path.is_relative_to("/sys/bus/usb/devices"))
            self.assertEqual(path.name, "state")
        for other in ("usb:0-99", "usb:../state", lane.SOURCE_TOPOLOGY+"/device"):
            with self.assertRaises(ValueError):
                trace.port_file(other)

    def test_missing_state_is_not_negative_contact(self):
        path = Mock()
        for code, expected in ((errno.ENOENT, "missing"), (errno.EIO, "unreadable")):
            path.read_bytes.side_effect = OSError(code, "state")
            self.assertEqual(trace.sample(path), expected)
        path.read_bytes.side_effect = None
        for val in (b"not attached", b"configured", b"suspended", b"default"):
            path.read_bytes.return_value = val + b"\n"
            self.assertEqual(trace.sample(path), val.decode())
        path.read_bytes.return_value = b"?\n"
        self.assertEqual(trace.sample(path), "unrecognized")

    def test_compare_lanes_within_window(self):
        rows = [
            (0, 0, "configured", "configured", 1),
            (1, 10, "configured", "not attached", 11),
            (2, 20, "not attached", "not attached", 21),
            (3, 30, "not attached", "default", 31),
            (4, 40, "not attached", "addressed", 41),
            (5, 50, "configured", "missing", 51),
            (6, 60, "configured", "configured", 61)]
        r = trace.port_summary(rows, 10, 60)
        self.assertEqual(r["samples"], 5)
        self.assertEqual([s for _, s in r["candidate_changes_ms"]],
                         ["not attached", "default", "addressed", "missing"])
        self.assertTrue(r["stock_control"])

    def test_sampling_gaps_and_missing_control(self):
        row = (0, 1, "missing", "not attached", 1000000)
        r = trace.port_summary([row], 0, 250000000)
        self.assertEqual(r["max_gap_ms"], 249)
        self.assertFalse(r["stock_control"])
        empty = trace.port_summary([], 0, 250000000)
        self.assertEqual(empty["samples"], 0)
        self.assertEqual(empty["max_gap_ms"], 250)
        self.assertFalse(empty["stock_control"])

    def test_bad_clock_and_discontinuous_trace(self):
        start = (0, 0, "configured", "missing", 5)
        for bad in [(2, 6, "configured", "missing", 10), (1, 4, "default", "missing", 8),
                    (1, 9, "default", "missing", 8), (1, 9, "absent", "missing", 10)]:
            with self.assertRaises(ValueError):
                trace.port_summary([start, bad], 0, 20)

    def test_observation_is_bounded_and_separate(self):
        import json
        import tempfile
        from contextlib import ExitStack
        from types import SimpleNamespace
        import s22plus_mainline_terminal_v1 as entry

        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp).resolve()
            base = root/"fixture"
            folder = base/"task-1"
            folder.mkdir(parents=True)
            task = trace.publish(folder/"task.json", dict(
                N="fixture", target=dict(topology=trace.access.target.lane.SOURCE_TOPOLOGY),
                recovery_mode="attended", operation_budget=1))
            trace.publish(folder/"grant.json", dict(host_boot="fake", task=task,
                          opened_ns=trace.NS, deadline_ns=500*trace.NS))
            out = root/"evidence"
            stack.enter_context(patch.object(trace, "ROOT", root))
            stack.enter_context(patch.object(trace, "OUT", out))
            stack.enter_context(patch.object(trace.m4, "LINK", {"study": SimpleNamespace(owner="fixture")}))
            stack.enter_context(patch.object(trace.m4, "image_for", return_value="fixture"))
            bundle = stack.enter_context(patch.object(entry, "bundle", return_value=dict(task=task)))
            stack.enter_context(patch.object(trace, "host_boot", return_value="fake"))
            clock = stack.enter_context(patch.object(trace, "clock"))
            read_state = stack.enter_context(patch.object(trace, "sample", side_effect=["configured", "not attached"]))
            stack.enter_context(patch.object(trace.time, "sleep"))
            stack.enter_context(patch("builtins.print"))
            clock.return_value = 46*trace.NS
            with self.assertRaisesRegex(ValueError, "old or foreign task"):
                trace.acquire("study")
            read_state.assert_not_called()
            self.assertFalse(out.exists())
            clock.side_effect = [x*trace.NS for x in (1, 1, 2, 2, 241, 241)]
            trace.acquire("study")
            bundle.assert_called_with(root, base, current=True, approval=True)
            dest = out/task["sha256"]
            stream = trace.verify(trace.read(dest/"end.json")["stream"])
            self.assertEqual(json.loads(stream.read_bytes()), [0, 2*trace.NS, "configured",
                                                               "not attached", 2*trace.NS])
            self.assertEqual(sorted(p.name for p in folder.iterdir()), ["grant.json", "task.json"])
            self.assertEqual(read_state.call_count, 2)
            clock.side_effect = None
            clock.return_value = 2*trace.NS
            with self.assertRaises(FileExistsError):
                trace.acquire("study")
            self.assertEqual(read_state.call_count, 2)

    def test_no_inferred_interface_or_signed_state(self):
        for err, state in (("wrong USB device on the bound path", "DESCRIPTOR_MISMATCH"),
                           ("NCM interface identity differs", "INTERFACE_MISMATCH"),
                           ("bad record", "INVALID_OR_INCOMPLETE")):
            with patch.object(trace.access, "endpoint", side_effect=ValueError(err)):
                self.assertEqual(trace.census(None, {}), state)
        with patch.object(trace.access, "endpoint", return_value=None):
            for code, state in ((b"null", "DESCRIPTOR_ONLY"), (b"2", "PORT_ABSENT")):
                data = b'{}\n{"errno":'+code+b'}\n{}'
                with patch.object(trace.access.raw, "read_stdout", return_value=data):
                    self.assertEqual(trace.census(None, {}), state)


class PublicRegistration(unittest.TestCase):
    def test_attended_sibling_only(self):
        m = trace.m4
        link = m.LINK["link-20261216-1"]
        parent = m.BRIDGE["bridge-20261216-2"]
        self.assertEqual(link.previous_owner, parent.owner)
        self.assertEqual(link.scope, parent.scope)
        self.assertNotEqual(link.ap, parent.ap)
        self.assertNotEqual(link.seal, parent.seal)
        self.assertTrue(m.registered_v2(link))
        self.assertFalse(m.is_session(link))
        self.assertIn(link, m.V2_ATTENDED)

    def test_catalog_not_interchangeable(self):
        m = trace.m4
        c = m.attended_registry
        row = trace.read(trace.ROOT/c.LINK_CATALOG)
        original = c.read
        for key in ("after", "family", "previous", "init", "transport", "network_sha256"):
            broken = dict(row, **{key: row["ap"]})
            with self.subTest(key=key), patch.object(c, "read", side_effect=lambda path:
                 broken if path == trace.ROOT/c.LINK_CATALOG else original(path)):
                with self.assertRaises(ValueError):
                    c.load_link(m.Release, m.BRIDGE)


if __name__ == "__main__":
    unittest.main()
