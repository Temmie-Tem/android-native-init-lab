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

    def test_actual_entry_uses_unattended_session_only(self):
        import s22plus_native_session_v3 as session
        from s22plus_native_adapter_v3 import Adapter
        entry = terminal_fixture.entry
        self.ready_for_f1()
        bound = self.controller.bundle(str(self.base), current=True, approval=True)
        save(self.base / backend.DISPATCH / 'intent.json', dict(
            task=bound['task'], entry=bound['entry'], approval=bound['approval'], entry_review=bound['review'],
            bridge_review={'fixture':'bridge'}, command=['/usr/bin/python3', str(self.root/entry.ENTRY),
                                                         'start', str(self.directory/'task.json')]))
        with mock.patch.object(backend, 'verify_bridge'), \
                mock.patch.object(mainline, 'open_grant', return_value=dict(path=str(self.directory/'grant.json'))) as opened, \
                mock.patch.object(session, 'prepare_operation', return_value=self.directory/'operation-0001'), \
                mock.patch.object(Adapter, '__init__', return_value=None), \
                mock.patch.object(session.Session, '__init__', return_value=None), \
                mock.patch.object(session.Session, 'execute') as execute:
            entry.start(self.root, self.directory/'task.json')
            self.assertEqual(opened.call_args.kwargs['session_approval'], self.approval)
            execute.assert_called_once_with(attended=False)

    def session_owner(self):
        from s22plus_mainline_m4_v1 import SESSION_SCHEMA
        line = records.read(self.base/'session-approval.json')['grant_line']
        session = mock.Mock(root=self.root, directory=self.directory/'operation-0001')
        session.request = dict(task=self.task, operation='mainline-ram', N=dict(schema=SESSION_SCHEMA))
        session.grant = dict(task=self.task, session_claim=self.approval, recovery_mode='automatic',
                             returned_approval=line, operator_statement=line)
        session.rows.return_value = []
        return session

    def test_session_entry_and_claim_are_exclusive_live_and_bound(self):
        from s22plus_mainline_session_v1 import Coordinator
        from s22plus_debian_handoff_session_v1 import Coordinator as Debian
        session = self.session_owner()
        Coordinator(session).require_start(False)
        with self.assertRaises(ValueError):
            Debian(session).require_start(False)
        with self.assertRaises(ValueError):
            Coordinator(session).require_start(True)
        mainline.check_session_claim(self.root, session.request, session.grant, live=True)
        with self.assertRaises(ValueError):
            mainline.check_session_claim(self.root, session.request, dict(session.grant, session_claim={}), live=False)
        self.cycle.set_effect('claude', 'fixture', None)
        with self.assertRaises(ValueError):
            mainline.check_session_claim(self.root, session.request, session.grant, live=True)
        mainline.check_session_claim(self.root, session.request, session.grant, live=False)
        session.request['N'] = dict(schema='another')
        with self.assertRaises(ValueError):
            Coordinator(session).require_start(False)
        with self.assertRaises(ValueError):
            mainline.check_session_claim(self.root, session.request, session.grant, live=False)

    def test_session_return_requires_original_window_or_existing_A(self):
        import s22plus_mainline_auto_recovery_v1 as auto
        import consumed_candidate_registry_v1 as registry
        from s22plus_native_session_v3 import Session
        session = self.session_owner()
        with self.assertRaises(ValueError):
            Session._recover(session, attended=False)
        folder = session.directory/auto.FOLDER
        folder.mkdir(parents=True)
        receipt = save(folder/'window.json', dict(opened_ns=1))
        save(folder/'observation.json', dict(window=receipt, status='EXACT_DOWNLOAD_OBSERVED', observed_ns=3))
        with mock.patch.object(registry, 'require_f1_owner') as owner, mock.patch.object(auto, 'clock', return_value=4), \
                mock.patch.object(auto, 'deadline', return_value=5) as deadline:
            auto.require_session_return(session, receipt)
            owner.assert_called_once_with(session.root, session.directory, session.binding)
            deadline.return_value = 4
            with self.assertRaises(ValueError):
                auto.require_session_return(session, receipt)
            with self.assertRaises(ValueError):
                auto.require_session_return(session, None)
            android = dict(event='effect-intent', data=dict(action='transfer',role='A'))
            session.rows.return_value = [android]
            auto.require_session_return(session, None)
            with self.assertRaises(ValueError):
                auto.require_session_return(session, receipt)
            with mock.patch.object(auto, 'selected', return_value=True):
                auto.attempt(session)
                session._recover_android.assert_called_once_with(attended=False)
            session.rows.return_value = [android, android]
            with self.assertRaises(ValueError):
                auto.require_session_return(session, None)

    def test_final_preflight_checks_session_before_download(self):
        from contextlib import nullcontext
        adapter = mock.Mock(root=self.root, directory=self.directory)
        adapter.original_android.return_value = nullcontext()
        previous = save(self.directory/'previous.json', dict(boot_id_sha256='boot'))
        ready = save(self.directory/'previous-ready.json', dict(health=previous))
        grant = save(self.directory/'fixture-grant.json', dict(preapproval=ready))
        request = dict(task=self.task, N={}, grant=grant)
        save(self.directory/'operation.json', {})
        phone = adapter.android.return_value
        with mock.patch.object(mainline, 'selected_profile'), mock.patch.object(mainline.profile, 'backup_image', return_value=False), \
                mock.patch.object(mainline.registry, 'preflight_candidate'), mock.patch.object(mainline.target.lane, 'revalidate_binding'), \
                mock.patch.object(mainline, 'host_ready', return_value=None), mock.patch('s22plus_native_adapter_v3.image_identity'):
            for name, boot, level, temp in [('success','boot','0x4f4c',450), ('hot','boot','0x4f4c',451),
                                             ('other','new','0x4f4c',350), ('debug','boot','0x4948',350),
                                             ('attended','boot','0x4f4c',350)]:
                folder = self.directory/name
                folder.mkdir()
                adapter.folder.return_value = folder
                adapter.configuration.return_value = dict(N={},lane={},recovery_mode='attended' if name=='attended' else 'automatic')
                save(folder/'health.json', dict(boot_id_sha256=boot))
                phone.session_properties.reset_mock()
                props = dict(debug_level=level, battery_temp_decic=temp, boot_id_sha256=boot)
                phone.session_properties.return_value = props
                receipt = save(folder/'session-properties.json', props)
                if name in ['success','attended']:
                    mainline.preflight(adapter, request, mock.Mock())
                    complete = records.read(folder/'complete.json')
                    if name=='attended':
                        phone.session_properties.assert_not_called()
                        self.assertNotIn('session_properties', complete)
                    else:
                        self.assertEqual(complete['session_properties'], receipt)
                else:
                    with self.assertRaisesRegex(ValueError, 'last session health'):
                        mainline.preflight(adapter, request, mock.Mock())
                    self.assertFalse((folder/'complete.json').exists())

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
