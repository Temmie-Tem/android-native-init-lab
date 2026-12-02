"""Cross-topic goal progression against synthetic one-shot owners. No device I/O."""
from contextlib import nullcontext
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workspace/public/src/scripts/revalidation'))
sys.path.insert(0, str(ROOT / 'workspace/public/src/scripts/host_tools'))
import s22plus_mainline_terminal_v1 as connector
import consumed_candidate_registry_v1 as registry
import s22plus_mainline_base_v1 as base_v1
import s22plus_mainline_base_v1_review_record as review_record
import s22plus_mainline_goal_v1 as goal
import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_task_v1 as mainline
import s22plus_native_target_io_v3 as target
from s22plus_native_records_v3 import Journal, SessionError, pin, publish, read, verify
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
        self.health = dict(rooted_android_health=True, captures={'synthetic': True})
        self.patch(target, 'health_projection', lambda captures, device, original: self.health)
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
                     schema=profile.BASE_V1_SCHEMA if topic == profile.BASE_V1_TOPIC else
                     f's22plus-mainline-goal-{topic}-v1' if topic else 'old')
        review = pin(self.root / profile.goal_review(topic)) if topic else None
        return publish(directory / 'task.json', dict(target='same handset', lane='same lane', A='original',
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
        proposal = goal.prepare(self.root, directory, self.first, goal.TOPICS, attempts, 10000)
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

    def test_one_returned_statement_across_negative_and_all_topics(self):
        parent = self.parent()
        previous = self.first
        for i, (topic, status) in enumerate(zip((goal.TOPICS[0], *goal.TOPICS),
                                                ('expected-negative', 'proved', 'proved', 'proved', 'proved'))):
            self.assertEqual(goal.research_status(self.root)['next_topic'], topic)
            task, grant = self.open_child(parent, i, previous, topic)
            self.assertEqual(read(verify(grant))['returned_approval'], parent['approval'])
            previous = self.close(task, grant, status)
        self.assertEqual(goal.tip(self.root), previous)
        self.assertIsNone(goal.research_status(self.root)['next_topic'])
        with self.assertRaises(SessionError):
            goal.select(self.root, parent['goal'], 5, self.task(goal.TOPICS[0]), previous)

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


class BaseV1ProgressionTests(unittest.TestCase):
    def test_historical_combined_network_does_not_skip_base(self):
        completed = goal.advance(0, 'installed-pid1', 'proved')
        completed = goal.advance(completed, 'installed-wifi', 'proved-both-network-topics')
        self.assertEqual(completed, 3)
        self.assertEqual(goal.next_topic(completed), profile.BASE_V1_TOPIC)
        self.assertEqual(goal.advance(completed, profile.BASE_V1_TOPIC, 'expected-negative'), completed)
        self.assertIsNone(goal.next_topic(goal.advance(completed, profile.BASE_V1_TOPIC, 'proved')))
        with self.assertRaises(SessionError):
            goal.advance(completed, profile.BASE_V1_TOPIC, 'unresolved')

    def test_base_schema_requires_a_reviewed_adapter(self):
        self.assertEqual(profile.goal_topic({'schema':profile.BASE_V1_SCHEMA}), profile.BASE_V1_TOPIC)
        self.assertIsNone(profile.goal_topic({'schema':'s22plus-mainline-goal-installed-base-v1-v1'}))
        unreviewed = {topic: adapter for topic, adapter in goal.ADAPTERS.items() if topic != profile.BASE_V1_TOPIC}
        with patch.object(goal, 'ADAPTERS', unreviewed):
            with self.assertRaisesRegex(SessionError, 'no reviewed physical topic'):
                profile.image_binding({'schema':profile.BASE_V1_SCHEMA})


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
