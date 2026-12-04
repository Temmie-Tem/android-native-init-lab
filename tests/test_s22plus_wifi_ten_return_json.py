"""Host-only JSON persistence and return-intent checks for the ten-minute Wi-Fi collector."""
import copy
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'workspace/public/src'
sys.path[:0] = [str(SRC/'scripts/revalidation'), str(SRC/'scripts/host_tools'), str(SRC)]
from mainline.s22plus_wifi_ten_minute_h0 import collector
import s22plus_mainline_ufs_access_v1 as ufs
from s22plus_native_adapter_v3 import Adapter
from s22plus_native_records_v3 import pin, publish, read

# A refused final return and a completed Wi-Fi exchange in this specific historical run.
RUN = ufs.profile.ROOT / 'workspace/private/outputs/s22plus-wifi-45-50-h0-20261204-1/task-1'
CLOSURE_SHA = '39789684a6848b7d7263e4a6832ecf12e860faf07fa366db8f5c5893cfc646a7'


def partial_final(warm):
    """A signed partial exchange: one WLAN slot before the station disconnects."""
    key, identity, chain = (bytes([n])*32 for n in (1, 2, 3))
    frame = bytearray(collector.FINAL)
    frame[:40] = (b'G0QLWZ02' if warm else b'G0QLWZ01') + chain
    events = [(71010, 1), (71100, 13), (71101, 2), (72000, 3), (76000, 6)]
    status = collector.STATUS.index('STATION')
    count = 7
    first_close = 75400
    struct.pack_into('<22I', frame, 40, 77000, status, count, len(events), 1, 1, 1,
                     1, 1, 1, 0, 0, 0, 0, 0, 0, 1, first_close, first_close, 0, 0, 0)
    struct.pack_into('<7I', frame, 128, 1, 1, 0, 0, 0, 74000, first_close)
    offset = 128 + 28*collector.SLOTS
    for i, event in enumerate(events):
        struct.pack_into('<2I', frame, offset+8*i, *event)
    offset += 8*128
    for i in range(count):
        pos = offset + collector.ROW*i
        start = 70000+1000*i
        struct.pack_into('<2I', frame, pos, start, start+2)
        for j, mask in enumerate((15, 112, 128)):
            struct.pack_into('<III32sII', frame, pos+8+52*j, 0, mask, 0, b'qcom-cpufreq-hw', 0, 307200)
        for j in range(17):
            struct.pack_into('<2I', frame, pos+164+8*j, 0, 35000)
    struct.pack_into('<26I', frame, collector.FINAL-104, 0, 37, 0, 5, 0, 0, 1, 0, 1, 0, *([0]*16))
    offers = [dict(when=73900, limit=150000, first=0, last=0),
              dict(when=76500, status=status, count=count, first=first_close, last=first_close)]
    signed = collector.signed(key, identity, 64, bytes(frame))
    return collector.decode_final(signed, chain, key, identity, offers, [True], True, warm=warm)


class ReturnPersistenceTests(unittest.TestCase):
    def retained_operation(self):
        closed_path = RUN/'closed.json'
        self.assertEqual(pin(closed_path)['sha256'], CLOSURE_SHA)
        closed = read(closed_path)
        op = RUN/'operation-0001'
        self.assertEqual(pin(op/'operation.json'), closed['operation'])
        self.assertEqual(pin(op/'terminal.json'), closed['current_android_terminal'])
        return op

    def test_signed_rows_round_trip_through_the_record_store(self):
        for warm in (False, True):
            with self.subTest(warm=warm), tempfile.TemporaryDirectory() as tmp:
                facts = partial_final(warm)
                path = Path(tmp)/'intent.json'
                publish(path, {'link': {'result': {'wifi_ten': facts}}})
                saved = read(path)['link']['result']['wifi_ten']
                self.assertEqual(facts, saved)
                self.assertEqual(saved['slots'], [[1, 1, 0, 0, 0, 74000, 75400]])
                self.assertEqual(saved['events'][-1], [76000, 'disconnected'])
                self.assertEqual(saved['verdict'], 'NO_PROOF')

    @unittest.skipUnless((RUN/'closed.json').is_file(), 'requires retained S22+ ten-minute handset evidence')
    def test_original_pre_send_gate_and_missing_ack(self):
        op = self.retained_operation()
        adapter = Adapter(ufs.profile.ROOT, op)
        request = read(op/'operation.json')
        intent_path = op/'io-mainline-evidence/control-intent.json'
        self.assertEqual(pin(intent_path)['sha256'], '78f29ae7a861fb9da5bc428d7e2c7247b2bcdce9f36cf9bdafdd89567e8e23c5')
        original = read(intent_path)
        self.assertEqual(ufs.return_intent(adapter, request), original)
        self.assertEqual(original['link']['result']['wifi_ten']['verdict'], 'PASS_INSTALLED_WIFI_TEN_MINUTES')
        for name, timestamp in (('slots', -1), ('events', 0)):
            with self.subTest(name=name):
                altered = copy.deepcopy(original)
                altered['link']['result']['wifi_ten'][name][0][timestamp] += 1
                # Substitute only the saved comparison operand. The signed stream and
                # all SSH captures are independently rederived by the production gate.
                def read_comparison(path):
                    return altered if path == intent_path else read(path)
                with patch.object(ufs, 'read', side_effect=read_comparison):
                    with self.assertRaisesRegex(ValueError, 'ML030 return intent ordering'):
                        ufs.return_intent(adapter, request)
        self.assertFalse(read(op/'io-mainline-evidence/connection.json')['sent_complete_control'])
        with self.assertRaisesRegex(ValueError, 'ML030 return connection incomplete'):
            ufs.rederive_return(adapter, request)

    @unittest.skipUnless((RUN/'closed.json').is_file(), 'requires retained S22+ ten-minute handset evidence')
    def test_recovered_terminal_round_trip_without_row_conversion(self):
        from s22plus_native_session_v3 import SCHEMA, Session, Step

        op = self.retained_operation()
        adapter = Adapter(ufs.profile.ROOT, op)
        session = Session(ufs.profile.ROOT, op, adapter)
        steps = (Step('recover-android', 'transfer', 'A'), Step('recovery-health', 'health', 'A'))
        values = session.completed(steps)
        terminal = adapter.terminal(steps, values, session.request, recovered=True)
        terminal.update(schema=SCHEMA, operation_sha256=session.binding, grant=session.request['grant'],
                        recovered=True, research_closed=True)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'terminal.json'
            publish(path, terminal)
            self.assertEqual(read(path), terminal)

        # New verification passes the old ordering check and reaches the missing
        # control transmission. Every other field must match the immutable owner.
        historical = read(op/'terminal.json')
        self.assertEqual(historical['mainline']['evidence_error']['message'], 'ML030 return intent ordering')
        self.assertEqual(historical['mainline']['status'], 'NO_PROOF')
        self.assertEqual(historical['terminal_state'], 'ANDROID_CLOSED_HEALTHY')
        expected = copy.deepcopy(historical)
        expected['mainline']['evidence_error']['message'] = 'ML030 return connection incomplete'
        self.assertEqual(terminal, expected)
