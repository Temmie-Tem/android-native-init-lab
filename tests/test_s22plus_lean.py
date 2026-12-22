"""Host-only lean runner tests. No grant file, connected process or live registry."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/'workspace/public/src/scripts/revalidation'
with patch.object(sys, 'path', [str(SCRIPTS), str(ROOT/'tests'), *sys.path]):
    from build_s22plus_direct_p3_boot import lz4_frame_store
    from test_s22plus_boot_verify import ap_with_members
    import s22plus_lean as lean

io = lean.target
registry = lean.registry
transition = lean.transition
TABLE = ('\n## Binding Target Registry\n\n| Target | Current state | Binding target contract | Live process |\n'
         '| --- | --- | --- | --- |\n')
ROW = ('| Samsung Galaxy S22+ FYG8 (`SM-S906N` / `g0q` / `S906NKSS7FYG8`) | [GOAL.md](GOAL.md) '
       '| [S22+ lean contract](docs/operations/S22PLUS_LEAN_CONTRACT.md) '
       '| [Lean runner](workspace/public/src/scripts/revalidation/s22plus_lean.py) |')


class LeanTests(unittest.TestCase):
    def fake(self, module, name, *args, **kwargs):
        return self.enterContext(patch.object(module, name, *args, **kwargs))

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT/'workspace/private/scratch')))
        private = self.root/'workspace/private'
        private.mkdir(parents=True)
        self.fake(lean, 'ROOT', self.root)
        self.fake(lean, 'BOOT_SIZE', 64)
        self.fake(lean, 'read_bytes', side_effect=lambda p:
                  (TABLE+ROW+'\n\nOther instructions.\n').encode() if p.name == 'AGENTS.md'
                  else b'# S22+ lean contract\n')
        # The real shared flock and pending owner operate only on disposable fixture paths.
        lock = registry.registry_root(self.root)/registry.SESSION_LOCK_NAME
        lock.parent.mkdir()
        lock.write_bytes(registry.SESSION_LOCK_PAYLOAD)
        lock.chmod(0o600)
        self.fake(registry, '_validate_layout')
        tool = private/'fake'
        tool.write_bytes(b'fixture only')
        tool.chmod(0o700)
        self.fake(lean, 'ADB', tool)
        self.original = self.ap('original')
        self.support = {k: lean.digest(k.encode()) for k in ('vendor_boot', 'recovery', 'dtbo')}
        profile = self.root/lean.tasks.PROFILE
        profile.parent.mkdir(parents=True)
        lean.publish(profile, dict(rollback=dict(ap=self.original), transport=dict(odin=lean.pin(tool)),
            start_health=dict(boot_sha256=lean.digest(b'o'*64), supporting_partition_sha256=self.support)))
        device = dict(serial='fixture', topology=lean.LANE)
        self.task_path = private/'task.json'
        self.task = dict(scope='ram', target=device, ap=self.ap('candidate'), boot_sha256=lean.digest(b'c'*64),
                         acm_serial='fixture', return_seconds=120, recovery_evidence=lean.pin(tool))
        self.session = self.fake(lean, '_grant', return_value=dict(device=io.TARGET, target=device,
            scope='ram', attendance='attended', end_unix=2_000_000_000))
        self.now = self.fake(lean.time, 'time', return_value=1_900_000_000)
        self.recovery = self.fake(lean.tasks, 'validate_recovery')
        self.fake(io.lane, 'capture_binding')
        self.fake(io.lane, 'revalidate_binding')
        self.fake(io, 'usb_snapshot', side_effect=self.snapshot)
        self.fake(io, 'wait_departure')
        self.fake(io, 'download_identity', return_value='bound')
        self.fake(io.MainlineReturnAndroid, 'wait_ready')
        self.fake(lean.recovery, 'ticket_generation',
                  side_effect=lambda ticket: dict(birth_time_ns=ticket.generation))
        self.wait = self.fake(transition, 'wait_for_single_live_endpoint', side_effect=self.endpoint)
        self.check = self.fake(transition, 'revalidate_endpoint_ticket')
        self.fake(lean, 'load_acm', return_value=SimpleNamespace(diagnostic=self.observe))
        self.raw = self.fake(io.raw, 'acquire_command', side_effect=self.command)
        self.calls = []
        self.fail = None
        self.temp = 270
        self.generation = 1

    def ap(self, name, extra=()):
        p = self.root/'workspace/private'/(name+'.tar.md5')
        payload = lz4_frame_store(name[0].encode()*64)
        p.write_bytes(ap_with_members([('boot.img.lz4', payload), *extra]))
        return lean.pin(p)

    def snapshot(self, *args):
        return dict(snapshot=dict(path=f'/dev/bus/usb/001/{self.generation:03}', birth_time_ns=self.generation),
                    identity='bound')

    def endpoint(self, tool, path, **kwargs):
        self.assertGreater(kwargs['timeout_sec'], 0)
        if self.fail == 'no-return' and path.parent.name == 'restore':
            return transition.WaitResult(None, 1, True)
        if self.fail != 'stale-return' or path.parent.name != 'restore':
            self.generation += 1
        ticket = transition.EndpointTicket(self.snapshot()['snapshot']['path'], 'bound', self.generation, 0, '', '')
        return transition.WaitResult(ticket, 1, False)

    def observe(self, path, port, serial, deadline, stop):
        path.mkdir()
        lean.publish(path/'result.json', dict(status='ABSENT' if self.fail == 'boot' else 'DATA'))

    def command(self, argv, path, name, **kwargs):
        self.assertGreater(kwargs['timeout'], 0)
        if 'before_spawn' in kwargs:
            kwargs['before_spawn']()
        out = ''
        if name == 'odin':
            self.calls.append(path.name)
            if self.fail == path.name:
                raise TimeoutError('uncertain transfer')
            if self.fail == 'expire-after-transfer':
                self.now.return_value = 2_000_000_000
            out = 'Setup Connection Upload Binaries boot.img.lz4 100% Close Connection'
        elif name == 'download':
            self.calls.append('download')
            if self.fail == 'expire-in-download':
                self.now.return_value = 2_000_000_000
        elif name != 'predeparture-odin':
            boot = '00000000-0000-0000-0000-00000000000' + (
                '2' if path.name == 'final' and self.fail != 'same-boot' else '1')
            if name == 'session-properties':
                out = f'boot_id={boot}\ndebug_level=0x4f4c\nbattery_temp_decic={self.temp}'
            elif name[:2] in ('00', '04'):
                selected = 'other' if self.fail == 'target' else 'fixture'
                out = f'List of devices attached\n{selected} device model:SM_S906N device:g0q'
            elif name[:2] in ('01', '05'):
                out = lean.LANE
            elif name[:2] in ('02', '06'):
                out = ('model=SM-S906N\ndevice=g0q\nbootloader=S906NKSS7FYG8\nincremental=S906NKSS7FYG8'
                       f'\nboot_completed=1\nbootanim=stopped\nverified_boot_state=orange\nboot_id={boot}\nkernel_release=test')
            elif name[:2] == '03':
                out = 'root=uid=0 gid=0\nboot='+lean.digest(b'o'*64)
                out += ''.join(f'\n{k}={v}' for k,v in self.support.items())
            else:
                raise AssertionError(name)
        return io.raw.publish_captured_bytes(path, name, stdout=out.encode())

    def trial(self):
        if not self.task_path.exists():
            lean.publish(self.task_path, self.task)
        return lean.run(self.task_path, self.root/lean.SESSION)

    def test_inactive_and_ambiguous_refuse_before_grant(self):
        for text in ('', TABLE+ROW+'\n'+ROW, TABLE+'<!--\n'+ROW+'\n-->',
                     TABLE+ROW.replace(lean.CONTRACT, 'legacy.md')):
            with self.subTest(text=text[:20]), patch.object(lean, 'read_bytes', return_value=text.encode()):
                with self.assertRaises(ValueError):
                    self.trial()
        self.session.assert_not_called()
        self.raw.assert_not_called()

    def test_unexpected_task_effect(self):
        self.task['write'] = 'other'
        with self.assertRaisesRegex(ValueError, 'task fields'):
            self.trial()
        self.raw.assert_not_called()

    def test_expired(self):
        self.now.return_value = 2_000_000_000
        with self.assertRaisesRegex(ValueError, 'expired'):
            self.trial()
        self.raw.assert_not_called()

    def test_scope_mismatch(self):
        self.task['scope'] = 'changed'
        with self.assertRaisesRegex(ValueError, 'scope'):
            self.trial()
        self.raw.assert_not_called()

    def test_wrong_handset(self):
        self.fail = 'target'
        with self.assertRaisesRegex(ValueError, 'target identity'):
            self.trial()
        self.assertEqual(self.calls, [])

    def test_missing_diagnostic(self):
        self.task['acm_serial'] = ''
        with self.assertRaisesRegex(ValueError, 'diagnostic'):
            self.trial()
        self.raw.assert_not_called()

    def test_hot(self):
        self.temp = 450
        with self.assertRaisesRegex(ValueError, 'temperature'):
            self.trial()
        self.assertEqual(self.calls, [])

    def test_unproved_restore(self):
        self.recovery.side_effect = ValueError('no restore')
        with self.assertRaisesRegex(ValueError, 'restore'):
            self.trial()
        self.raw.assert_not_called()

    def test_bad_candidate_hash(self):
        self.task['ap']['sha256'] = '0'*64
        with self.assertRaises(lean.transport.F1TransportError):
            self.trial()
        self.raw.assert_not_called()

    def test_original_boot_hash(self):
        with lean._pin(self.original, 'original') as ap, self.assertRaisesRegex(ValueError, 'digest'):
            lean._check_boot(ap, '0'*64, original=True)

    def test_extra_partition(self):
        self.task['ap'] = self.ap('extra', [('recovery.img.lz4', b'x')])
        with self.assertRaises(lean.transport.F1TransportError):
            self.trial()
        self.raw.assert_not_called()

    def test_concurrent_owner(self):
        with registry.target_session_lease(self.root), self.assertRaises(registry.RegistryError):
            self.trial()
        self.raw.assert_not_called()

    def test_two_runs_one_session(self):
        for _ in range(2):
            result = self.trial()
            self.assertEqual(result['status'], 'ANDROID_CLOSED_HEALTHY')
            self.assertEqual(result['diagnostic'], 'DATA')
        self.assertEqual(self.calls, ['download', 'candidate', 'restore']*2)
        self.assertEqual(self.check.call_count, 4)
        self.assertEqual(self.recovery.call_count, 2)

    def test_swapped_image_same_scope(self):
        self.trial()
        self.task_path = self.task_path.with_name('second.json')
        self.task.update(ap=self.ap('second'), boot_sha256=lean.digest(b's'*64))
        result = self.trial()
        self.assertEqual(result['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertNotIn('target', result)
        self.assertEqual(self.calls, ['download', 'candidate', 'restore']*2)

    def test_failed_boot_recovers(self):
        self.fail = 'boot'
        result = self.trial()
        self.assertEqual(result['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(result['diagnostic'], 'ABSENT')
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_uncertain_candidate_no_retry(self):
        self.fail = 'candidate'
        result = self.trial()
        self.assertEqual(result['candidate'], 'UNCERTAIN')
        self.assertEqual(result['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_uncertain_restore_blocks_next_trial(self):
        self.fail = 'restore'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        with self.assertRaises(registry.RegistryError):
            self.trial()
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_missing_download(self):
        self.fail = 'no-return'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.calls, ['download', 'candidate'])

    def test_download_identity_mismatch(self):
        io.download_identity.side_effect = ValueError('wrong endpoint')
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.calls, ['download'])

    def test_same_endpoint(self):
        self.fail = 'stale-return'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.calls, ['download', 'candidate'])

    def test_same_boot(self):
        self.fail = 'same-boot'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertTrue((self.root/registry.F1_OWNER).exists())

    def test_expiry_before_candidate(self):
        self.fail = 'expire-in-download'
        self.assertEqual(self.trial()['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(self.calls, ['download', 'restore'])

    def test_withdrawn_at_launch(self):
        publish = lean.publish
        def withdraw(path, value):
            saved = publish(path, value)
            if path.name == 'intent.json' and path.parent.name == 'candidate':
                self.session.side_effect = FileNotFoundError()
            return saved

        with patch.object(lean, 'publish', side_effect=withdraw):
            self.assertEqual(self.trial()['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(self.calls, ['download', 'restore'])

    def test_expiry_preserves_recovery(self):
        self.fail = 'expire-after-transfer'
        self.assertEqual(self.trial()['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_unattended_image_binding(self):
        self.session.return_value['attendance'] = 'unattended'
        with self.assertRaisesRegex(ValueError, 'automatic return'):
            self.trial()
        self.raw.assert_not_called()
        self.session.return_value['attendance'] = 'attended'
        self.trial()
        evidence = next((self.root/lean.RUNS).glob('*/result.json'))
        self.session.return_value.update(attendance='unattended', hands_off=[str(evidence)])
        self.assertEqual(self.trial()['status'], 'ANDROID_CLOSED_HEALTHY')
        self.task_path = self.task_path.with_name('swap.json')
        self.task['ap'] = self.ap('swapped')
        with self.assertRaisesRegex(ValueError, 'automatic return'):
            self.trial()
