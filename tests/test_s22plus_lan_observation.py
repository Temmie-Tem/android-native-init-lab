"""Synthetic admission and partial LAN records. Never use live interfaces or credentials."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1] / 'workspace/public/src'
sys.path.insert(0, str(SRC / 'platform/controllers/fyg8_attended/lan'))
from assessment import classify, sustain, pin
import s22plus_v2_attended_registry as catalog
import s22plus_mainline_access_v1 as access


class Partial(unittest.TestCase):
    def save(self, name, value):
        path = self.folder / (name + '.json')
        path.write_text(json.dumps(value))
        return pin(path)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        self.cpu = dict(case='lan180', first_step=9, status='MEASURED')
        boot = '00000000-0000-0000-0000-000000000001'
        identity = dict(boot=boot, task='fixture', image='control')
        self.save('consumed', dict(identity, context='first'))
        self.switch = dict(identity, received=self.save('received', dict(station='192.168.1.2')))
        self.save('switch-consumed', self.switch)
        self.save('perf-start', dict(context='first', step=10))
        self.save('step-0a', dict(at=10))
        self.digest = hashlib.sha256(boot.encode() + b'\n' + b'Z' * (sustain.SIZE - 37)).digest()
        base = dict(context='first', step=10, response_bytes=sustain.SIZE, min_period_ns=0)
        self.save('lan-intent', dict(base, image='control', peer=['192.168.1.2', 8080],
                                     expected=self.digest.hex(), seconds=180))
        self.row = dict(base, status='INCOMPLETE', count=0, ended=50,
                        completed_sha256=hashlib.sha256(b'').hexdigest(),
                        failure=dict(phase='connect', at=42, sequence=1, wire_bytes=0, body_bytes=0, start=30))
        self.save('lan-result', self.row)
        self.samples = self.folder / 'lan-samples.bin'
        self.samples.write_bytes(b'')

    def test_zero_successes(self):
        result = classify(self.folder, self.cpu)
        self.assertEqual((result['status'], result['phase'], result['completed'], result['partial']),
                         ('INCOMPLETE', 'connect', 0, 'verified'))
        self.assertIsNone(result['mbps'])

    def test_absent_evidence(self):
        (self.folder / 'lan-intent.json').unlink()
        self.save('lan-result', dict(self.row, failure=dict(phase='first-ssh', at=42)))
        self.assertEqual(classify(self.folder, self.cpu),
                         dict(status='NO_REQUEST_EVIDENCE', phase='first-ssh', mbps=None))
        (self.folder / 'lan-result.json').unlink()
        self.assertEqual(classify(self.folder, self.cpu), dict(status='MISSING', mbps=None))

    def test_failure_at_flush_stays_incomplete(self):
        blob = sustain.WIRE.pack(12, 13, 20, 34567, self.digest)
        self.samples.write_bytes(blob)
        self.save('lan-result', dict(self.row, failure=dict(phase='flush', at=42), count=1,
                                     completed_sha256=hashlib.sha256(blob).hexdigest()))
        result = classify(self.folder, self.cpu)
        self.assertEqual((result['phase'], result['partial'], result['mbps']), ('flush', 'verified', None))
        self.samples.write_bytes(blob[:-1] + bytes([blob[-1] ^ 1]))
        with self.assertRaises(ValueError):
            classify(self.folder, self.cpu)

    def test_mixed_evidence(self):
        for edit in (dict(context='second'), dict(count=1), dict(completed_sha256='0'*64),
                     dict(failure=dict(self.row['failure'], sequence=2)), dict(status='ENDED')):
            self.save('lan-result', dict(self.row, **edit))
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                classify(self.folder, self.cpu)
        self.save('lan-result', self.row)
        self.save('switch-consumed', dict(self.switch, boot='different'))
        with self.assertRaises(ValueError):
            classify(self.folder, self.cpu)


class Adapter(unittest.TestCase):
    def setUp(self):
        self.plan = dict(host='192.168.1.1/24', interface='lab0', ifindex=4)
        self.mac = '02:00:00:00:00:01'
        self.row = dict(ifname='lab0', ifindex=7, address=self.mac, operstate='UP', link_type='ether',
                        flags=['LOWER_UP'], addr_info=[dict(family='inet', local='192.168.1.1', prefixlen=24)])
        self.route = dict(dst='192.168.1.2', dev='lab0', prefsrc='192.168.1.1')

    def observe(self, *, fresh=False):
        replies = [json.dumps([v]).encode() for v in (self.row, self.route)]
        with patch.object(access, 'host_command'), patch.object(access, 'require_host'), \
                patch.object(access.raw, 'read_stdout', side_effect=replies), patch.object(catalog, 'pin'):
            return catalog.observe({}, None, self.plan, '192.168.1.2', self.mac, remeasure=fresh)

    def test_only_prepare_can_remeasure(self):
        with self.assertRaises(ValueError):
            self.observe()
        plan = self.observe(fresh=True)['plan']
        self.assertEqual(plan, dict(self.plan, ifindex=7))
        self.plan = plan
        self.assertEqual(self.observe()['plan'], plan)
        self.row['ifindex'] = 8
        with self.assertRaises(ValueError):
            self.observe()

    def test_wrong_interface_prefix_or_route(self):
        for row, route in ((dict(address='02:00:00:00:00:02'), {}),
                           (dict(addr_info=[dict(self.row['addr_info'][0], prefixlen=16)]), {}),
                           ({}, dict(dev='lab1')), ({}, dict(gateway='192.168.1.3'))):
            with self.subTest(row=row, route=route), patch.dict(self.row, row), patch.dict(self.route, route):
                with self.assertRaises(ValueError):
                    self.observe(fresh=True)


if __name__ == '__main__':
    unittest.main()
