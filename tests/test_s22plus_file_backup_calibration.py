import socket
import time
import unittest
from unittest.mock import patch

from mainline.s22plus_debian_file_backup_h0 import control


class FileBackupCalibration(unittest.TestCase):
    def deadline(self):
        return time.clock_gettime_ns(time.CLOCK_BOOTTIME) + 150_000_000

    def test_partial_sample_on_silent_connection(self):
        receiver, peer = socket.socketpair()
        events = []
        with receiver, peer, receiver.makefile('rb') as stream:
            peer.sendall(b'x' * 2048)
            with self.assertRaisesRegex(TimeoutError, 'file calibration deadline'):
                control.measure_calibration(stream, receiver, bytes(32), events.append, self.deadline())
        self.assertEqual(events[-1]['event'], 'sample_error')
        self.assertEqual(events[-1]['received_bytes'], 2048)

    def test_successful_rate_leaves_witness_connection_open(self):
        receiver, peer = socket.socketpair()
        with receiver, peer, receiver.makefile('rb') as stream:
            with patch.object(control.base, 'measure', return_value=b'12345678'):
                rate = control.measure_calibration(stream, receiver, bytes(32), None, self.deadline())
            self.assertEqual(rate, b'12345678')
            time.sleep(0.2)
            peer.sendall(b'witness')
            self.assertEqual(stream.read(7), b'witness')
