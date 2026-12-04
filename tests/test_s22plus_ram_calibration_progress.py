"""Host-side boundary evidence for the two fixed RAM calibration samples."""
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from mainline.s22plus_native_data_backup_h0 import receive_tls


class FragmentedInput(io.BytesIO):
    def read1(self, size):
        return super().read1(min(size, 7))


class CalibrationTests(unittest.TestCase):
    def run_measure(self, data, send):
        self.events = []
        with patch.object(receive_tls, 'SAMPLE_BYTES', 19):
            return receive_tls.measure(FragmentedInput(data), SimpleNamespace(sendall=send), bytes(range(32)),
                                       self.events.append)

    def test_exact_partial_second_sample(self):
        sent = []
        with self.assertRaises(EOFError):
            self.run_measure(bytes(19+13), sent.append)
        self.assertEqual(len(sent), 1)
        event = self.events[-1]
        self.assertEqual((event['sample'], event['received_bytes'], event['event']), (2, 13, 'sample_error'))
        self.assertEqual(len([e for e in self.events if e['event']=='ack_sent']), 1)

    def test_ack_error_preserves_start_and_does_not_retry(self):
        attempts = []
        def fail(data):
            attempts.append(data)
            raise BrokenPipeError
        with self.assertRaises(BrokenPipeError):
            self.run_measure(bytes(19), fail)
        self.assertEqual(len(attempts), 1)
        last = self.events[-1]
        self.assertEqual((last['event'],last['received_bytes'], last['error']), ('ack_error',19,'BrokenPipeError'))
        self.assertLessEqual(last['ack_started_ns'], last['at_ns'])
        self.assertFalse(any(e['event']=='ack_sent' for e in self.events))

    def test_both_acks_before_truncated_rate(self):
        sent = []
        with self.assertRaises(EOFError):
            self.run_measure(bytes(38)+b'S22BKRAT'+bytes(3), sent.append)
        self.assertEqual(len(sent), 2)
        acks = [e for e in self.events if e['event']=='ack_sent']
        self.assertEqual([e['sample'] for e in acks], [1,2])
        self.assertTrue(all(e['ack_started_ns']<=e['at_ns'] for e in acks))
        self.assertEqual(self.events[-1]['rate_received_bytes'],11)
        self.assertEqual(self.events[-1]['event'],'rate_error')

    def test_zero_bytes_before_first_ack(self):
        with self.assertRaises(EOFError):
            self.run_measure(b'', lambda _: self.fail('unexpected ACK'))
        self.assertEqual([e['event'] for e in self.events], ['sample_start','sample_error'])
        self.assertEqual(self.events[-1]['received_bytes'],0)
