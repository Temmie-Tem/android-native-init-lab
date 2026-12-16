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
                  snap=rx.Snapshot(12, 0, 1, 1, 1, 0, 6, 1, 0, 90000, 32000))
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
        self.assertEqual(self.receiver.result(), "DIAG_WRITE_NO_ATTACH")
        with self.assertRaises(ValueError):
            self.receiver.result(authenticated_usb=True)
        with self.assertRaises(rx.raw.RawCaptureError):
            rx.preserve(self.folder, self.index, 157*SEC, PEER, b"x", ID.image)

    def test_structural_negatives_with_good_mac(self):
        snap = rx.Snapshot(12, 0, 1, 1, 1, 0, 6, 1, 0, 90000, 32000)
        for changes in [dict(rc=13), dict(usb_errno=5), dict(start=31999), dict(when=115000),
                        dict(gate=0), dict(gate=12), dict(echo=0), dict(status=3),
                        dict(writes=2), dict(adapter=3), dict(have_last=0), dict(udc=10)]:
            self.assertFalse(self.receiver.accept(self.capture(packet(snap=replace(snap, **changes)))))
        # The route counter increments even if the strobe was suppressed.
        stale = replace(snap, gate=11, echo=0)
        self.assertTrue(self.receiver.accept(self.capture(packet(snap=stale))))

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

    def test_pending_boot_does_not_self_authenticate(self):
        handle = self.capture(packet())
        pending = rx.Receiver(ID, None, LAN, self.window)
        self.assertFalse(pending.accept(handle))
        self.assertEqual(pending.result(), "DIAG_ABSENT")
        self.assertTrue(self.receiver.accept(handle))

    def test_modified_handle(self):
        handle = self.capture(packet())
        handle.stdout_path.chmod(0o600)
        handle.stdout_path.write_bytes(packet(nonce=b"X"*32))
        with self.assertRaises(rx.raw.RawCaptureError):
            self.receiver.accept(handle)


if __name__ == "__main__":
    unittest.main()
