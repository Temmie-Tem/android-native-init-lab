"""Admission and stop boundaries of the attended MAC timeout comparison."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'workspace/public/src/scripts/revalidation'))
import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_series_v1 as series
from s22plus_mainline_wifi_station_v1 import MAC_TRIALS, RING_TRIALS, timeout_comparison_allowed
from s22plus_native_records_v3 import clock, host_boot, pin, publish, read


class MACSeriesTests(unittest.TestCase):
    @staticmethod
    def timeout():
        stages = [(k, 0) for k in ('probe_enter', 'chip_attach', 'hostwake_required', 'hostwake', 'otp',
                  'fw_request_rc', 'fw_files_cb', 'raminfo', 'cpu_release', 'shared_info', 'fw_boot',
                  'completion_mode', 'rings', 'scratch', 'pci_irq', 'bus_preinit', 'mac_get', 'mac_submit')]
        stages.extend([('mac_wait_ms', 2000), ('mac_irq_delta', 0), ('mac_cpl_delta', 0),
                       ('mac_wait_done', -110), ('mac_get_rc', -5), ('fw_control', -5),
                       ('bus_attach', -5), ('setup_failed', -5)])
        return dict(outcome='TARGET_WIFI_UNCONFIRMED', matched=False, gateway_echo='unrun',
                    first_station='not_observed', first_link_unavailable=True, driver_startup=dict(
                        available=True, overflow=False, bound=False, phys=0, netdevs=0,
                        events=[dict(stage=k, rc=v) for k, v in stages]))

    def test_cycle_requires_latest_probe_to_finish(self):
        from s22plus_mainline_wifi_station_v1 import finished_probe
        start = dict(stage='probe_enter', rc=0)
        fail = dict(stage='setup_failed', rc=-5)
        pending = dict(stage='fw_request_rc', rc=0)
        for events, expected in (([], False), ([fail], False), ([start, fail, start], False),
                                 ([start, fail, pending], True), ([start, fail, start, pending], False),
                                 ([start, fail, start, dict(stage='bus_attach', rc=0)], True)):
            self.assertEqual(finished_probe(dict(available=True, overflow=False, events=events)), expected)
        self.assertFalse(finished_probe(dict(available=True, overflow=True, events=[start, fail])))

    def test_frozen_cycle_reserves_three_and_rejects_changed_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            outputs = root/'workspace/private/outputs'
            outputs.mkdir(parents=True)
            base = outputs/'s22plus-cycle-series-h0-20261201-1'
            old = publish(outputs/'prior.json', dict(closed=True))
            scope = [dict(path='review',sha256='1'*64)]
            steps = [dict(kind='mainline', slot=i, scope=scope) for i in range(3)]
            with mock.patch.object(series, 'cycle_boundary', return_value=scope), mock.patch.object(series, 'CYCLE_PREDECESSOR', old['sha256']):
                ref = series.create(root, base, steps, seconds=1800, lifetime_seconds=7200,
                                    first_preceding_closed=old, schema=series.CYCLE_SERIES)
                self.assertEqual(len(series.validate(root, ref)[0]['steps']), 3)
                with self.assertRaises(ValueError):
                    series.create(root, outputs/'s22plus-cycle-series-h0-20261201-2', steps+steps[:1],
                                  seconds=1800,lifetime_seconds=7200,first_preceding_closed=old,schema=series.CYCLE_SERIES)
            with mock.patch.object(series, 'cycle_boundary', return_value=[]), mock.patch.object(series, 'CYCLE_PREDECESSOR', old['sha256']):
                with self.assertRaises(ValueError):
                    series.validate(root, ref)
                series.validate(root, ref, images=False)  # original owner recovery

    def test_cycle_pins_candidate_admission_at_the_claim_and_each_effect(self):
        import s22plus_mainline_wifi_station_v1 as station
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            outputs = root/'workspace/private/outputs'
            outputs.mkdir(parents=True)
            base = outputs/'s22plus-cycle-series-h0-20261201-1'
            old = publish(outputs/'prior.json', dict(closed=True))
            policy = root/profile.STATION_POLICY
            policy.parent.mkdir(parents=True)
            policy.write_text('fixture')
            q = 'a'*64
            ap = 'b'*64
            decl = root/'workspace/public/src/device-action/bindings'/('s22plus_wifi_cycle_'+q+'.json')
            decl.parent.mkdir(parents=True)
            adoption = publish(decl, dict(schema='s22plus-wifi-cycle-admission-v1', qualification=q,
                              ap=ap, previous=old['sha256'],scope_sha256=pin(policy)['sha256'],
                              reviewer='fixture',verdict='PASS_GO',change='observation',evidence='c'*64))
            task = publish(outputs/'task.json', dict(N=dict(schema=profile.STATION_SCHEMA,
                           qualification=dict(sha256=q),ap=dict(sha256=ap)),seconds=1800))
            scope = [pin(policy)]
            steps = [dict(kind='mainline',slot=i,scope=scope) for i in range(3)]
            with mock.patch.object(series, 'cycle_boundary', return_value=scope), mock.patch.object(
                    series, 'CYCLE_PREDECESSOR', old['sha256']), mock.patch.object(profile, 'image_binding'):
                ref = series.create(root, base, steps, seconds=1800, lifetime_seconds=7200,
                                    first_preceding_closed=old,schema=series.CYCLE_SERIES)
                statement = series.approval_text(read(Path(ref['path'])),ref)
                publish(base/'operator-approval.json',dict(schema=series.APPROVAL_SCHEMA,series=ref,
                        approval=statement,actual_user_text=statement,attended=True))
                receipt = series.claim(root,ref,0,subject=task,closed_path=outputs/'closed.json')
                self.assertEqual(read(Path(receipt['path']))['cycle_admission'],adoption)
                now=clock()
                grant=dict(task=task,station_series_claim=receipt,host_boot=host_boot(),
                           operator_statement=statement,opened_ns=now,deadline_ns=now+1800*10**9)
                series.guard_station_grant(root,task,grant)
                decl.unlink()
                with self.assertRaises((ValueError, OSError)):
                    series.guard_station_grant(root,task,grant)
                self.assertTrue(series.taken(root,ref,0,task))

    def test_complete_timeout_only(self):
        p = self.timeout()
        self.assertTrue(timeout_comparison_allowed(p))
        rows = p['driver_startup']['events']
        rows.insert(9, rows.pop(5))  # callback before firmware submission returns
        self.assertTrue(timeout_comparison_allowed(p))
        for i, event in enumerate(rows):
            if event['stage'] == 'hostwake_required':
                continue  # optional DT branch
            with self.subTest(event=event):
                partial = dict(p, driver_startup=dict(p['driver_startup'], events=rows[:i] + rows[i+1:]))
                self.assertFalse(timeout_comparison_allowed(partial))
        for extra in [rows[::-1], rows + [dict(stage='mac_fw_status', rc=0)]]:
            self.assertFalse(timeout_comparison_allowed(dict(p, driver_startup=dict(p['driver_startup'], events=extra))))
        for key, value in [('matched', True), ('first_station', 'managed_interface'),
                           ('first_link_unavailable', False), ('gateway_echo', 'reply')]:
            self.assertFalse(timeout_comparison_allowed(dict(p, **{key:value})))

    def test_ring_observation_is_one_distinct_step_after_the_spent_pair(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            outputs = root/'workspace/private/outputs'
            outputs.mkdir(parents=True)
            first = publish(outputs/'closed.json', dict(healthy=True))
            def step(name, qualification):
                image = publish(outputs/(name+'.json'), dict(schema=profile.STATION_SCHEMA,
                                qualification=dict(sha256=qualification)))
                return dict(kind='mainline', image=image)

            new = step('ring', next(iter(RING_TRIALS)))
            old = step('old', next(iter(MAC_TRIALS)))
            with mock.patch.object(series, 'RING_PREDECESSOR', first['sha256']), mock.patch.object(profile, 'image_binding'):
                for i, (steps, predecessor, valid) in enumerate((
                    ([new], first, True), ([old], first, False), ([new, old], first, False),
                    ([new], dict(first, sha256=series.STATION_PREDECESSOR), False),
                )):
                    base = outputs/f's22plus-ring-series-h0-20261201-{i}'
                    args = dict(seconds=1800, lifetime_seconds=7200, first_preceding_closed=predecessor,
                                schema=series.RING_SERIES)
                    if valid:
                        ref = series.create(root, base, steps, **args)
                        self.assertEqual(series.validate(root, ref)[0]['steps'], [new])
                    else:
                        with self.assertRaises(ValueError):
                            series.create(root, base, steps, **args)

    def test_reservation_eligibility_and_withdrawal_after_claim(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            outputs = root/'workspace/private/outputs'
            outputs.mkdir(parents=True)
            base = outputs/'s22plus-wifi-test-series-h0-20261201-1'
            first = publish(outputs/'previous.json', dict(example='closed'))
            images = [publish(outputs/f'image-{i}.json', dict(schema=profile.STATION_SCHEMA,
                              qualification=dict(sha256=q))) for i, q in enumerate(MAC_TRIALS)]
            steps = [dict(kind='mainline', image=p) for p in images]
            task = publish(outputs/'task.json', dict(N=read(Path(images[0]['path'])), seconds=1800))
            with mock.patch.object(series, 'STATION_PREDECESSOR', first['sha256']), \
                 mock.patch.object(profile, 'image_binding'):
                ref = series.create(root, base, steps, seconds=1800, lifetime_seconds=7200,
                                    first_preceding_closed=first, schema=series.STATION_SERIES)
                value = read(Path(ref['path']))
                approval = series.approval_text(value, ref)
                publish(base/'operator-approval.json', dict(schema=series.APPROVAL_SCHEMA, series=ref,
                        approval=approval, actual_user_text=approval, attended=True))
                with self.assertRaises(ValueError):
                    series.claim(root, ref, 1, subject=task, closed_path=outputs/'closed.json')
                claim = series.claim(root, ref, 0, subject=task, closed_path=outputs/'closed.json')
                now = clock()
                grant = dict(task=task, station_series_claim=claim, host_boot=host_boot(),
                             operator_statement=approval, opened_ns=now, deadline_ns=now+1800*10**9)
                series.guard_station_grant(root, task, grant)
                with self.assertRaises(ValueError):
                    series.guard_station_grant(root, images[0], grant)
                with self.assertRaises(ValueError):
                    series.guard_station_grant(root, task, dict(grant, deadline_ns=value['expires_ns']+1))
                publish(base/'withdrawn.json', dict(withdrawn=True))
                with self.assertRaisesRegex(ValueError, 'withdrawn'):
                    series.guard_station_grant(root, task, grant)
                self.assertEqual(series.taken(root, ref, 0, task)['approval'], approval)
