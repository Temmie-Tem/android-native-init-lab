"""Cross-topic goal progression against synthetic one-shot owners. No device I/O."""
from contextlib import nullcontext
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workspace/public/src/scripts/revalidation'))
sys.path.insert(0, str(ROOT / 'workspace/public/src/scripts/host_tools'))
import s22plus_mainline_terminal_v1 as connector
import consumed_candidate_registry_v1 as registry
import s22plus_mainline_base_v1 as base_v1
import s22plus_mainline_base_v1_review_record as review_record
import s22plus_mainline_auto_recovery_v1 as auto
import s22plus_mainline_goal_v1 as goal
import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_session_v1 as mainline_session
import s22plus_mainline_task_v1 as mainline
import s22plus_mainline_ufs_access_v1 as ufs
import s22plus_native_records_v3 as records
import s22plus_native_target_io_v3 as target
from s22plus_native_adapter_v3 import Adapter
from s22plus_native_session_v3 import Session
from s22plus_native_records_v3 import Journal, SessionError, pin, publish, read, verify
from mainline.s22plus_canary_h0 import smp_wire
from mainline.s22plus_ufs_link_h0 import link_wire
from tests.test_s22plus_boot_only_f1_transport import make_ap


class GoalTests(unittest.TestCase):
    def patch(self, obj, name, value):
        handle = patch.object(obj, name, value)
        self.addCleanup(handle.stop)
        return handle.start()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.outputs = self.root / 'workspace/private/outputs'
        self.outputs.mkdir(parents=True)
        (self.root / 'workspace/private/runs').mkdir()
        self.now = 10 * goal.NS
        self.patch(goal, 'clock', lambda: self.now)
        self.patch(mainline, 'clock', lambda: self.now)
        self.patch(registry, 'target_session_lease', lambda root: nullcontext())
        self.health = dict(rooted_android_health=True, boot_id_sha256='returned-boot',
                           captures={'synthetic': True})
        self.patch(target, 'health_projection', lambda captures, device, original: dict(self.health, captures=captures))
        controller = 'workspace/public/src/scripts/revalidation/s22plus_mainline_goal_v1.py'
        for path in (goal.POLICY, goal.SELECTOR, controller, *(profile.goal_review(t) for t in goal.TOPICS)):
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(path)
        self.validate = Mock()
        adapter = goal.Adapter('fixture-policy', (), Mock(), self.validate,
                               lambda root, op, terminal: terminal['mainline']['status'])
        self.patch(goal, 'ADAPTERS', dict.fromkeys(goal.TOPICS, adapter))
        self.task_number = 0
        first = self.task(None)
        first_grant = publish(Path(first['path']).parent / 'grant.json', {'fixture': 'baseline'})
        self.first = self.close(first, first_grant, 'expected-negative')
        self.patch(goal, 'BASELINE', str(Path(self.first['path']).relative_to(self.root)))
        self.patch(goal, 'BASELINE_HASH', self.first['sha256'])

    def task(self, topic):
        self.task_number += 1
        directory = self.outputs / f's22plus-fixture-h0-20261202-{self.task_number}' / 'task-1'
        directory.mkdir(parents=True)
        image = dict(profile=profile.PROFILE, namespace=profile.NAMESPACE, version=profile.VERSION,
                     ap={'fixture': 'N'}, member={'fixture': 'native boot'},
                     schema=profile.BASE_V1_SCHEMA if topic == profile.BASE_V1_TOPIC else
                     profile.SMP_SCHEMA if topic == profile.SMP_TOPIC else
                     profile.M2_SCHEMA if topic == profile.M2_TOPIC else
                     profile.M3_SCHEMA if topic == profile.M3_TOPIC else
                     f's22plus-mainline-goal-{topic}-v1' if topic else 'old')
        review = pin(self.root / profile.goal_review(topic)) if topic else None
        if topic == profile.SMP_TOPIC:
            image['ufs_link'] = True
        android = dict(ap={'fixture': 'A'}, member={'fixture': 'original Android boot'})
        return publish(directory / 'task.json', dict(target='same handset', lane='same lane', A=android,
                       schema=profile.TASK_SCHEMA, operations=[profile.OPERATION], E=None,
                       N=image, seconds=1800, operation_budget=1, recovery_mode='attended', review=review))

    def close(self, task_pin, grant_pin, status):
        owner = Path(task_pin['path']).parent
        task = read(verify(task_pin))
        op = owner / 'operation-0001'
        op.mkdir()
        operation = publish(op / 'operation.json', dict(grant=grant_pin, task=task_pin, N=task['N'], A=task['A']))
        health = publish(op / 'health.json', self.health)
        final = publish(op / 'final.json', dict(health=health))
        terminal = publish(op / 'terminal.json', dict(grant=grant_pin, research_closed=True,
                           terminal_state='ANDROID_CLOSED_HEALTHY', terminal_result=final,
                           mainline=dict(status=status, original_a_return_proved=True)))
        tail = Journal(op / 'journal').append('closed')
        return publish(owner / 'closed.json', dict(grant=grant_pin, operation=operation, task=task_pin,
                       current_android_terminal=terminal, original_N_transfers_total=1, original_A_transfers_total=1,
                       scientific_status=status, terminal_state='ANDROID_CLOSED_HEALTHY', journal_rows=1, journal_tail=tail))

    def parent(self, ordinal=1, attempts=5, approve=True):
        directory = self.outputs / f's22plus-server-goal-20261202-{ordinal}'
        proposal = goal.prepare(self.root, directory, self.first, goal.TOPICS[:goal.TOPICS.index(profile.M2_TOPIC)], attempts, 10000)
        if approve:
            publish(directory / 'operator-approval.json', dict(goal=proposal['goal'],
                    actual_user_text=proposal['approval'], attended=True))
        return proposal

    def open_child(self, parent, ordinal, previous, topic):
        receipt = self.task(topic)
        owner = Path(receipt['path']).parent
        publish(owner.parent / 'connector-preparation.json', dict(task=receipt, preceding_closed=previous))
        claim = goal.reserve(self.root, parent['goal'], ordinal, receipt, previous)
        Journal(owner / 'journal').append('readiness-complete', result={'fixture': 'current-health'})
        with patch.object(mainline, 'validate_task'), patch.object(mainline, 'validate_readiness'):
            grant = mainline.open_grant(self.root, Path(receipt['path']), returned_approval=parent['approval'],
                                        operator_statement=parent['approval'], goal_claim=claim)
        return receipt, grant

    def smp_evidence(self, adapter, operation, mask):
        folder = adapter.folder(profile.SELECTION, create=True)
        window = publish(folder/'late-window.json', dict(deadline_ns=550*goal.NS))
        base_capture = target.raw.publish_captured_bytes(folder, 'response', stdout=b'fixture base')
        key, identity, n0, n1 = (bytes([i])*32 for i in range(1, 5))
        key_path = folder/'fixture.key'
        key_path.write_bytes(key)
        manifest = dict(key_path=str(key_path), candidate_id=identity.hex())
        boot = uuid.UUID('01234567-89ab-cdef-0123-456789abcdef')
        first_mask = 0xff if mask == 'STABLE_EIGHT' else 0x0f
        base = dict(runtime_schema=smp_wire.verify.SMP_SCHEMA, download_ready=True, boot_id=str(boot),
                    uptime_ms=49_000, smp_base_frame_sha256=base_capture.stdout['sha256'],
                    smp_first=smp_wire.verify.cpu_mask(first_mask.bit_count(), first_mask))
        late_mask = 0x0f if mask == 'PARTIAL_MASK' else 0xff
        query = link_wire.frame(b'G030ASK1', 16, key, identity, n0, n1, boot.bytes, 49_000, 0)
        reply = link_wire.frame(b'G030WIT1', 17, key, identity, n0, n1, boot.bytes, 49_000, 70_000,
                                floor_ms=link_wire.FLOOR_MS)
        diagnostics = (smp_wire.POLICY.pack(2, 0, 2, b'', 2, 0)*len(smp_wire.POLICIES)
                       + smp_wire.TEMPERATURE.pack(2, 0)*len(smp_wire.ZONES))
        body = (b'G0QCPU01' + reply[8:136] + bytes.fromhex(base['smp_base_frame_sha256'])
                + struct.pack('<II', late_mask.bit_count(), late_mask) + diagnostics)
        sidecar = body + link_wire.tag(key, identity, 23, body)
        target.raw.publish_captured_bytes(folder, 'late-query', stdout=query)
        reply_capture = target.raw.publish_captured_bytes(folder, 'witness', stdout=reply)
        sidecar_capture = target.raw.publish_captured_bytes(folder, 'smp-cpu', stdout=sidecar)
        intent = publish(folder/'witness-intent.json', dict(requested_ns=120*goal.NS))
        witness = publish(folder/'witness-complete.json', dict(intent=intent, finished_ns=122*goal.NS,
                          reply=pin(reply_capture.receipt_path)))
        publish(folder/'smp-cpu-complete.json', dict(witness=witness, finished_ns=123*goal.NS,
                capture=pin(sidecar_capture.receipt_path)))
        base_attempt = publish(folder/'attempt.json', dict(nonce=n0.hex()))
        # Model the already qualified base and transport brackets. The actual
        # SMP rederiver still authenticates the sealed late reply and sidecar.
        self.patch(profile, 'image_binding', lambda *_: manifest)
        self.patch(smp_wire.verify, 'verify_capture', lambda *_: base)
        self.patch(ufs, 'rederive_witness', lambda *_: dict(window=window, witness=witness, uptime_ms=70_000,
                   base=dict(attempt=base_attempt, response=pin(base_capture.receipt_path))))
        smp = ufs.rederive_smp(adapter, dict(operation, N=dict(operation['N'], schema=profile.SMP_SCHEMA)))
        self.assertEqual(smp['cpu']['cpu_result'], mask)
        eof = publish(folder/'smp-close.json', dict(cpu=smp['complete'], eof=True, extra_bytes=0,
                      finished_ns=124*goal.NS))
        return smp, eof

    def stopped_child(self, *, topic=profile.SMP_TOPIC, mask='PARTIAL_MASK', error='SmpPrePermitStop',
                      healthy=True, fresh=True, automatic=True, odin_complete=True, early_stop=False, permit=False,
                      extra_row=None, recovery_error=False, wrong_owner=False, wrong_a=False,
                      wrong_status=False, unhealthy_record=None, reversed_effects=False, foreign_health=False,
                      journal_stop=True):
        parent = self.parent(attempts=len(goal.TOPICS) + 1)
        previous = self.first
        if topic is None:
            task_pin = self.task(None)
            grant = publish(Path(task_pin['path']).parent/'grant.json',
                            dict(host_boot=records.host_boot(), deadline_ns=1810*goal.NS))
        else:
            ordinal = goal.TOPICS.index(topic)
            for i, earlier in enumerate(goal.TOPICS[:ordinal]):
                task, grant = self.open_child(parent, i, previous, earlier)
                previous = self.close(task, grant, 'proved')
            task_pin, grant = self.open_child(parent, ordinal, previous, topic)
        task = read(verify(task_pin))
        op = Path(task_pin['path']).parent / 'operation-0001'
        op.mkdir()
        operation = dict(operation=profile.OPERATION, grant=grant, task=task_pin, N=task['N'], A=task['A'],
                         usb_reconnect=False)
        owner = publish(op/'operation.json', operation)
        adapter = Adapter(self.root, op)
        publish(adapter.folder('preflight', create=True)/'health.json',
                dict(self.health, boot_id_sha256='initial-boot') if fresh else self.health)
        journal = Journal(op/'journal')

        def append(second, event, **data):
            with patch.object(records, 'clock', return_value=second * goal.NS):
                return journal.append(event, **data)

        def launch(step, role, second, end, *, wrong_artifact=False, **extra):
            folder = adapter.folder(step)/'attempt-fixture'
            folder.mkdir(parents=True)
            return publish(folder/'launch.json', dict(step=step, role=role,
                ap=operation['N' if wrong_artifact else role]['ap'],
                member=operation[role]['member'], boottime_ns=second*goal.NS, arrival_deadline_ns=end,
                ticket={'fixture': step}, revalidation={'fixture': True}, **extra))

        departure = dict(step='android-download', action='download', role='A', recovery=False, detail={})
        if not reversed_effects:
            append(11, 'effect-intent', **departure)
        native = launch('install-native-first', 'N', 20, 100*goal.NS)
        append(20, 'effect-intent', step='install-native-first', action='transfer', role='N',
               recovery=False, detail=dict(launch=native))
        if reversed_effects:
            append(20, 'effect-intent', **departure)
        append(21, 'step-complete', step='install-native-first', result=publish(op/'install-native-first.json', {}))
        append(22, 'step-start', step=profile.SELECTION, action='mainline-download', role='N')
        cpu, eof = self.smp_evidence(adapter, operation, mask)
        if permit:
            append(124, 'effect-intent', step=profile.SELECTION, action='mainline-download', role='N',
                   recovery=False, detail={})
        if journal_stop:
            error_class = ufs.SmpPrePermitStop if error == 'SmpPrePermitStop' else TimeoutError
            session = Session(self.root, op, adapter)
            with patch.object(auto, 'attempt', return_value=None,
                              side_effect=TimeoutError('fixture observation stop') if recovery_error else None), \
                    patch.object(records, 'clock', return_value=(123 if early_stop else 125)*goal.NS):
                pending = mainline_session.Coordinator(session).stopped(error_class('fixture stop'))
            self.assertEqual(pending['state'], 'AWAITING_ATTENDED_RECOVERY')
            stop, = [row for row in journal.rows() if row['event'] == 'stopped']
            self.assertEqual(stop['data']['error_type'], error)

        window_binding = {}
        deadline_ns = read(verify(grant))['deadline_ns']
        if automatic and topic == profile.SMP_TOPIC:
            recovery = op/auto.FOLDER
            recovery.mkdir()
            window = auto.window(adapter, operation, epoch=read(verify(grant))['host_boot'])
            automatic_window = publish(recovery/'window.json', window)
            # This arrival is earlier than the removed guest-derived floor.
            publish(recovery/'observation.json', dict(window=automatic_window,
                status='EXACT_DOWNLOAD_OBSERVED', observed_ns=580*goal.NS, ticket={'fixture': 'observation'}))
            window_binding = dict(recovery_window=automatic_window)
            deadline_ns = window['deadline_ns']
        rollback_sec = 581 if automatic else 800
        append(rollback_sec, 'step-start', step='recover-android', action='transfer', role='A')
        rollback = launch('recover-android', 'A', rollback_sec, deadline_ns,
                          wrong_artifact=wrong_a, **window_binding)
        append(rollback_sec, 'effect-intent', step='recover-android', action='transfer', role='A',
               recovery=True, detail=dict(launch=rollback))
        output = b'Setup Connection\nUpload Binaries\nboot.img.lz4 100%\nClose Connection\n'
        odin = target.raw.publish_captured_bytes(Path(rollback['path']).parent, 'odin',
                                                stdout=output if odin_complete else b'')
        result = publish(op/'recover-android.json', dict(action='transfer', role='A', launch=rollback,
                         raw=pin(odin.receipt_path), completed=True))
        append(rollback_sec+4, 'step-complete', step='recover-android', result=result)
        append(rollback_sec+5, 'step-start', step='recovery-health', action='health', role='A')
        health_folder = adapter.folder('recovery-health', create=True)
        capture_folder = adapter.folder('preflight') if foreign_health else health_folder
        health_capture = target.raw.publish_captured_bytes(capture_folder, 'health-fixture', stdout=b'rooted')
        health = publish(health_folder/'health.json', dict(self.health, rooted_android_health=healthy,
                         captures=[pin(health_capture.receipt_path)]))
        publish(adapter.folder('recovery-health')/'result.json', dict(action='health', health=health))
        final = publish(op/'recovery-health.json', dict(action='health', health=health))
        tail = append(rollback_sec+19, 'step-complete', step='recovery-health', result=final)
        if extra_row:
            event, fields = extra_row
            tail = append(rollback_sec+20, event, **fields)
        status = 'SMP_' + ('CHANGED_MASK' if wrong_status else mask)
        goal.ADAPTERS[profile.SMP_TOPIC] = goal.Adapter('fixture', (), Mock(), self.validate, goal.smp_v1.classify)
        if (topic == profile.SMP_TOPIC and mask in goal.smp_v1.NEGATIVE and healthy and fresh and odin_complete
                and not any((permit, wrong_owner, wrong_a, wrong_status, unhealthy_record, extra_row))):
            publish(op.parent/'source-snapshot.json', {'fixture': 'sources'})
            with patch.object(mainline, 'validate_task'), patch.object(mainline.tasks, 'validate_grant'), \
                    patch.object(registry, 'retire_f1_owner'):
                closure = mainline.close_task(self.root, Path(task_pin['path']))
        else:
            # Negative cases also cover inconsistent records which the live
            # close path cannot publish.
            terminal = publish(op/'terminal.json', dict(grant=grant, research_closed=True, recovered=True,
                operation_record=self.first if wrong_owner else owner,
                terminal_state='UNKNOWN' if unhealthy_record == 'terminal' else 'ANDROID_CLOSED_HEALTHY',
                terminal_step='recovery-health', terminal_result=final,
                mainline=dict(status=status, smp_cpu=cpu, smp_cpu_result=mask, smp_pre_permit_close=eof,
                    automatic_download_return_proved=False, original_a_return_proved=True)))
            closure = publish(op.parent/'closed.json', dict(grant=grant, operation=owner, task=task_pin,
                current_android_terminal=terminal, original_N_transfers_total=1, original_A_transfers_total=1,
                scientific_status=status, recovered=True,
                terminal_state='UNKNOWN' if unhealthy_record == 'closure' else 'ANDROID_CLOSED_HEALTHY',
                journal_rows=len(journal.rows()), journal_tail=tail))
        return closure, parent

    def assert_closure_refused(self, closure, message='previous journal is unresolved'):
        with self.assertRaisesRegex(SessionError, message):
            goal.checked_closure(self.root, closure)
        with self.assertRaisesRegex(SessionError, message):
            goal.progress(self.root, closure)
        self.assertIn('physical_hold', goal.research_status(self.root, Path(closure['path'])))

    def assert_stopped_child_refused(self, *, message='previous journal is unresolved', **options):
        closure, parent = self.stopped_child(**options)
        self.assert_closure_refused(closure, message)
        return closure, parent

    def assert_smp_retry(self, closure, parent, mask, attribution):
        self.assertEqual(goal.tip(self.root), closure)
        _, operation, terminal = goal.checked_closure(self.root, closure)
        self.assertEqual(goal.smp_v1.classify(self.root, operation, terminal), 'expected-negative')
        facts = terminal['mainline']
        self.assertEqual(facts['status'], 'SMP_' + mask)
        self.assertEqual(facts['recovery_attribution'], attribution)
        self.assertFalse(facts['replay_authorized'])
        self.assertFalse(facts['automatic_recovery_proved'])
        self.assertFalse(facts.get('automatic_recovery_trigger_proved', False))
        self.assertEqual(goal.progress(self.root, closure), goal.TOPICS.index(profile.SMP_TOPIC))
        status = goal.research_status(self.root)
        self.assertEqual(status['completed'], goal.TOPICS[:goal.TOPICS.index(profile.SMP_TOPIC)])
        self.assertEqual(status['next_topic'], profile.SMP_TOPIC)
        goal.prepare(self.root, self.outputs/'s22plus-server-goal-20261202-2', closure, [profile.SMP_TOPIC], 1, 10000)
        goal.select(self.root, parent['goal'], goal.TOPICS.index(profile.SMP_TOPIC)+1, self.task(profile.SMP_TOPIC), closure)
        persisted = read(verify(read(verify(closure))['current_android_terminal']))
        self.assertNotIn('recovery_attribution', persisted['mainline'])
        self.assertEqual(goal.smp_v1.classify(self.root, operation, persisted), 'expected-negative')
        return facts

    def test_smp_partial_stop_advances_with_automatic_owner_before_old_attribution_floor(self):
        closure, parent = self.stopped_child()
        self.assert_smp_retry(closure, parent, 'PARTIAL_MASK', 'automatic-owner')

    def test_smp_changed_stop_advances_with_attended_recovery_without_automatic_arrival(self):
        closure, parent = self.stopped_child(mask='CHANGED_MASK', automatic=False, recovery_error=True)
        facts = self.assert_smp_retry(closure, parent, 'CHANGED_MASK', 'attended-recover')
        self.assertNotIn('automatic_download_arrival_observed', facts)

    def assert_smp_negative_refused(self, closure):
        closed = read(verify(closure))
        operation = read(verify(closed['operation']))
        terminal = read(verify(closed['current_android_terminal']))
        with self.subTest(entry='classify'), self.assertRaisesRegex(SessionError, 'previous journal is unresolved'):
            goal.smp_v1.classify(self.root, operation, terminal)
        with self.subTest(entry='checked_closure'):
            self.assert_closure_refused(closure)

    def test_base_owner_without_stop_cannot_supply_smp_negative(self):
        closure, _ = self.stopped_child(topic=profile.BASE_V1_TOPIC, journal_stop=False)
        self.assert_smp_negative_refused(closure)

    def test_direct_smp_negative_requires_exact_terminal_json_types(self):
        closure, _ = self.stopped_child()
        _, operation, projected = goal.checked_closure(self.root, closure)
        persisted = read(verify(read(verify(closure))['current_android_terminal']))
        for form, terminal in (('sealed', persisted), ('projected', projected)):
            for field, impostor in (('original_a_return_proved', 1), ('automatic_recovery_proved', 0)):
                with self.subTest(form=form, field=field), self.assertRaises(SessionError):
                    changed = dict(terminal, mainline=dict(terminal['mainline'], **{field: impostor}))
                    goal.smp_v1.classify(self.root, operation, changed)

    def test_smp_attended_recovery_without_stop_remains_unresolved(self):
        closure, _ = self.stopped_child(mask='CHANGED_MASK', automatic=False, journal_stop=False)
        self.assert_smp_negative_refused(closure)

    def test_smp_automatic_recovery_without_stop_remains_unresolved(self):
        closure, _ = self.stopped_child(journal_stop=False)
        self.assert_smp_negative_refused(closure)

    def assert_smp_recovery_refuses_proof_claims(self, **options):
        closure, _ = self.stopped_child(**options)
        closure_path = verify(closure)
        closed = read(closure_path)
        terminal_path = verify(closed['current_android_terminal'])
        terminal = read(terminal_path)
        for location in ('closure', 'terminal', 'facts'):
            for flag in ('automatic_recovery_trigger_proved', 'automatic_recovery_proved',
                         'automatic_download_return_proved', 'fallback_trigger_proof'):
                with self.subTest(location=location, flag=flag):
                    edited_closed = dict(closed)
                    edited_terminal = dict(terminal, mainline=dict(terminal['mainline']))
                    records_by_location = dict(closure=edited_closed, terminal=edited_terminal,
                                               facts=edited_terminal['mainline'])
                    records_by_location[location][flag] = True
                    terminal_path.unlink()
                    edited_closed['current_android_terminal'] = publish(terminal_path, edited_terminal)
                    closure_path.unlink()
                    self.assert_smp_negative_refused(publish(closure_path, edited_closed))

    def test_smp_attended_recovery_refuses_proof_claims(self):
        self.assert_smp_recovery_refuses_proof_claims(mask='CHANGED_MASK', automatic=False)

    def test_smp_automatic_recovery_refuses_proof_claims(self):
        self.assert_smp_recovery_refuses_proof_claims()

    def test_smp_other_stop_remains_unresolved(self):
        closure, parent = self.assert_stopped_child_refused(error='TimeoutError')
        with self.assertRaisesRegex(SessionError, 'previous journal is unresolved'):
            goal.prepare(self.root, self.outputs/'s22plus-server-goal-20261202-2', closure,
                         [profile.SMP_TOPIC], 1, 10000)
        with self.assertRaisesRegex(SessionError, 'previous journal is unresolved'):
            goal.select(self.root, parent['goal'], goal.TOPICS.index(profile.SMP_TOPIC)+1, self.task(profile.SMP_TOPIC), closure)

    def test_smp_stop_after_permit_remains_unresolved(self):
        self.assert_stopped_child_refused(permit=True)

    def test_smp_stop_with_permit_sent_receipt_remains_unresolved(self):
        closure, _ = self.stopped_child()
        op = Path(closure['path']).parent/'operation-0001'
        publish(op/('io-' + profile.SELECTION)/'permit-sent.json', {'sent_ns': 90*goal.NS})
        self.assert_closure_refused(closure)

    def test_smp_stop_with_mainline_control_receipt_remains_unresolved(self):
        closure, _ = self.stopped_child()
        op = Path(closure['path']).parent/'operation-0001'
        publish(op/('io-' + profile.SELECTION)/'control-intent.json', {'requested_ns': 90*goal.NS})
        self.assert_closure_refused(closure)

    def test_smp_stop_with_ml030_return_intent_remains_unresolved(self):
        self.assert_stopped_child_refused(extra_row=(ufs.RETURN_EVENT, dict(step=profile.SELECTION)))

    def test_smp_stop_with_mainline_control_completion_remains_unresolved(self):
        self.assert_stopped_child_refused(extra_row=('step-complete', dict(step=profile.SELECTION)))

    def test_smp_stop_without_healthy_recovery_remains_unresolved(self):
        self.assert_stopped_child_refused(healthy=False)

    def test_smp_stop_with_initial_boot_health_remains_unresolved(self):
        self.assert_stopped_child_refused(fresh=False)

    def test_smp_stop_with_foreign_health_capture_remains_unresolved(self):
        self.assert_stopped_child_refused(foreign_health=True)

    def test_smp_stop_with_unhealthy_terminal_remains_unresolved(self):
        self.assert_stopped_child_refused(unhealthy_record='terminal', message='original A unproved')

    def test_smp_stop_with_unhealthy_closure_remains_unresolved(self):
        self.assert_stopped_child_refused(unhealthy_record='closure', message='original A unproved')

    def test_smp_stop_before_sealed_witness_remains_unresolved(self):
        self.assert_stopped_child_refused(early_stop=True)

    def test_smp_stop_with_missing_or_changed_sidecar_remains_unresolved(self):
        closure, _ = self.stopped_child()
        folder = Path(closure['path']).parent/'operation-0001'/('io-' + profile.SELECTION)
        raw_path = target.raw.load_handle(folder/'smp-cpu.capture.json').stdout_path
        raw_path.chmod(0o600)
        raw_path.write_bytes(b'bad sidecar')
        self.assert_closure_refused(closure)
        raw_path.unlink()
        self.assert_closure_refused(closure)

    def test_smp_stop_with_stable_eight_remains_unresolved(self):
        self.assert_stopped_child_refused(mask='STABLE_EIGHT')

    def test_smp_stop_with_scientific_status_disagreeing_with_capture_remains_unresolved(self):
        self.assert_stopped_child_refused(wrong_status=True)

    def test_unenrolled_smp_rejects_a_different_closed_owner(self):
        closure, _ = self.stopped_child()
        adapters = {topic: adapter for topic, adapter in goal.ADAPTERS.items() if topic != profile.SMP_TOPIC}
        with patch.object(goal, 'ADAPTERS', adapters):
            with self.assertRaisesRegex(SessionError, 'unknown completed SMP predecessor'):
                goal.progress(self.root, closure)

    def test_unenrolled_m3_only_rederives_its_closed_predecessor(self):
        task = self.task(profile.M3_TOPIC)
        grant = publish(Path(task['path']).parent/'grant.json', {'fixture': 'different owner'})
        closure = self.close(task, grant, 'PASS_M3_SHORT_BASELINE')
        adapters = {topic: adapter for topic, adapter in goal.ADAPTERS.items() if topic != profile.M3_TOPIC}
        with patch.object(goal, 'ADAPTERS', adapters):
            self.assertIs(goal.decoder(profile.M3_TOPIC), goal.COMPLETED[profile.M3_TOPIC])
            with self.assertRaisesRegex(SessionError, 'no reviewed physical topic'):
                goal.enrolled(profile.M3_TOPIC)
            with self.assertRaisesRegex(SessionError, 'unknown completed M3 predecessor'):
                goal.progress(self.root, closure)

    def test_smp_two_stops_remain_unresolved(self):
        closure, _ = self.stopped_child(extra_row=('stopped', dict(error_type='SmpPrePermitStop')))
        self.assert_smp_negative_refused(closure)

    def test_smp_stop_with_replayed_transfer_remains_unresolved(self):
        self.assert_stopped_child_refused(extra_row=('effect-intent', dict(step='recover-android',
            action='transfer', role='A', recovery=True, detail={})))

    def test_smp_stop_with_reversed_effects_remains_unresolved(self):
        self.assert_stopped_child_refused(reversed_effects=True)

    def test_smp_stop_with_foreign_terminal_owner_remains_unresolved(self):
        self.assert_stopped_child_refused(wrong_owner=True)

    def test_smp_stop_with_different_a_remains_unresolved(self):
        self.assert_stopped_child_refused(wrong_a=True)

    def test_smp_stop_without_completed_raw_rollback_remains_unresolved(self):
        self.assert_stopped_child_refused(odin_complete=False)

    def test_base_stop_remains_unresolved_even_with_smp_stop_type(self):
        self.assert_stopped_child_refused(topic=profile.BASE_V1_TOPIC)

    def test_legacy_stop_remains_unresolved_even_with_smp_stop_type(self):
        self.assert_stopped_child_refused(topic=None)

    def test_legacy_series_cannot_spend_a_slot_on_m2(self):
        earlier = goal.TOPICS[:goal.TOPICS.index(profile.M2_TOPIC)]
        parent = self.parent(attempts=len(earlier) + 2)
        previous = self.first
        for i, (topic, status) in enumerate(zip((earlier[0], *earlier),
                                                ('expected-negative', *('proved' for _ in earlier)))):
            self.assertEqual(goal.research_status(self.root)['next_topic'], topic)
            task, grant = self.open_child(parent, i, previous, topic)
            self.assertEqual(read(verify(grant))['returned_approval'], parent['approval'])
            previous = self.close(task, grant, status)
        self.assertEqual(goal.tip(self.root), previous)
        self.assertEqual(goal.research_status(self.root)['next_topic'], profile.M2_TOPIC)
        with self.assertRaises(SessionError):
            goal.select(self.root, parent['goal'], len(earlier)+1, self.task(profile.M2_TOPIC), previous)
        for topics, attempts in (([profile.SMP_TOPIC,profile.M2_TOPIC],1), ([profile.M2_TOPIC],2)):
            with self.assertRaises(SessionError):
                goal.m2_parent_scope(topics,attempts)
        destination = self.outputs/'s22plus-server-goal-20261202-2'
        with self.assertRaisesRegex(SessionError, 'requires recovered pre-transfer stop'):
            goal.prepare(self.root, destination, previous, [profile.M2_TOPIC], 1, 10000)
        with patch.object(goal.m2_owner, 'PRETRANSFER_CLOSED', previous['sha256']):
            with self.assertRaisesRegex(SessionError, 'previous child or original A unproved'):
                goal.prepare(self.root, destination, previous, [profile.M2_TOPIC], 1, 10000)
        self.assertFalse(destination.exists())

    def test_unresolved_reservation_and_stale_parent_cannot_branch(self):
        first = self.parent()
        other = self.parent(2)
        task, grant = self.open_child(first, 0, self.first, goal.TOPICS[0])
        self.assertIn('physical_hold', goal.research_status(self.root))
        with self.assertRaises(SessionError):
            goal.reserve(self.root, other['goal'], 0, self.task(goal.TOPICS[0]), self.first)
        self.close(task, grant, 'proved')
        with self.assertRaises(SessionError):
            goal.reserve(self.root, other['goal'], 0, self.task(goal.TOPICS[0]), self.first)
        with self.assertRaisesRegex(SessionError, 'stale goal predecessor'):
            self.parent(3)

    def test_effect_revalidation_and_original_authority_on_withdrawal(self):
        parent = self.parent()
        task_pin, grant_pin = self.open_child(parent, 0, self.first, goal.TOPICS[0])
        grant = read(verify(grant_pin))
        task = read(verify(task_pin))
        self.validate.side_effect = SessionError('qualification changed')
        with self.assertRaisesRegex(SessionError, 'qualification changed'):
            goal.guard(self.root, task_pin, grant)
        publish(Path(parent['goal']['path']).parent / 'withdrawn.json', {'withdrawn': True})
        self.validate.side_effect = None
        with self.assertRaisesRegex(SessionError, 'withdrawn'):
            goal.guard(self.root, task_pin, grant)
        with patch.dict(goal.ADAPTERS, clear=True), patch.object(mainline, 'validate_readiness',
                return_value=dict(host_boot=grant['host_boot'], observed_ns=grant['opened_ns'])):
            mainline.tasks.validate_grant(task, grant, Path(grant_pin['path']))
            self.assertTrue(mainline.source_paths(self.root, image=task['N'], recovery=True))

    def test_missing_consent_scope_prerequisite_and_clock(self):
        parent = self.parent(approve=False)
        task = self.task(goal.TOPICS[0])
        with self.assertRaises(FileNotFoundError):
            goal.select(self.root, parent['goal'], 0, task, self.first)
        parent = self.parent(2)
        for wrong in (None, goal.TOPICS[-1]):
            with self.assertRaises(SessionError):
                goal.select(self.root, parent['goal'], 0, self.task(wrong), self.first)
        self.now += (10000 - 1799) * goal.NS
        with self.assertRaisesRegex(SessionError, 'insufficient recovery time'):
            goal.select(self.root, parent['goal'], 0, task, self.first)

    def test_unknown_result_blocks_physical_progress(self):
        parent = self.parent()
        task, grant = self.open_child(parent, 0, self.first, goal.TOPICS[0])
        previous = self.close(task, grant, 'unknown')
        status = goal.research_status(self.root)
        self.assertIn('unresolved device outcome', status['physical_hold'])
        self.assertTrue(status['host_work'])
        with self.assertRaises(SessionError):
            goal.reserve(self.root, parent['goal'], 1, self.task(goal.TOPICS[0]), previous)

    def test_bind_child_materializes_original_consent_without_reserving(self):
        parent = self.parent()
        task = self.task(goal.TOPICS[0])
        base = Path(task['path']).parent.parent
        entry = self.root / connector.ENTRY
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text('fixture entry')
        child = read(verify(task))
        proposal = publish(base / 'task-1/proposal.json', dict(task=task,
                           approval=mainline.tasks.approval_text(child, task), grants_device_authority=False))
        publish(base / 'connector-preparation.json', dict(schema='s22plus-mainline-connector-preparation-v1',
                status='PREPARED_H0_NOT_RUN_APPROVAL', task=task, review=child['review'],
                proposal=proposal, preceding_closed=self.first))
        saved = goal.bind_child(self.root, parent['goal'], 0, base)
        self.assertEqual(saved, goal.bind_child(self.root, parent['goal'], 0, base))
        self.assertEqual(connector.bundle(self.root, base, approval=True)['approval'], saved)
        record = read(verify(saved))
        self.assertEqual(record['actual_user_text'], parent['approval'])
        self.assertEqual(record['selected_returned_approval'], parent['approval'])
        self.assertEqual(goal.tip(self.root), self.first)
        self.assertFalse((base / 'task-1/grant.json').exists())

    def test_missing_goal_or_leaf_decoder_preserves_terminal_failure_path(self):
        image = read(verify(self.task(goal.TOPICS[0])))['N']
        with patch.dict(sys.modules, {'s22plus_mainline_goal_v1': None}), self.assertRaises(ValueError):
            profile.image_binding(image)
        for error in (ImportError(), SyntaxError()):
            goal.ADAPTERS[goal.TOPICS[0]].bind_image.side_effect = error
            with self.assertRaisesRegex(ValueError, 'topic validator unavailable'):
                profile.image_binding(image)

    def test_unregistered_child_cannot_open_parent(self):
        with patch.dict(goal.ADAPTERS, clear=True), self.assertRaisesRegex(SessionError, 'not enrolled'):
            self.parent()

    def test_base_parent_after_installed_root_children_requires_enrollment(self):
        topic = profile.BASE_V1_TOPIC
        installed_topics = goal.TOPICS[:goal.TOPICS.index(topic)]
        parent = self.parent()
        previous = self.first
        for ordinal, installed_topic in enumerate(installed_topics):
            task, grant = self.open_child(parent, ordinal, previous, installed_topic)
            previous = self.close(task, grant, 'proved')

        destination = self.outputs / 's22plus-server-goal-20261202-2'
        preceding_adapters = {name: goal.ADAPTERS[name] for name in installed_topics}
        with patch.object(goal, 'ADAPTERS', preceding_adapters):
            with self.assertRaisesRegex(SessionError, 'capability is not enrolled'):
                goal.prepare(self.root, destination, previous, (topic,), 1, 3600)
            self.assertFalse(destination.exists())

        prepared = goal.prepare(self.root, destination, previous, (topic,), 1, 3600)
        record = read(verify(prepared['goal']))
        self.assertEqual(record['first'], previous)
        self.assertEqual(record['topics'], [topic])
        self.assertEqual(record['boundary']['reviews'], {topic: pin(self.root / profile.BASE_V1_REVIEW)})
        self.assertEqual(prepared['approval'],
                         f"APPROVE S22PLUS MAINLINE GOAL V1 {prepared['goal']['sha256']} 1operations 3600s attended")
        self.assertFalse(prepared['grants_device_authority'])
        self.assertFalse((destination / 'operator-approval.json').exists())


class PredepartureDownloadTests(unittest.TestCase):
    def test_census_runs_before_departure_intent_and_retains_raw_result(self):
        from device_action_raw_capture_v1 import RawCaptureError
        from s22plus_native_session_v3 import Step
        for case, command, error in [('empty', 'exit 0', RuntimeError),
                                     ('occupied', 'echo /dev/bus/usb/999/999', SessionError),
                                     ('failed', 'exit 1', RawCaptureError)]:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp).resolve()
                adapter = Mock()
                adapter.folder.return_value = folder
                executable = folder/'fixture-odin'
                executable.write_text('#!/bin/sh\n[ "$1" = -l ] || exit 2\n'+command+'\n')
                executable.chmod(0o700)
                adapter.configuration.return_value = {'odin': records.pin(executable)}
                def issue(*, before_dispatch):
                    before_dispatch()
                adapter.android.return_value.download.side_effect = issue
                goal_step = Step('android-download', 'download', 'A')
                intent = Mock(side_effect=RuntimeError('intent boundary'))
                with self.assertRaises(error) as failure:
                    Adapter.android_download(adapter, goal_step,
                        {'operation':'mainline-ram','N':{'schema':profile.M2_SCHEMA}},
                        guard=Mock(), before_dispatch=intent)
                is_empty = case == 'empty'
                self.assertEqual(intent.called, is_empty)
                self.assertEqual(str(failure.exception) == 'intent boundary', is_empty)
                self.assertTrue((folder/'predeparture-odin.capture.json').is_file())


class BaseV1ProgressionTests(unittest.TestCase):
    def test_historical_combined_network_does_not_skip_base(self):
        completed = goal.advance(0, 'installed-pid1', 'proved')
        completed = goal.advance(completed, 'installed-wifi', 'proved-both-network-topics')
        self.assertEqual(completed, 3)
        self.assertEqual(goal.next_topic(completed), profile.BASE_V1_TOPIC)
        self.assertEqual(goal.advance(completed, profile.BASE_V1_TOPIC, 'expected-negative'), completed)
        based = goal.advance(completed, profile.BASE_V1_TOPIC, 'proved')
        self.assertEqual(goal.next_topic(based), profile.SMP_TOPIC)
        # A partial or changed CPU mask is a recorded negative: the SMP topic stays open.
        self.assertEqual(goal.advance(based, profile.SMP_TOPIC, 'expected-negative'), based)
        self.assertEqual(goal.next_topic(goal.advance(based, profile.SMP_TOPIC, 'proved')), profile.M2_TOPIC)
        with self.assertRaises(SessionError):
            goal.advance(completed, profile.BASE_V1_TOPIC, 'unresolved')

    def test_base_schema_requires_a_reviewed_adapter(self):
        self.assertEqual(profile.goal_topic({'schema':profile.BASE_V1_SCHEMA}), profile.BASE_V1_TOPIC)
        self.assertIsNone(profile.goal_topic({'schema':'s22plus-mainline-goal-installed-base-v1-v1'}))
        unreviewed = {topic: adapter for topic, adapter in goal.ADAPTERS.items()
                      if topic not in (profile.BASE_V1_TOPIC, profile.SMP_TOPIC)}
        with patch.object(goal, 'ADAPTERS', unreviewed):
            # Admission needs the reviewed adapter. The closed base-v1 owner keeps
            # only its completed-predecessor decoder for rederivation.
            with self.assertRaisesRegex(SessionError, 'no reviewed physical topic'):
                goal.enrolled(profile.BASE_V1_TOPIC)
            self.assertIs(goal.decoder(profile.BASE_V1_TOPIC), goal.COMPLETED[profile.BASE_V1_TOPIC])
            with self.assertRaisesRegex(SessionError, 'no reviewed physical topic'):
                goal.enrolled(profile.SMP_TOPIC)
            self.assertIs(goal.decoder(profile.SMP_TOPIC), goal.COMPLETED[profile.SMP_TOPIC])



class BaseV1ReviewTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in base_v1.SOURCES:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)
        self.output = self.root / profile.BASE_V1_REVIEW
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.verdict = self.root / 'verdict.json'

    def generate(self):
        return review_record.generate(self.root, 'fixture-reviewer', base_v1.SCOPE, self.verdict, self.output)

    def test_fixture_enrollment_and_task_source_closure(self):
        self.assertIsNone(goal.reviewed_base_v1(self.root))
        publish(self.verdict, dict(verdict='PASS_GO', findings=[]))
        receipt = self.generate()
        review = read(verify(receipt))
        self.assertEqual(review['schema'], profile.REVIEW_SCHEMA)
        self.assertEqual(review['findings'], [])
        self.assertEqual([row['path'] for row in review['sources']], sorted(set(base_v1.SOURCES)))
        adapter = goal.reviewed_base_v1(self.root)
        self.assertIs(adapter.bind_image, base_v1.binding)
        with patch.dict(goal.ADAPTERS, {profile.BASE_V1_TOPIC: adapter}):
            image = {'schema': profile.BASE_V1_SCHEMA}
            self.assertEqual(mainline.capability(self.root, image=image), receipt)
            self.assertEqual(mainline.capability(self.root, image=image, recovery=True), receipt)
        (self.root / base_v1.SOURCES[0]).write_text('changed after review')
        self.assertIsNone(goal.reviewed_base_v1(self.root))

    def test_enrollment_refuses_review_without_all_required_fields(self):
        record = dict(schema=profile.REVIEW_SCHEMA, verdict='PASS_GO', scope=base_v1.SCOPE,
                      reviewer='fixture-reviewer', findings=[], sources=base_v1.source_pins(self.root))
        for change in (dict(verdict='HOLD'), dict(findings=['blocking']), dict(sources=record['sources'][:-1]),
                       dict(scope='wrong'), dict(reviewer=' '), dict(schema='wrong')):
            with self.subTest(field=next(iter(change))):
                publish(self.output, dict(record, **change))
                self.assertIsNone(goal.reviewed_base_v1(self.root))
                self.output.unlink()

    def test_generator_refuses_missing_malformed_or_blocking_verdict(self):
        with self.assertRaises(FileNotFoundError):
            self.generate()
        for data in (b'PASS_GO', b'{"verdict":"PASS_GO"}', b'{"verdict":"HOLD","findings":[]}',
                     b'{"verdict":"PASS_GO","findings":[{"severity":"BLOCKING"}]}',
                     b'{"verdict":"PASS_GO","findings":[{}]}',
                     b'{"verdict":"HOLD","verdict":"PASS_GO","findings":[]}'):
            with self.subTest(verdict=data):
                self.verdict.write_bytes(data)
                with self.assertRaises(ValueError):
                    self.generate()
                self.assertFalse(self.output.exists())

    def test_generator_accepts_nits_and_refuses_overwrite(self):
        publish(self.verdict, dict(verdict='PASS_GO', findings=[dict(severity='NIT', detail='fixture')]))
        result = self.generate()
        self.assertEqual(read(verify(result))['findings'], [])
        with self.assertRaises(FileExistsError):
            self.generate()


class BaseV1ValidationTests(unittest.TestCase):
    def test_shallow_retained_candidate_is_rejected(self):
        with self.assertRaisesRegex(SessionError, 'requires the retained rebuild4 candidate'):
            base_v1.retained_bundle(Path('/tmp/candidate'))

    def test_exact_published_image_and_ap_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            owner = root / 'workspace/private/fixture'
            owner.mkdir(parents=True)
            candidate = root / base_v1.RETAINED
            keys = candidate / 'lan'
            keys.mkdir(parents=True)
            for name in ('known', 'client'):
                (keys / name).write_bytes(name.encode())
            key = candidate / 'key'
            key.write_bytes(b'k' * 32)
            known = pin(keys / 'known')
            identity = hashlib.sha256(b'S22PLUS-RO-HANDOFF-1' + key.read_bytes()
                                      + bytes.fromhex(known['sha256'])).hexdigest()
            manifest = dict(key_path=str(key), candidate_id=identity, inputs=[known], lan_peer='192.0.2.2',
                            network=dict(host_ip='198.51.100.1', netmask='255.255.255.252'),
                            init={}, observer={}, dtb={}, initramfs={}, handoff_members={'usr/lib/g0q_ml030.ko': {}})
            loader = dict(kernel=dict(image='fixture', sha256='0' * 64, file_size=1), loader={})
            plan = dict(host='192.0.2.2/24', interface='fixture', ifindex=2, usb_network='198.51.100.0/30',
                        known=str(keys / 'known'), client=str(keys / 'client'))
            files = dict(known=known, client=pin(keys / 'client'))
            for name, path in (('ssh', '/usr/bin/ssh'), ('ip', '/usr/sbin/ip')):
                files[name] = dict(path=str(Path(path).resolve()), sha256='0' * 64, size=1)
            ap_path = candidate / 'AP.tar.md5'
            make_ap(ap_path)
            ap = pin(ap_path)
            receipts = dict(static=dict(path=str(candidate / 'qualified-static.json')))
            qualified = dict(schema=base_v1.QUALIFICATION, status='QUALIFIED_H0_ONLY', device_actions=0,
                             ap=ap, member=base_v1.member_receipt(ap), retained=receipts, lan_plan=plan, lan_files=files)
            qualification = publish(owner / 'qualified-final.json', qualified)
            image = base_v1.image_record(candidate, qualification, qualified, manifest, loader)
            receipt = publish(owner / 'image-final.json', image)

            def verify_fixture(item, **kwargs):
                return Path(item['path']) if item in (files['ssh'], files['ip']) else verify(item, **kwargs)

            with patch.object(profile, 'ROOT', root), patch.object(base_v1, 'IMAGE_SHA', receipt['sha256']), \
                    patch.object(base_v1, 'retained_bundle', return_value=(root, receipts, ap, manifest, loader)), \
                    patch.object(base_v1, 'verify', side_effect=verify_fixture):
                base_v1.validate(root, {'N': image})
                self.assertEqual(base_v1.binding(image)['report_version'], 22)
                with self.assertRaisesRegex(SessionError, 'unpublished base-v1 image'):
                    base_v1.validate(root, {'N': dict(image, run_id_hex='0' * 32)})
                with self.assertRaisesRegex(SessionError, 'checkout differs'):
                    base_v1.validate(root / 'other', {'N': image})
                ap_path.write_bytes(b'changed')
                with self.assertRaises(profile.transport.F1TransportError):
                    base_v1.validate(root, {'N': image})
