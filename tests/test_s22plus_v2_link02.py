"""Offline tests. Synthetic packets, fake LAN and a private capture directory."""
from dataclasses import replace
import hashlib
import hmac
import ipaddress
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"workspace/public/src/platform/controllers/fyg8_attended/link02"))
import receiver as rx

SEC = rx.SECOND
LAN = ipaddress.IPv4Interface((1, 24))  # synthetic, never routed
PEER = (str(LAN.ip+2), 44000)
BOOT = uuid.UUID(int=1)
ID = rx.Identity("11"*32, b"T"*32, b"K"*32)


def packet(**changes):
    fields = dict(key=ID.key, boot=BOOT.bytes, task=ID.task, nonce=b"N"*32,
                  magic=b"S22APTQ1", verb=5, length=60, purpose=rx.PURPOSE,
                  snap=rx.Snapshot(12, 0, 1, 1, 1, 0, 6, 1, 0, 90000, 32000, 35200))
    fields.update(changes)
    header = rx.HEADER.pack(*(fields[k] for k in ("magic", "verb", "boot", "nonce", "task", "length")))
    frame = header+fields["purpose"]+rx.SNAPSHOT.pack(*vars(fields["snap"]).values())
    return frame+hmac.digest(fields["key"], frame, "sha256")


class Link02(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT/"workspace/private/outputs")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = rx.raw.prepare_capture_dir(self.root)
        self.window = rx.Window(17*SEC, 2117*SEC, self.root/"closed.json")
        self.receiver = rx.Receiver(ID, BOOT, LAN, self.window)
        self.index = 0

    def capture(self, data, *, at=157*SEC, peer=PEER, image=ID.image):
        self.index += 1
        return rx.preserve(self.folder, self.index, at, peer, data, image)

    def test_raw_first_then_one_valid(self):
        self.assertEqual(rx.SIZE, 183)
        self.assertEqual(rx.PURPOSE, hashlib.sha256(b"FYG8-LINK02-DIAG-1").digest())
        bad = [b"", packet()[:-1], packet()+b"x", packet(magic=b"Q"*8), packet(verb=4),
               packet(length=41), packet(key=b"W"*32), packet(task=b"I"*32),
               packet(boot=uuid.UUID(int=2).bytes), packet(nonce=bytes(32)),
               packet(purpose=hashlib.sha256(b"FYG8/READY/1").digest())]
        for data in bad:
            handle = self.capture(data)
            self.assertEqual(stat.S_IMODE(handle.stdout_path.stat().st_mode), 0o400)
            self.assertFalse(self.receiver.accept(handle))
            self.assertEqual(handle.stdout_path.read_bytes(), data)
        self.assertEqual(self.receiver.result(), "DIAG_ABSENT")
        handle = self.capture(packet())
        self.assertTrue(self.receiver.accept(handle))
        self.assertFalse(self.receiver.accept(handle))
        self.assertFalse(self.receiver.accept(self.capture(packet(nonce=b"B"*32))))
        self.assertEqual(self.receiver.result(), "DIAG_WRITE_NO_ACCEPT")
        with self.assertRaises(ValueError):
            self.receiver.result(authenticated_usb=True)
        with self.assertRaises(rx.raw.RawCaptureError):
            rx.preserve(self.folder, self.index, 157*SEC, PEER, b"x", ID.image)

    def test_structural_negatives_with_good_mac(self):
        snap = rx.Snapshot(12, 0, 1, 1, 1, 0, 6, 1, 0, 90000, 32000, 35200)
        for changes in [dict(rc=13), dict(usb_errno=5), dict(start=31999), dict(when=115000),
                        dict(gate=0), dict(gate=12), dict(echo=0), dict(status=3),
                        dict(writes=2), dict(adapter=3), dict(have_last=0), dict(udc=10)]:
            self.assertFalse(self.receiver.accept(self.capture(packet(snap=replace(snap, **changes)))))
        # The route counter increments even if the strobe was suppressed.
        stale = replace(snap, gate=11, echo=0)
        self.assertTrue(self.receiver.accept(self.capture(packet(snap=stale))))
        self.assertEqual(self.receiver.report()["write_disposition"], "strobe_suppressed")

    def test_impossible_times_cannot_attribute_or_add_a_boot(self):
        guest = rx.Receiver(ID, None, LAN, self.window)
        snap = rx.Snapshot(12, 0, 1, 1, 1, 0, 6, 1, 0, 90000, 32000, 35200)
        no_write = replace(snap, writes=0, dispatch=0, echo=0, gate=0)
        impossible = [
            replace(snap, when=32000, dispatch=32000),
            replace(snap, when=35000, dispatch=35000),
            replace(snap, dispatch=88999, when=90000, udc=8),
            replace(snap, dispatch=35200, when=35201, udc=8),
            replace(snap, when=34999, dispatch=34999),
            replace(snap, dispatch=34999), replace(snap, dispatch=0),
            replace(snap, dispatch=90000), replace(snap, dispatch=90001, when=90002),
            replace(snap, when=35199), replace(snap, start=31999),
            replace(no_write, when=31999), replace(no_write, when=135000),
            replace(no_write, when=115000), replace(no_write, dispatch=35200),
            replace(no_write, gate=4, when=34999), replace(snap, udc=0),
            replace(no_write, gate=8), replace(no_write, start=89001),
            replace(snap, dispatch=89000, udc=8), replace(snap, when=35200, udc=8),
        ]
        for bad in impossible:
            data = packet(boot=uuid.UUID(int=2).bytes, snap=bad)
            self.assertEqual(data[-32:], hmac.digest(ID.key, data[:-32], "sha256"))
            self.assertFalse(guest.accept(self.capture(data)))
        self.assertEqual(guest.result(), "DIAG_ABSENT")
        self.assertIsNone(guest.record_boot)
        self.assertTrue(guest.accept(self.capture(packet())))
        for bad in impossible:
            self.assertFalse(guest.accept(self.capture(packet(boot=uuid.UUID(int=2).bytes, snap=bad))))
        self.assertFalse(guest.multiboot)
        self.assertEqual(guest.record_boot, BOOT)

    def check_cadence(self, sample, valid):
        with self.subTest(sample=sample):
            guest = rx.Receiver(ID, None, LAN, self.window)
            other = uuid.UUID(int=2)
            handle = self.capture(packet(boot=other.bytes, snap=sample))
            self.assertEqual(guest.accept(handle), valid)
            if valid:
                self.assertEqual(guest.record_boot, other)
                return
            self.assertIsNone(guest.record_boot)
            self.assertEqual(guest.result(), "DIAG_ABSENT")
            self.assertTrue(guest.accept(self.capture(packet())))
            self.assertFalse(guest.accept(handle))
            self.assertEqual(guest.record_boot, BOOT)
            self.assertEqual(guest.result(), "DIAG_WRITE_NO_ACCEPT")

    def test_first_poll_and_dwell_boundaries(self):
        sample = rx.Snapshot(12, 0, 1, 0, 0, 0, 0, 1, 0, 32000, 32000, 0)
        self.check_cadence(replace(sample, udc=0), True)  # immediate rejected peer
        for delta in (-1, 0, 1):
            self.check_cadence(replace(sample, when=32200+delta), delta >= 0)
            self.check_cadence(replace(sample, gate=4, when=35200+delta), delta >= 0)
            for start in (32000, 32713):
                dispatch = start+3200+delta
                write = replace(sample, gate=1, writes=1, echo=6, start=start, dispatch=dispatch)
                self.check_cadence(replace(write, when=dispatch), delta >= 0)
                self.check_cadence(replace(write, when=90000), delta >= 0)

    def test_post_dispatch_poll_boundary(self):
        sample = rx.Snapshot(12, 0, 1, 1, 1, 0, 6, 1, 0, 35200, 32000, 35200)
        self.check_cadence(sample, True)  # no later sample needed for NOT_ATTACHED
        for udc in (*range(2, 10), 254, 255):
            for delta in (-1, 0, 1):
                self.check_cadence(replace(sample, udc=udc, when=35400+delta), delta >= 0)

    def test_latched_gate_needs_time_for_a_different_sample(self):
        # Exact review counterexample, with valid HMAC both alone and as boot two.
        sample = rx.Snapshot(12, 0, 1, 9, 0, 0, 0, 8, 0, 32300, 32000, 0)
        self.check_cadence(sample, False)
        for gate, udc in ((9, 8), (9, 1), (2, 1), (2, 254), (2, 255)):
            for delta in (-1, 0, 1):
                self.check_cadence(replace(sample, gate=gate, udc=udc, when=32400+delta), delta >= 0)
        for gate in (4, 5, 6, 7, 11):
            for delta in (-1, 0, 1):
                self.check_cadence(replace(sample, gate=gate, when=35400+delta), delta >= 0)
        self.check_cadence(replace(sample, gate=3, when=35200), True)
        self.check_cadence(replace(sample, gate=10, when=32200), True)
        self.check_cadence(replace(sample, gate=0, when=32200), True)

    def test_guard_is_on_tick_entry_not_dispatch(self):
        sample = rx.Snapshot(12, 0, 1, 1, 1, 0, 6, 8, 0, 90000, 32000, 88800)
        pending = replace(sample, gate=0, writes=0, echo=0, udc=1, dispatch=0)
        for delta in (-1, 0, 1):
            self.check_cadence(replace(sample, dispatch=88800+delta), delta <= 0)
            self.check_cadence(replace(pending, start=88800+delta), delta <= 0)
            # The dwell comparison can run after the second tick entered.
            self.check_cadence(replace(pending, gate=4, start=88600+delta, when=92000), delta <= 0)
            self.check_cadence(replace(sample, udc=1, dispatch=90000+delta, when=90001), delta < 0)
        self.check_cadence(replace(sample, when=89000), True)

    def test_dispatch_and_last_udc_are_separate(self):
        snap = rx.Snapshot(12, 0, 1, 1, 1, 0, 6, 8, 0, 90000, 32000, 35200)
        for dispatch, when, udc in ((35200, 90000, 1), (35200, 90000, 8), (89999, 114999, 1)):
            for status, outcome in enumerate(("command_echo", "timeout", "protocol_error", "io_error")):
                sample = replace(snap, dispatch=dispatch, when=when, udc=udc, status=status, echo=0 if status else 6)
                guest = rx.Receiver(ID, None, LAN, self.window)
                self.assertTrue(guest.accept(self.capture(packet(snap=sample))))
                report = guest.report()
                self.assertEqual(report["result"], "DIAG_WRITE_NO_ACCEPT")
                self.assertEqual(report["dispatch_ms"], dispatch)
                self.assertEqual(report["last_udc"], "configured" if udc == 8 else "not attached")
                self.assertEqual(report["write_disposition"], outcome)

    def test_foreign_source_window_and_image(self):
        for peer in [(str(ip), 40000) for ip in (LAN.ip, LAN.network.network_address,
                     LAN.network.broadcast_address, LAN.ip+256)] + [(PEER[0], 0)]:
            self.assertFalse(self.receiver.accept(self.capture(packet(), peer=peer)))
        self.assertFalse(self.receiver.accept(self.capture(packet(), image="22"*32)))
        for at in (self.window.launch-1, self.window.end):
            self.assertFalse(self.receiver.accept(self.capture(packet(), at=at)))
        self.assertEqual(self.receiver.result(authenticated_usb=True), "ATTACHED")
        self.assertEqual(self.window.end, 257*SEC)
        self.window.grant_deadline = 850*SEC
        self.assertEqual(self.window.end, 170*SEC)
        self.assertTrue(self.receiver.accept(self.capture(packet(), at=self.window.end-1)))

    def test_passive_socket_and_closure(self):
        plan = dict(host=str(LAN), interface="fixture", ifindex=2)
        with patch.object(rx.socket, "if_nametoindex", return_value=2), \
             patch.object(rx.socket, "socket") as mock, patch.object(rx, "clock", return_value=157*SEC):
            sock = mock.return_value.__enter__.return_value

            def inputs(n):
                self.assertEqual(n, 184)
                if sock.recvfrom.call_count == 2:
                    self.window.closed.touch()
                return packet(), PEER

            sock.recvfrom.side_effect = inputs
            handles = rx.collect(self.folder, plan, self.window, ID)
            self.assertEqual(len(handles), 1)
            self.assertTrue(self.receiver.accept(handles[0]))
            self.assertEqual(rx.collect(self.folder, plan, self.window, ID), [])
            mock.assert_called_once_with(rx.socket.AF_INET, rx.socket.SOCK_DGRAM)
            self.assertNotEqual(rx.PORT, 48479)
            sock.bind.assert_called_once_with((str(LAN.ip), 48480))
            sock.send.assert_not_called()
            sock.sendto.assert_not_called()
            mock.return_value.__exit__.assert_called_once()

    def test_guest_assertion_is_separate_from_witness(self):
        handle = self.capture(packet())
        guest = rx.Receiver(ID, None, LAN, self.window)
        self.assertTrue(guest.accept(handle))
        self.assertIsNone(guest.boot)
        self.assertEqual(guest.record_boot, BOOT)
        self.assertEqual(guest.boot_provenance, "guest-asserted")
        self.assertEqual(guest.result(), "DIAG_WRITE_NO_ACCEPT")
        mismatch = self.capture(packet(boot=uuid.UUID(int=2).bytes))
        self.assertFalse(self.receiver.accept(mismatch))
        self.assertEqual(self.receiver.result(), "DIAG_ABSENT")
        self.assertTrue(self.receiver.accept(handle))
        self.assertFalse(self.receiver.accept(mismatch))
        self.assertEqual(self.receiver.record_boot, BOOT)
        self.assertEqual(self.receiver.boot_provenance, "corroborated")
        self.assertEqual(self.receiver.result(), "DIAG_WRITE_NO_ACCEPT")

    def test_only_valid_distinct_boot_changes_classification(self):
        guest = rx.Receiver(ID, None, LAN, self.window)
        other = uuid.UUID(int=2).bytes
        self.assertFalse(guest.accept(self.capture(packet(boot=bytes(16)))))
        first = self.capture(packet())
        self.assertTrue(guest.accept(first))
        record = guest.record
        alternate = replace(record, gate=10, writes=0, echo=0, dispatch=0)
        for handle in [first, self.capture(packet(snap=alternate, nonce=b"A"*32)),
                       self.capture(packet(boot=other, key=b"W"*32)),
                       self.capture(packet(boot=other, task=b"O"*32)),
                       self.capture(packet(boot=other, purpose=bytes(32))),
                       self.capture(packet(boot=other, snap=replace(record, rc=13))),
                       self.capture(packet(boot=other), at=self.window.end),
                       self.capture(packet(boot=other), image="22"*32)]:
            self.assertFalse(guest.accept(handle))
            self.assertIs(guest.record, record)
            self.assertEqual(guest.result(), "DIAG_WRITE_NO_ACCEPT")
        for handle in [self.capture(packet(boot=other, snap=alternate)), first,
                       self.capture(packet(boot=uuid.UUID(int=3).bytes))]:
            self.assertFalse(guest.accept(handle))
            self.assertEqual(guest.result(), "DIAG_AMBIGUOUS_MULTIBOOT")
            self.assertIs(guest.record, record)
            self.assertEqual(guest.record_boot, BOOT)

    def test_passive_capture_keeps_all_frames_across_boots(self):
        plan = dict(host=str(LAN), interface="fixture", ifindex=2)
        packets = [b"bad", packet(), packet(), packet(boot=uuid.UUID(int=2).bytes)]
        with patch.object(rx.socket, "if_nametoindex", return_value=2), \
             patch.object(rx.socket, "socket") as mock, patch.object(rx, "clock", return_value=157*SEC):
            sock = mock.return_value.__enter__.return_value

            def inputs(n):
                i = sock.recvfrom.call_count-1
                if i == len(packets):
                    self.window.closed.touch()
                    raise rx.socket.timeout
                return packets[i], PEER

            sock.recvfrom.side_effect = inputs
            handles = rx.collect(self.folder, plan, self.window, ID)
        guest = rx.Receiver(ID, None, LAN, self.window)
        self.assertEqual(guest.consume(handles), "DIAG_AMBIGUOUS_MULTIBOOT")
        self.assertEqual([rx.raw.read_stdout(h, maximum=rx.SIZE+1) for h in handles], packets)
        self.assertEqual(self.receiver.consume(handles), "DIAG_WRITE_NO_ACCEPT")

    def test_modified_handle(self):
        handle = self.capture(packet())
        handle.stdout_path.chmod(0o600)
        handle.stdout_path.write_bytes(packet(nonce=b"X"*32))
        with self.assertRaises(rx.raw.RawCaptureError):
            self.receiver.accept(handle)

    def test_saturation_limits_boot_conclusions_to_retained_frames(self):
        plan = dict(host=str(LAN), interface="fixture", ifindex=2)
        self.assertEqual((rx.LIMIT, rx.CAPTURE_BYTES), (64, 184))
        packets = [packet()+b"x"]*63+[packet(), packet(boot=uuid.UUID(int=2).bytes)]
        with patch.object(rx.socket, "if_nametoindex", return_value=2), \
             patch.object(rx.socket, "socket") as mock, patch.object(rx, "clock", return_value=157*SEC), \
             patch.object(rx.time, "sleep", side_effect=lambda _: self.window.closed.touch()):
            sock = mock.return_value.__enter__.return_value
            sock.recvfrom.side_effect = [(data, PEER) for data in packets]
            handles = rx.collect(self.folder, plan, self.window, ID)
            self.assertEqual(sock.recvfrom.call_count, 64)
        self.assertTrue(handles.saturated)
        self.assertEqual(len(handles), 64)
        self.assertEqual([h.stdout_path.stat().st_size for h in handles], [184]*63+[183])
        guest = rx.Receiver(ID, None, LAN, self.window)
        self.assertEqual(guest.consume(handles), "DIAG_WRITE_NO_ACCEPT")
        self.assertTrue(guest.report()["capture_saturated"])
        self.assertEqual(guest.report()["retained"], 64)
        self.assertFalse(guest.multiboot)
        with self.assertRaises(ValueError):
            rx.preserve(self.folder, 64, 157*SEC, PEER, packets[-1], ID.image)
        with self.assertRaises(ValueError):
            rx.preserve(self.folder, 0, 157*SEC, PEER, bytes(185), ID.image)


if __name__ == "__main__":
    unittest.main()
