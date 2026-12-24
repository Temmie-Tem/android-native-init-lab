"""Disposable host fixtures only. No device, grant or real SSH invocation."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workspace/public/src/scripts/lab'))
import lab
from lab import client


class Console(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory(dir=ROOT / 'workspace/private/scratch'))
        self.root = Path(tmp)
        self.enterContext(patch.object(lab, 'ROOT', self.root))
        self.output = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.source = self.root / 'delivery'
        self.source.mkdir()
        self.ap = self.source / 'AP.tar.md5'
        self.ap.write_bytes(b'fixture')
        self.task = dict(target={'test': 'local'}, scope='demo', min_battery_pct=35, return_seconds=660)
        self.pair = lab.publish(self.source / 'pair.json',
                                dict(archives=dict(candidate=dict(ap=lab.pin(self.ap)))))
        self.task.update(pair=self.pair, recovery={})
        lab.publish(self.source / 'task.json', self.task)
        self.target = 's20plus'
        self.runner = SimpleNamespace(ROOT=self.root, RUNS=str(lab.runs(self.target).relative_to(self.root)),
            SESSION='missing', _grant=lambda p: {}, _authorize=lambda t, g, present: 'attended' if present
            else 'unattended', load_task=lambda p: dict(lab.read(p), ap=lab.pin(self.ap)),
            run=Mock(side_effect=self.finish))
        self.enterContext(patch.object(lab.importlib, 'import_module', return_value=self.runner))

    def finish(self, task, grant, *, present):
        self.assertFalse(grant.exists())
        self.assertIs(type(present), bool)
        run = lab.runs(self.target) / uuid.uuid4().hex
        run.mkdir(parents=True)
        lab.publish(run / 'download.json', {})
        result = dict(status=lab.HEALTHY, attendance='attended' if present else 'unattended',
                      evidence=str(run.relative_to(self.root)), target=self.task['target'],
                      scope='demo', ap_sha256=lab.pin(self.ap)['sha256'])
        lab.publish(run / 'result.json', result)
        print('fixture cue', flush=True)
        return result

    def start(self):
        lab.main(['import', self.target, str(self.source), 'first'])
        self.assertEqual(lab.main(['start', self.target, 'first', '--attended']), 0)
        return next(lab.ops().glob('*/*'))

    def test_follow_wait_status_and_one_successor(self):
        folder = self.start()
        self.assertIn('Observation', (folder / 'report.md').read_text())
        for action in ('wait', 'follow'):
            self.assertEqual(lab.main([action, str(folder)]), 0)
        lab.main(['status'])
        self.assertIn('s22plus NO LOCAL RECORD', self.output.getvalue())
        self.assertIn('s20plus ANDROID_CLOSED_HEALTHY', self.output.getvalue())
        self.assertIn('fixture cue', (folder / 'events.log').read_text())
        lab.main(['import', self.target, str(self.source), 'second', '--reason', 'same return'])
        args = ['queue', self.target, 'second', str(folder), '--away']
        self.assertEqual(lab.main(args), 0)
        self.assertFalse(self.runner.run.call_args.kwargs['present'])
        with self.assertRaises((ValueError, FileExistsError)):
            lab.main(args)
        self.assertEqual(self.runner.run.call_count, 2)

    def test_wrong_target_and_pending_owner(self):
        folder = self.start()
        with self.assertRaises(ValueError):
            lab.healthy(folder, 's22plus')
        path = lab.owner(self.target)
        path.parent.mkdir(parents=True)
        lab.publish(path, {})
        with self.assertRaises(ValueError):
            lab.healthy(folder, self.target)

    def test_changed_evidence_and_fake_healthy_text_cannot_queue(self):
        folder = self.start()
        evidence = Path(lab.read(folder / 'end.json')['result']['path'])
        evidence.chmod(0o600)
        evidence.write_text('{"status":"RECOVERY_FAILED"}')
        with self.assertRaises(ValueError):
            lab.main(['queue', self.target, 'first', str(folder), '--away'])
        self.runner.run.assert_called_once()
        log = folder / 'old.log'
        log.write_text('RESULT date time {"status":"STOPPED","comment":"ANDROID_CLOSED_HEALTHY"}\n')
        self.assertEqual(lab.replay(log), 'hold')

    def test_unknown_dispatch_is_never_retried(self):
        self.runner.run.side_effect = TimeoutError
        lab.main(['import', self.target, str(self.source), 'test'])
        with self.assertRaises(TimeoutError):
            lab.main(['start', self.target, 'test', '--away'])
        folder = next(lab.ops().glob('*/*'))
        self.assertEqual(lab.main(['wait', str(folder)]), 1)
        with self.assertRaises(ValueError):
            lab.healthy(folder, self.target)
        self.runner.run.assert_called_once()

    def test_fixed_attendance_mismatch(self):
        self.runner._authorize = lambda *args, **kwargs: 'attended'
        lab.main(['import', self.target, str(self.source), 'test'])
        with self.assertRaises(ValueError):
            lab.main(['start', self.target, 'test', '--away'])
        self.runner.run.assert_not_called()

    def test_changed_ap_and_unsafe_name(self):
        self.ap.write_bytes(b'substituted')
        for name in ('bad', '../escape'):
            with self.assertRaises(ValueError):
                lab.main(['import', self.target, str(self.source), name])
        self.assertFalse((lab.image(self.target, 'bad') / 'lab.json').exists())

    def test_s22_relocates_delivery_and_keeps_input_hashes(self):
        target = 's22plus'
        receipt = lab.pin(self.ap)
        station = dict(ap=receipt, boot=lab.pin(self.source / 'pair.json'),
                       network=dict(serial='fixture'), duration=300)
        lab.publish(self.source / 'delivery.json', station)
        self.runner.RUNS = str(lab.runs(target).relative_to(self.root))
        base = lab.local('workspace/private/reference.json', False)
        base.parent.mkdir(parents=True, exist_ok=True)
        lab.publish(base, dict(self.task, recovery_evidence={}))
        lab.main(['import', target, str(self.source), 'new-name', '--base', str(base)])
        folder = lab.image(target, 'new-name')
        task = lab.read(folder / 'task.json')
        self.assertEqual(task['return_seconds'], 1900)
        self.assertEqual(task['ap']['sha256'], receipt['sha256'])
        self.assertEqual(lab.verify(task['ap']).parent, folder)
        self.assertEqual(lab.read(lab.verify(task['station']))['ap'], task['ap'])
        with self.assertRaises(ValueError):
            lab.relocate(dict(station, other=dict(receipt, path=str(self.root / 'elsewhere'))),
                         self.source, folder / 'other')

    def test_unfinished_job_times_out_without_effect(self):
        with self.assertRaises(ValueError):
            lab.wait(self.source, 0)
        self.runner.run.assert_not_called()


class Guest(unittest.TestCase):
    READY = 'panel=admitted confirmed=1 admitted=1 eligible=1 guest=running\nextension=allowed-if-admitted'
    COOL = READY.replace('allowed-if-admitted', 'cooling').replace('eligible=1', 'eligible=0')

    def test_two_refusals_during_cooling_then_accepted(self):
        replies = [(0, self.READY), (1, ''), (0, self.COOL), (0, self.COOL),
                   (0, self.READY), (1, ''), (0, self.COOL), (0, self.READY), (0, '')]
        pauses = []
        self.assertTrue(client.pulse(lambda step: replies.pop(0), lambda: bool(replies), pauses.append))
        self.assertEqual(pauses, [2, 2, 2, 9])

    def test_veto_or_lost_reply_does_not_repeat(self):
        for rc in (1, 255):
            call = Mock(side_effect=[(0, self.READY), (rc, ''), (0, self.READY.replace(
                'allowed-if-admitted', 'alarm'))])
            with self.assertRaises(ValueError):
                client.pulse(call, lambda: True, lambda t: None)
            self.assertEqual(sum(c.args == ('heartbeat',) for c in call.call_args_list), 1)
        with self.assertRaises(ValueError):
            client.panel_state(self.READY.replace('confirmed=1', 'confirmed=0'))

    def test_profile_outlives_1020_seconds_and_client_failure(self):
        for guest_end in (1021, 1908, 3600):
            elapsed = [0]
            def tick(seconds):
                elapsed[0] += seconds
                return False
            deleted = []
            with patch.object(client, 'nm', lambda *args: deleted.append((elapsed[0], args))):
                client.hold_profile('own', lambda: elapsed[0] >= guest_end,
                                    SimpleNamespace(wait=tick), lambda text: None)
            self.assertEqual(deleted, [(guest_end, ('delete', 'uuid', 'own'))])

    def test_uncertain_return_leaves_profile_alone(self):
        with patch.object(client, 'nm') as nm:
            client.hold_profile('own', lambda: False, SimpleNamespace(wait=lambda s: True), lambda msg: None)
            nm.assert_not_called()

    def test_s22_waits_for_nonvirtual_station_on_same_run(self):
        import lean_boot
        with tempfile.TemporaryDirectory(dir=ROOT / 'workspace/private/scratch') as temp:
            root = Path(temp)
            run = root / lean_boot.S22 / 'run'
            (run / 'candidate').mkdir(parents=True)
            (run / 'candidate/odin.capture.json').touch()
            task = dict(ap={}, acm_serial='example')
            lab.publish(run / 'task.json', task)
            lab.publish(run / 'download.json', dict(candidate_ap={}))
            owner = root / 'workspace/private/owner.json'
            lab.publish(owner, dict(run_dir=str(run)))
            module = SimpleNamespace(ROOT=root, RUNS=lean_boot.S22,
                registry=SimpleNamespace(F1_OWNER=owner, require_f1_owner=Mock()),
                target=SimpleNamespace(lane=SimpleNamespace(CANDIDATE_TOPOLOGY='usb:port')))
            (run / 'station').mkdir()
            path = run / 'station/consumed.json'
            with lean_boot._exclusive(run.parent):
                self.assertIsNone(client.binding(module, task))
                permit = dict(virtual=False, owner=dict(run=run.name, host_boot=client.host_boot()))
                path.write_text(json.dumps(dict(permit, virtual=True)))
                with self.assertRaises(ValueError):
                    client.binding(module, task)
                path.write_text(json.dumps(permit))
                self.assertEqual(client.binding(module, task)[-1], 'example')
                (run / 'station/STOP').touch()
                with self.assertRaises(ValueError):
                    client.binding(module, task)
            self.assertIsNone(client.binding(module, task))

    def test_s20_pulse_budget_and_same_grant_checked_at_use(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'workspace/private/scratch') as temp:
            root = Path(temp)
            owner = root / 'owner'
            lab.publish(owner, {})
            session = dict(end_unix=time.time()+400)
            runner = SimpleNamespace(ROOT=root, SESSION='demo', _grant=Mock(return_value=session))
            task = dict(pair={}, return_seconds=200)
            plan = dict(host_mac='dummy', host_ip='host', device_ip='guest', steps=['heartbeat'])
            ticks = [0]
            def inspect(*args):
                active = args[-2]
                self.assertTrue(active())
                runner._grant.return_value = {}
                self.assertFalse(active())
                runner._grant.return_value = session
                ticks[0] = 102 * 10**9
                self.assertFalse(active())
            with (patch.object(client, 'binding', return_value=(owner, {}, root, 'port', 'serial')),
                  patch.object(client, 'clock', side_effect=lambda: ticks[0]),
                  patch.object(client, 'interface', return_value=('ncm', 1, 2)),
                  patch.object(client, 'locked_here', return_value=True),
                  patch.object(client, 'hold_profile'), patch.object(client, 'nm'),
                  patch.object(client, 'ssh', side_effect=inspect)):
                done = SimpleNamespace(wait=lambda s: False, is_set=lambda: False)
                client.observe(runner, task, session, plan, root, done, lambda s: None)

    def test_plan_is_data_and_target_bound(self):
        plan = dict(target='s22plus', ap_sha256='sample', alias='guest', key={}, known_hosts={},
                    port=2222, steps=['uptime', 'memory'])
        client.validate(plan, 's22plus', 'sample')
        for changes in (dict(steps=['heartbeat']), dict(steps=['arbitrary command']),
                        dict(ap_sha256='other'), dict(target='s20plus'), dict(port=True)):
            with self.assertRaises(ValueError):
                client.validate(dict(plan, **changes), 's22plus', 'sample')


if __name__ == '__main__':
    unittest.main()
