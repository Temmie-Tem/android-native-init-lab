"""No physical tty, USB inventory or network required."""
import errno
import hashlib
import json
import threading
import os
from pathlib import Path
import stat
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ACM = Path(__file__).resolve().parents[1]/"workspace/public/src/platform/base_v2/acm"
with patch.object(sys, "path", [str(ACM), *sys.path]), patch.dict(sys.modules):
    import collect
    import board
    # board extends sys.path with directories that hold other vm.py modules;
    # load the ACM one from its own file so the name cannot be shadowed.
    import importlib.util
    _spec = importlib.util.spec_from_file_location("acm_vm", ACM/"vm.py")
    vm = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(vm)


class Console(unittest.TestCase):
    def test_permission_race_and_replacement(self):
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        match = ("ttyACM3", os.fstat(slave).st_rdev, 11)
        replacement = (*match[:2], 12)
        denied = PermissionError(errno.EACCES, "udev")
        grace = {}
        with (patch.object(collect, "discover", side_effect=[match, replacement,
                                                            replacement, replacement, replacement]),
              patch.object(os, "open", side_effect=[denied, denied, slave]) as opened,
              patch.object(time, "sleep") as sleep):
            self.assertIsNone(collect.connect("1-2", "fixture", grace=grace))
            self.assertEqual(opened.call_count, 1)
            self.assertEqual(collect.connect("1-2", "fixture", grace=grace), slave)
            self.assertEqual(set(grace), {match, replacement})
            self.assertEqual(sleep.call_count, 2)
            os.write(master, b"first\n")
            self.assertEqual(os.read(slave, 6), b"first\n")

    def test_persistent_permission_error_and_cancellation(self):
        for cancel in (False, True):
            now = [0.]
            def tick(seconds):
                now[0] += seconds
            with (self.subTest(cancel=cancel), patch.object(collect, "boottime", side_effect=lambda: now[0]),
                  patch.object(collect, "discover", return_value=("ttyACM1", 1, 2)),
                  patch.object(os, "open", side_effect=PermissionError(errno.EACCES, "denied")) as opened,
                  patch.object(time, "sleep", side_effect=tick), self.assertRaises(PermissionError)):
                collect.connect("1-2", "fixture", cancelled=lambda: cancel and now[0] > 0)
            self.assertAlmostEqual(now[0], .05 if cancel else collect.UDEV_GRACE)
            self.assertAlmostEqual(opened.call_count, 1 if cancel else collect.UDEV_GRACE/.05, delta=0 if cancel else 1)

    def test_rediscovery_does_not_renew_permission_grace(self):
        match = ("ttyACM3", 1, 11)
        grace = {}
        with (patch.object(collect, "discover", side_effect=[match, None, match]),
              patch.object(os, "open", side_effect=PermissionError(errno.EACCES, "udev")),
              patch.object(collect, "boottime", return_value=0.) as now, patch.object(time, "sleep") as sleep):
            self.assertIsNone(collect.connect("1-2", "fixture", grace=grace))
            now.return_value = collect.UDEV_GRACE
            with self.assertRaises(PermissionError):
                collect.connect("1-2", "fixture", grace=grace)
            sleep.assert_called_once()

    def test_additive(self):
        settings = (ACM/"console.config").read_text().splitlines()
        original = (ACM.parent/"l1.config").read_text().splitlines()[0]
        self.assertEqual(settings, ["CONFIG_U_SERIAL_CONSOLE=y",
                                    original.replace("console=tty0", "console=ttyGS0,115200 console=tty0")])
        old = '    if(symlink("functions/ncm.usb0","configs/c.1/ncm.usb0"))return errno;'
        bind = '    if((e=put("UDC",udc)))return e;'
        new = board.gadget(old+"\n"+bind)
        self.assertTrue(new.startswith(old) and new.endswith(bind))
        self.assertIn('acm.console/port_num', new)
        self.assertIn('acm.console/console', new)
        self.assertEqual(new.count('symlink("functions/acm.console"'), 1)
        with self.assertRaises(ValueError):
            board.gadget(old+old)

    def test_match_and_rediscover(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            node = root/"ttyACM1"
            dev = root/"1-2"
            interface = dev/"1-2:1.2"
            interface.mkdir(parents=True)
            node.mkdir()
            (node/"device").symlink_to(interface)
            (root/"cdc_acm").mkdir()
            (interface/"driver").symlink_to(root/"cdc_acm")
            expected = {node/"dev":"166:1", dev/"idVendor":"1d6b", dev/"idProduct":"0104",
                        dev/"product":"G0Q RAM Canary", dev/"serial":"fixture",
                        interface/"bInterfaceNumber":"02", interface/"bInterfaceClass":"02",
                        interface/"bInterfaceSubClass":"02"}
            for key, val in expected.items():
                key.write_text(val+"\n")
            self.assertIsNone(collect.discover("1-2", "wrong", root))
            self.assertIsNone(collect.discover("1-3", "fixture", root))
            self.assertEqual(collect.discover("1-2", "fixture", root)[0], "ttyACM1")
            node.rename(root/"ttyACM7")
            self.assertEqual(collect.discover("1-2", "fixture", root)[0], "ttyACM7")
            (interface/"bInterfaceSubClass").write_text("0d")
            self.assertIsNone(collect.discover("1-2", "fixture", root))

    def test_capture_across_eof(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(collect, "PRIVATE", Path(tmp)):
            folder = Path(tmp)/"logs"
            def open_pipe():
                if not chunks:
                    return None
                r, w = os.pipe()
                os.write(w, chunks.pop(0))
                os.close(w)
                return r
            chunks = [b"first\r\n", b"\xffsecond"]
            expected = b"".join(chunks)
            with collect.capture(folder) as log:
                losses = []
                count = collect.follow(open_pipe, log, time.monotonic()+0.4, disconnected=lambda: losses.append(1))
                self.assertEqual(len(losses), 2)
                self.assertEqual(count, len(expected))
            path = Path(log.name)
            self.assertEqual(path.read_bytes(), expected)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o400)
            with self.assertRaises(ValueError), collect.capture(folder.parent.parent):
                pass

    def test_storage_error_does_not_reconnect(self):
        r, w = os.pipe()
        os.write(w, b"test")
        os.close(w)
        with patch.object(collect, "record", side_effect=OSError(errno.EIO, "disk")), self.assertRaises(OSError):
            collect.follow(lambda:r, None, time.monotonic()+1)

    def test_diagnostic_absence_silence_error_and_bytes(self):
        for outcome in ("ABSENT", "SILENT", "ERROR", "DATA"):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as tmp, patch.object(
                    collect, "PRIVATE", Path(tmp)):
                folder = Path(tmp)/"acm"
                r, w = os.pipe()
                try:
                    def connect(port, serial, *, cancelled, grace):
                        self.assertFalse(cancelled())
                        self.assertEqual((port, serial), ("1-2", "fixture"))
                        if outcome == "ABSENT":
                            return None
                        if outcome == "ERROR":
                            raise PermissionError(errno.EACCES, "denied")
                        return os.dup(r)
                    if outcome == "DATA":
                        os.write(w, b"kernel\r\n")
                    with patch.object(collect, "connect", connect):
                        collect.diagnostic(folder, "1-2", "fixture", collect.boottime()+0.05, threading.Event())
                finally:
                    os.close(r)
                    os.close(w)
                result = json.loads((folder/"result.json").read_text())
                raw = (folder/result["log"]).read_bytes()
                self.assertTrue(result["diagnostic_only"])
                self.assertEqual(result["status"], outcome)
                self.assertEqual(raw, b"kernel\r\n" if outcome == "DATA" else b"")
                self.assertEqual((result["bytes"], result["sha256"]), (len(raw), hashlib.sha256(raw).hexdigest()))

    def test_stop_cancels_absent_reader(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(collect, "PRIVATE", Path(tmp)), patch.object(
                collect, "connect", return_value=None):
            folder = Path(tmp)/"acm"
            stop = threading.Event()
            with self.assertRaises(ValueError):
                collect.diagnostic(folder, "1-2", "fixture", 0, stop)
            stop.set()
            collect.diagnostic(folder, "1-2", "fixture", collect.boottime()+60, stop)
            collect.connect.assert_not_called()
            self.assertFalse(folder.exists())

    def test_fault_provenance(self):
        lines = ("L1 boot current\ntty0 -WU (EC     )\nttyGS0 -W- (E   p  )\n"
                 "USB 0 02 0d\nUSB 1 0a 00\nUSB 2 02 02\nUSB 3 0a 00\n"
                 "L1 panic softlockup: hung tasks\n")
        times = dict(induce=3, acm=15, reset=20)
        data = b"ACM ready current\nBUG: soft lockup - CPU#1 stuck\nKernel panic - not syncing: softlockup: hung tasks\n"
        vm.check_acm("soft", data, lines, times)
        for bad in (b"", lines.encode(), data.replace(b"current", b"other"), data+data,
                    data.replace(b"soft lockup", b"missing"), data[:-1]):
            with self.assertRaises(ValueError):
                vm.check_acm("soft", bad, lines, times)
        for bad in (lines.replace("02 02", "02 0d"), lines.replace("E   p", "EC  p")):
            with self.assertRaises(ValueError):
                vm.check_acm("soft", data, bad, times)
        with self.assertRaises(ValueError):
            vm.check_acm("soft", data, lines, times | dict(acm=20))


if __name__ == "__main__":
    unittest.main()
