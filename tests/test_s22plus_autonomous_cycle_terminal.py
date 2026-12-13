"""Session-approval path through the reviewed terminal backend, on the existing connector fixture.

Run from tests/ like the other terminal suites. The fixture entry only writes a temp marker;
no device, gateway or backend worker is reached.
"""
import json
from pathlib import Path
import time
import unittest
from unittest import mock

import test_s22plus_mainline_terminal_v1 as terminal_fixture
import s22plus_autonomous_cycle_v1 as cycle_mod
import s22plus_mainline_task_v1 as mainline
import s22plus_approved_terminal_tasks_v1 as backend
import s22plus_native_records_v3 as records

save = terminal_fixture.save


def automatic(base):
    """Turn the connector fixture's task into an automatic (session) task, rebinding its records."""
    directory = base / 'task-1'
    value = records.read(directory / 'task.json')
    value['recovery_mode'] = 'automatic'
    (directory / 'task.json').unlink()
    task = save(directory / 'task.json', value)
    (directory / 'proposal.json').unlink()
    proposal = save(directory / 'proposal.json', dict(task=task, approval=mainline.tasks.approval_text(value, task),
                                                      grants_device_authority=False))
    prepared = records.read(base / 'connector-preparation.json')
    (base / 'connector-preparation.json').unlink()
    return task, save(base / 'connector-preparation.json', dict(prepared, task=task, proposal=proposal))


class SessionTerminalTests(terminal_fixture.TerminalTests):
    def setUp(self):
        super().setUp()
        self.task, self.connector = automatic(self.base)
        runbook = self.root / cycle_mod.RUNBOOK
        runbook.parent.mkdir(parents=True, exist_ok=True)
        runbook.write_text('# fixture runbook\n')
        self.contract = self.root / cycle_mod.TARGET_CONTRACT
        self.contract.parent.mkdir(parents=True, exist_ok=True)
        self.contract.write_text('### Autonomous S22+ research session V1\n')
        self.cycle = cycle_mod.Cycle(self.root, tty=lambda: '/dev/pts/fixture')
        # The closed WATCHDOG_W3 qualification is its own gate (tested in test_s22plus_autonomous_cycle_v1).
        w3 = mock.patch.object(cycle_mod, 'w3_qualified', return_value=dict(path='w3', sha256='0' * 64, size=1))
        w3.start()
        self.addCleanup(w3.stop)
        sha = cycle_mod.sha256_file(runbook)
        self.cycle.record_grant('APPROVE S22PLUS AUTONOMOUS SESSION V1 %s 30d 96/day' % sha)
        self.cycle.take('claude', 'fixture', pid=1)
        grant = self.cycle.grant_state()['grant']
        self.approval = self.cycle.session_approval(self.base, self.task, self.connector, grant,
                                                    self.cycle.session_contract(), 'cyc-fixture')
        self.cycle.set_effect('claude', 'fixture', dict(run_id='cyc-fixture', base=str(self.base),
                                                       task=self.task['path'], opened_unix=time.time()))
        self.cycle.log('dispatch', 'STARTED', driver='claude', run_id='cyc-fixture', detail=dict(task=self.task['path']))

    def test_session_approval_dispatches_without_attended_record(self):
        self.ready_for_f1()
        bound = self.controller.bundle(str(self.base), approval=True)
        self.assertEqual(bound['approval'], self.approval)
        result = self.controller.start(str(self.base))
        self.assertTrue(result['dispatched'])
        self.settle()
        intent = records.read(self.base / backend.DISPATCH / 'intent.json')
        self.assertEqual(intent['approval'], self.approval)
        self.assertTrue((self.directory / 'fixture-start').exists())

    def test_live_approval_counts_current_task_once_at_96_and_refuses_97(self):
        # setUp has already logged this task. All records are temporary fixtures.
        for n in range(95):
            self.cycle.log('dispatch', 'STARTED', run_id=f'previous-{n}')
        self.assertEqual(self.cycle.transfers_today()[0], 96)
        claim = cycle_mod.validate_session_approval(self.root, self.base)
        self.assertEqual(claim['task'], self.task)
        self.cycle.log('dispatch', 'STARTED', run_id='over-limit')
        self.ready_for_f1()
        with self.assertRaisesRegex(ValueError, 'daily cap exceeded'):
            self.controller.start(str(self.base))
        self.assertFalse((self.base / backend.DISPATCH / 'intent.json').exists())

    def test_attended_record_is_refused_for_an_automatic_task(self):
        self.approve()
        self.ready_for_f1()
        with self.assertRaises(ValueError):
            self.controller.start(str(self.base))
        self.assertFalse((self.base / backend.DISPATCH / 'intent.json').exists())

    def test_heading_expiry_or_lost_lease_refuse(self):
        self.ready_for_f1()
        grant_path = self.cycle.state / 'grant.json'
        original = grant_path.read_bytes()

        def expire():
            value = json.loads(original)
            value['start_unix'] -= 31 * 86400
            value['expires_unix'] = value['start_unix'] + 30 * 86400
            grant_path.chmod(0o600)
            grant_path.write_text(json.dumps(value))

        def restore():
            grant_path.write_bytes(original)
        cases = (
            (lambda: self.contract.write_text('Conditional autonomous F1: **NOT ACTIVE**\n'), 'target contract'),
            (expire, 'session grant invalid'),
            (lambda: self.cycle.set_effect('claude', 'fixture', None), 'lease does not name this run'),
        )
        for index, (case, reason) in enumerate(cases):
            with self.subTest(case=index):
                case()
                with self.assertRaisesRegex(ValueError, reason):
                    self.controller.start(str(self.base))
                self.assertFalse((self.base / backend.DISPATCH / 'intent.json').exists())
                if index == 1:
                    restore()
                self.contract.write_text('### Autonomous S22+ research session V1\n')
                if self.cycle.read_lease()['open_effect'] is None:
                    self.cycle.set_effect('claude', 'fixture', dict(run_id='cyc-fixture', base=str(self.base),
                                                                   task=self.task['path'], opened_unix=time.time()))

    def test_unqualified_w3_refuses_the_session_dispatch(self):
        self.ready_for_f1()
        with mock.patch.object(cycle_mod, 'w3_qualified',
                               side_effect=cycle_mod.Refused('WATCHDOG_W3 has not closed; session runs refuse')):
            with self.assertRaisesRegex(ValueError, 'WATCHDOG_W3'):
                self.controller.start(str(self.base))
        self.assertFalse((self.base / backend.DISPATCH / 'intent.json').exists())

    def test_backend_runtime_imports_cover_the_session_path(self):
        for path in ('mainline/s22plus_wdt_h0/watchdog_owner.py',
                     'device-action/bindings/s22plus_mainline_autonomous_session_v1_review.json',
                     'scripts/revalidation/s22plus_autonomous_cycle_v1.py',
                     'scripts/revalidation/s22plus_autonomous_module_allowlist_v1.json'):
            self.assertIn(path, backend.BACKEND_RUNTIME_IMPORTS)
        import s22plus_mainline_m4_v1 as m4
        self.assertIn(str(Path(m4.SESSION_REVIEW).relative_to('workspace/public/src')), backend.BACKEND_RUNTIME_IMPORTS)

    def test_open_grant_mode_binding(self):
        with mock.patch.object(mainline, 'validate_task'):
            with self.assertRaisesRegex(ValueError, 'session approval'):
                mainline.open_grant(self.root, self.directory / 'task.json', returned_approval='x',
                                    operator_statement='x')
            value = records.read(self.directory / 'task.json')
            value['recovery_mode'] = 'attended'
            (self.directory / 'task.json').unlink()
            save(self.directory / 'task.json', value)
            with self.assertRaisesRegex(ValueError, 'session approval'):
                mainline.open_grant(self.root, self.directory / 'task.json', returned_approval='x',
                                    operator_statement='x', session_approval=self.approval)


# The inherited attended cases run against the automatic fixture only where they still apply.
for name in [n for n in dir(terminal_fixture.TerminalTests) if n.startswith('test_')]:
    setattr(SessionTerminalTests, name, None)
del name


if __name__ == '__main__':
    unittest.main()
