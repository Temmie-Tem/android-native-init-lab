"""Offline checks for the SVO1 read and cancellation channels. No handset or network."""
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import MagicMock, patch

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src"
sys.path[:0] = [str(SRC), str(SRC / "scripts/revalidation"), str(SRC / "scripts/host_tools")]
import s22plus_observed_usb as usb
from mainline.s22plus_wdt_h0 import watchdog_owner as owner
from s22plus_native_records_v3 import pin, publish


def frame(n, tick, event=0, dropped=0, state=None, cookie=123):
    flow = [-1] * 9 if state is None else [45001, cookie, 2, 300, 200, 3, 100, 0, 7]
    return (n, tick, dropped, event, tick, 354, tick, 300, 1, 0, 1, 2, 3, 4, 5, 6,
            *flow, 1, -1 if state is None else state, -1 if state is None else 33)


class Frames(unittest.TestCase):
    def test_encoding_pacing_and_ring(self):
        s = usb.Stream()
        self.assertEqual(usb.FRAME.size, 224)
        for n in range(1, 65):
            v = frame(n, n * 1000, state=4 if n % 2 else 1)
            s.accept(n * usb.NS, usb.FRAME.unpack(usb.FRAME.pack(*v)))
        self.assertEqual((s.gaps, len(s.ring)), (0, 31))
        s.accept(68 * usb.NS, frame(68, 68000, dropped=3))
        self.assertEqual((s.gaps, s.drop), (1, 3))

    def test_reject_replay_bad_drops_and_bursts(self):
        s = usb.Stream()
        s.accept(1, frame(1, 1000))
        for at, v in [(1, frame(2, 2000)), (2, frame(2, 1999)), (2, frame(1, 2000)),
                      (2, frame(3, 3000)), (2, frame(2, 2000, state=7))]:
            with self.assertRaises(ValueError):
                s.accept(at, v)
        for n in range(2, 6):
            s.accept(n, frame(n, 1000 + n, event=2))
        with self.assertRaises(ValueError):
            s.accept(6, frame(6, 1006, event=2))
        s.accept(7, frame(6, 11002, event=2))

    def test_reject_invalid_sensors_and_endpoint(self):
        for i, bad in [(4, 1001), (5, 1251), (7, 380), (8, 2), (16, 0), (25, 0), (27, 0)]:
            row = list(frame(1, 1000, state=1))
            row[i] = bad
            with self.assertRaises(ValueError):
                usb.Stream().accept(1, tuple(row))

    def test_exact_and_eof(self):
        class Reader:
            parts = [b'ab', b'c', b'']

            def recv(self, _):
                return self.parts.pop(0)
        sock = Reader()
        self.assertEqual(usb.exact(sock, 3), b'abc')
        with self.assertRaises(EOFError):
            usb.exact(sock, 1)


class Cancellation(unittest.TestCase):
    def channel(self):
        c = object.__new__(usb.Channels)
        c.used, c.live, c.request = (threading.Event() for _ in range(3))
        c.live.set()
        c.active = lambda: True
        c.ctx, c.stream = "active", usb.Stream()
        return c

    def test_only_one_post_send_timeout_even_without_telemetry(self):
        for phase in ("first-byte", "headers", "body", "eof"):
            c = self.channel()
            trace = dict(phase=phase, sequence=8, body_bytes=180, port=45001)
            c.timeout(trace)
            c.timeout(dict(trace, phase="connect", sent=1))
            self.assertFalse(c.request.is_set())
            c.timeout(dict(trace, sent=1))
            self.assertTrue(c.request.is_set())
            c.timeout(dict(trace, sent=2, sequence=9))
            self.assertEqual((c.marker["request"], c.marker["last_seq"]), (8, 0))

    def test_no_channel_or_expired(self):
        c = self.channel()
        trace = dict(phase="body", sequence=8, body_bytes=180, port=45001, sent=1)
        c.live.clear()
        c.timeout(trace)
        c.live.set()
        c.active = lambda: False
        c.timeout(trace)
        self.assertFalse(c.request.is_set())

    def test_real_http_trace_before_body(self):
        for incoming, phase in [([], "first-byte"), ([b"HTTP/1.0 200"], "headers")]:
            conn = MagicMock()
            conn.__enter__.return_value = conn
            conn.getpeername.return_value = ("device", 8080)
            conn.getsockname.return_value = ("host", 45001)
            conn.getsockopt.side_effect = [b"lab0\x00", 1]
            conn.recv.side_effect = [*incoming, TimeoutError()]
            trace = dict(sequence=8)
            c = self.channel()
            with patch.object(owner.socket, "socket", return_value=conn), \
                    patch.object(owner.socket, "if_nametoindex", return_value=7), \
                    self.assertRaises(TimeoutError):
                owner._fixed_web("device", "host", "lab0", 7, b"", lambda: None, trace=trace)
            self.assertEqual((trace["phase"], trace["body_bytes"]), (phase, 0))
            c.timeout(trace)
            self.assertTrue(c.request.is_set())
            self.assertEqual((c.marker["phase"], c.marker["body_bytes"]), (phase, 0))

    def test_terminal_limits(self):
        self.assertTrue(usb.terminal(b'I1 1 E1 109 4 180 999\n'))
        for raw in (b'I1 1 L1 109 4 180 999\n', b'I1 1 E1 109 0 12 1\n',
                    b'I1 1 E1 109 4 181 1\n', b'I1 1 E1 109 1 0 1\nextra'):
            self.assertFalse(usb.terminal(raw))


class ChannelBinding(unittest.TestCase):
    """Exercise the host dispatcher with an in-memory TLS peer."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.c = c = object.__new__(usb.Channels)
        c.live, c.request, c.stop = (threading.Event() for _ in range(3))
        c.ctx, c.folder, c.interface, c.index = "current", self.folder, "dummy", 7
        c.local, c.peer, c.sockets = "local", "peer", {}
        c.boot = b'b' * 36 + b'\n'
        c.active = lambda: True
        c.request.set()
        c.marker = dict(at=500)
        self.conn = conn = MagicMock()
        conn.__enter__.return_value = conn
        conn.session_reused = False
        conn.version.return_value = "TLSv1.3"
        conn.selected_alpn_protocol.return_value = "svc1-cancel"
        conn.getpeercert.return_value = b'pin'
        conn.recv.return_value = b'SVO1' + c.boot
        ctx = MagicMock()
        ctx.wrap_socket.return_value = conn
        c.keys = {"cancel": (ctx, usb.hashlib.sha256(b'pin').hexdigest())}

    def dispatch(self, now=600):
        with patch.object(usb.socket, "socket") as sock, \
                patch.object(usb.socket, "if_nametoindex", return_value=7), \
                patch.object(usb, "clock", return_value=now):
            self.c.worker("cancel", 47651)
            sock.assert_called_once()
        self.assertFalse(self.c.live.is_set())

    def test_fresh_request(self):
        self.dispatch()
        self.conn.sendall.assert_called_once_with(b'END1' + self.c.boot)
        self.assertTrue((self.folder / 'cancel-sent.json').is_file())

    def test_delayed_request(self):
        self.dispatch(now=usb.NS + 500)
        self.conn.sendall.assert_not_called()
        self.assertFalse((self.folder / 'cancel-sent.json').exists())

    def test_wrong_role(self):
        self.conn.selected_alpn_protocol.return_value = "svc1-observe"
        self.dispatch()
        self.conn.sendall.assert_not_called()

    def test_wrong_boot(self):
        self.conn.recv.return_value = b'SVO1' + b'c' * 36 + b'\n'
        self.dispatch()
        self.conn.sendall.assert_not_called()

    def test_resumed_session(self):
        self.conn.session_reused = True
        self.dispatch()
        self.conn.sendall.assert_not_called()

    def test_wrong_key(self):
        self.conn.getpeercert.return_value = b'other'
        self.dispatch()
        self.conn.sendall.assert_not_called()

    def test_no_retry_after_failed_send(self):
        self.conn.sendall.side_effect = OSError()
        self.dispatch()
        self.conn.sendall.assert_called_once()
        self.assertFalse((self.folder / "cancel-sent.json").exists())


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.permit = dict(context="A", image="candidate", at=1)
        self.intent = dict(context="A", step=5, image="candidate")
        self.failure = dict(sequence=8, phase="body", port=45001, body_bytes=180, start=3, sent=4)
        self.cancel = dict(context="A", request=8, phase="body", port=45001, body_bytes=180,
                           at=12, sent=13, last_seq=2)
        self.partial = dict(context="A", steps=3, raw=b'I1 1 E1 109 1 3 1\n'.hex())

    def put(self, name, data):
        publish(self.p / name, data)
        return pin(self.p / name)

    def facts(self):
        result = dict(context="A", step=5, count=7, status="INCOMPLETE",
                      error="TimeoutError", failure=self.failure)
        lan = {"lan-result.json": self.put("lan-result.json", result),
               "lan-intent.json": self.put("lan-intent.json", self.intent)}
        self.put("observed-cancel.json", dict(context="A", at=2, role="cancel"))
        self.put("cancel-sent.json", self.cancel)
        self.put("early-report.json", self.partial)
        return dict(lan_observations=lan, disarm_verified_at=15, session_end="DISARMED",
                    idle_report=self.put("idle.json", dict(self.partial, at=14)))

    def test_disarm_and_send_are_distinct(self):
        facts = self.facts()
        for end, want in [("UNKNOWN", "UNCONFIRMED"), ("DISARMED", "EARLY_DISARMED")]:
            proof = usb.receipt(self.p, self.permit, dict(facts, session_end=end))
            self.assertEqual(proof["kind"], want)
        (self.p / 'cancel-sent.json').unlink()
        with self.assertRaises(ValueError):
            usb.receipt(self.p, self.permit, facts)

    def test_reject_wrong_context(self):
        self.cancel["context"] = "B"
        with self.assertRaises(ValueError):
            usb.receipt(self.p, self.permit, self.facts())

    def test_reject_before_http_send(self):
        self.failure["sent"] = 13
        with self.assertRaises(ValueError):
            usb.receipt(self.p, self.permit, self.facts())

    def test_reject_wrong_socket(self):
        self.failure["port"] += 1
        with self.assertRaises(ValueError):
            usb.receipt(self.p, self.permit, self.facts())

    def test_ambiguous_socket_cookies_and_incomplete_capture(self):
        facts = self.facts()
        self.put("observed-observe.json", dict(context="A", at=2, role="observe"))
        log = self.p / 'observer.bin'
        for cookie, want in [(123, "DRAINING"), (456, "UNAVAILABLE")]:
            blob = (usb.ROW.pack(5, *frame(1, 1000, state=1)) +
                    usb.ROW.pack(6, *frame(2, 2000, state=4, cookie=cookie)))
            log.write_bytes(blob)
            facts["service_observer"] = usb.receipt(self.p, self.permit, facts)
            self.assertEqual(usb.reduce_stream(self.p, self.permit, facts)["fault_flow"], want)
        log.write_bytes(blob[:-1])
        facts["service_observer"] = usb.receipt(self.p, self.permit, facts)
        with self.assertRaises(ValueError):
            usb.reduce_stream(self.p, self.permit, facts)


if __name__ == "__main__":
    unittest.main()
