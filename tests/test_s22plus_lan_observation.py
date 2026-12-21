"""Synthetic admission and partial LAN records. Never use live interfaces or credentials."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

SRC = Path(__file__).resolve().parents[1] / 'workspace/public/src'
sys.path.insert(0, str(SRC / 'platform/controllers/fyg8_attended/lan'))
from assessment import classify, sustain, pin
import s22plus_v2_attended_registry as catalog
import s22plus_mainline_access_v1 as access
import s22plus_mainline_m4_v1 as m4
import s22plus_mainline_task_v1 as tasks
import s22plus_native_adapter_v3 as adapter
import s22plus_native_records_v3 as records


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

    def test_legacy_requires_explicit_remeasurement(self):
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

    def bv2_fixture(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        link = dict(plan=self.plan, station=self.route['dst'], mac=self.mac)
        self.delivery = dict(lan_plan=self.plan, lan_identity=records.publish(self.folder/'link.json', link))
        self.image = dict(profile=tasks.profile.PROFILE, schema=catalog.BV2_SCHEMA,
                          qualification=records.publish(self.folder/'delivery.json', self.delivery))
        self.task = dict(N=self.image, mainline_access={})
        self.receipt = records.publish(self.folder/'task.json', self.task)
        self.index = self.row['ifindex']
        self.enterContext(patch('socket.if_nametoindex', side_effect=lambda name: self.index))
        self.enterContext(patch('socket.socket'))
        self.enterContext(patch.object(tasks, 'validate_access'))
        self.enterContext(patch.object(tasks.profile, 'image_binding',
                                      return_value=dict(network=dict(host_ip='10.0.0.1', netmask='24'))))
        self.enterContext(patch.object(m4, 'host_boot', return_value='epoch'))
        self.enterContext(patch.object(access, 'host_command', side_effect=self.capture))

    def capture(self, plan, tool, args, folder, label):
        if label == 'permissions':
            data = ''.join('org.freedesktop.NetworkManager.'+k+':yes\n'
                           for k in ('network-control','settings.modify.system'))
        else:
            data = json.dumps([self.route if label == 'v2-lan-route' else self.row])
        writer = access.raw.RawCaptureWriter(folder, label, stdout_maximum=4096, stderr_maximum=512)
        writer.write_stdout(data.encode())
        return writer.finalize(returncode=0)

    def foreground(self):
        net = tasks.host_ready(self.task, self.folder)
        ready = records.publish(self.folder/'ready.json',
                                dict(task=self.receipt, host_boot='epoch', network_permissions=net))
        return dict(task=self.receipt, host_boot='epoch', preapproval=ready, deadline_ns=5100*10**9)

    def test_bv2_reregistration_then_change_before_transfer_or_during_service(self):
        self.bv2_fixture()
        grant = self.foreground()
        plan = dict(self.plan, ifindex=self.index)
        self.assertEqual(m4.bv2_run_plan(self.delivery, grant), plan)
        preflight = self.folder/'preflight'
        preflight.mkdir()
        self.assertEqual(tasks.host_ready(self.task, preflight, grant=grant)['lan']['plan'], plan)
        with patch.object(m4, 'require_recovery_image'), patch.object(m4, 'release',
                return_value=m4.BV2[catalog.BV2_ID]):
            adapter.before_window_transfer(self.image, grant, 0)
            self.index += 1
            with self.assertRaisesRegex(ValueError, 'peer link changed'):
                adapter.before_window_transfer(self.image, grant, 0)
        self.index = plan['ifindex']
        def collect(adapter, request, value, root, guard):
            self.assertEqual(value['lan_plan'], plan)
            guard()
            self.index += 1
            guard()
        station = Mock(collect=collect)
        with self.assertRaisesRegex(ValueError, 'peer link changed'):
            m4.bv2_collect(station, None, {}, self.delivery, self.folder, Mock(), grant)
        self.assertEqual(self.delivery, records.read(records.verify(self.image['qualification'])))
        self.assertNotEqual(self.plan['ifindex'], plan['ifindex'])

    def test_bv2_preflight_cannot_reselect_after_foreground(self):
        self.bv2_fixture()
        grant = self.foreground()
        self.row['ifindex'] = self.index = 8
        folder = self.folder/'preflight'
        folder.mkdir()
        with self.assertRaisesRegex(ValueError, 'link drift'):
            tasks.host_ready(self.task, folder, grant=grant)
        # Replay of the D0 evidence does not need a live LAN for recovery.
        self.assertEqual(m4.bv2_run_plan(self.delivery, grant)['ifindex'], 7)

    def test_bv2_stable_identity_required_on_reregistration(self):
        self.bv2_fixture()
        addr = self.row['addr_info'][0]
        for i, edit in enumerate((dict(ifname='other'), dict(address='02:00:00:00:00:02'),
                                  dict(addr_info=[dict(addr, prefixlen=16)]),
                                  dict(addr_info=[dict(addr, local='192.168.1.3')]))):
            folder = self.folder/str(i)
            folder.mkdir()
            with self.subTest(edit=edit), patch.dict(self.row, edit), self.assertRaises(ValueError):
                tasks.host_ready(self.task, folder)

    def test_bv2_registration_is_derived_from_own_capture(self):
        self.bv2_fixture()
        grant = self.foreground()
        lan = records.read(records.verify(grant['preapproval']))['network_permissions']['lan']
        with self.assertRaisesRegex(ValueError, 'foreign'):
            catalog.bv2_observed_plan(self.delivery, lan, self.folder/'other')
        with patch.dict(lan['plan'], ifindex=8), self.assertRaisesRegex(ValueError, 'evidence differs'):
            catalog.bv2_observed_plan(self.delivery, lan, self.folder)
        with self.assertRaisesRegex(ValueError, 'foreign'):
            m4.bv2_run_plan(self.delivery, dict(grant, host_boot='rebooted'))

    def test_bv2_fresh_readiness_checks_live_index_but_recovery_uses_records(self):
        self.bv2_fixture()
        folder = self.folder/'ready-fixture'
        folder.mkdir()
        net = tasks.host_ready(self.task, folder)
        health = dict(captures=[])
        props = dict(capture={}, battery_temp_decic=300)
        ready = records.publish(folder/'ready.json', dict(
            schema='s22plus-mainline-ready-v1', task=self.receipt, host_boot='epoch',
            observed_ns=100, network_permissions=net, device_controls=0, partition_transfers=0,
            health=records.publish(folder/'health.json', health),
            session_properties=records.publish(folder/'session-properties.json', props)))
        (self.folder/'journal').mkdir()
        records.Journal(self.folder/'journal').append('readiness-complete', result=ready)
        task = dict(self.task, target={}, A={})
        with (patch.object(tasks, 'host_boot', return_value='epoch'),
              patch.object(tasks, 'clock', return_value=101),
              patch('s22plus_d0_receipt.require_returned'),
              patch.object(tasks.target, 'health_projection', return_value=health),
              patch.object(tasks.target, 'session_projection', return_value=props),
              patch.object(tasks.target, 'session_precondition', return_value=True)):
            tasks.validate_readiness(task, ready, self.receipt, fresh=True)
            self.index += 1
            with self.assertRaisesRegex(ValueError, 'peer link changed'):
                tasks.validate_readiness(task, ready, self.receipt, fresh=True)
            for ref in (self.image['qualification'], self.delivery['lan_identity'],
                        net['lan']['address'], net['lan']['route']):
                records.verify(ref).unlink()
            with patch('socket.if_nametoindex', side_effect=AssertionError('live recovery lookup')):
                tasks.validate_readiness(task, ready, self.receipt, fresh=False)


if __name__ == '__main__':
    unittest.main()
