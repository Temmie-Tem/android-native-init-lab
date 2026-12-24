"""Host-only lean runner tests. No grant file, connected process or live registry."""
from contextlib import nullcontext
import json
import errno
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/'workspace/public/src/scripts/revalidation'
HOST_PATHS = [str(SCRIPTS), str(ROOT/'tests'), str(ROOT/'workspace/public/src')]
with patch.object(sys, 'path', [*HOST_PATHS, *sys.path]):
    from build_s22plus_direct_p3_boot import lz4_frame_store
    from test_s22plus_boot_verify import ap_with_members
    import s22plus_lean as lean
    import s22plus_lean_station as bv
    import s22plus_mainline_access_v1 as access

io = lean.target
download_identity = io.download_identity
registry = lean.registry
capture_transfer = lean.lean_boot.capture_transfer
restore_streams = lean.lean_boot.restore_streams
wait_download = lean._wait_download
acquire_command = io.raw.acquire_command
read_grant = lean._grant
TABLE = ('\n## Binding Target Registry\n\n| Target | Current state | Binding target contract | Live process |\n'
         '| --- | --- | --- | --- |\n')
ROW = ('| Samsung Galaxy S22+ FYG8 (`SM-S906N` / `g0q` / `S906NKSS7FYG8`) | [GOAL.md](GOAL.md) '
       '| [S22+ lean contract](docs/operations/S22PLUS_LEAN_CONTRACT.md) '
       '| [Lean runner](workspace/public/src/scripts/revalidation/s22plus_lean.py) |')


class ProcessDeath(BaseException):
    pass


class LeanTests(unittest.TestCase):
    def fake(self, module, name, *args, **kwargs):
        return self.enterContext(patch.object(module, name, *args, **kwargs))

    def setUp(self):
        # Station fixtures also import helpers during the test, after module discovery.
        self.fake(sys, 'path', [*HOST_PATHS, *sys.path])
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT/'workspace/private/scratch')))
        private = self.root/'workspace/private'
        private.mkdir(parents=True)
        self.fake(lean, 'ROOT', self.root)
        self.fake(lean, 'USB_ROOT', private)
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
                         acm_serial='fixture', return_seconds=120, min_battery_pct=30, recovery_evidence=lean.pin(tool))
        self.session = self.fake(lean, '_grant', return_value=dict(device=io.TARGET, target=device,
            scope='ram', attendance='attended', end_unix=2_000_000_000))
        self.now = self.fake(lean.time, 'time', return_value=1_900_000_000)
        self.recovery = self.fake(lean.tasks, 'validate_recovery')
        self.fake(io.lane, 'capture_binding', return_value={'port':lean.LANE})
        self.fake(io.lane, 'revalidate_binding')
        self.fake(io, 'usb_snapshot', side_effect=self.snapshot)
        self.fake(io, 'wait_departure')
        self.fake(lean, 'SETTLE', lean.NS//2)
        self.download = self.fake(lean, '_wait_download', side_effect=self.endpoint)
        self.fake(lean.lean_boot, 'bound_node', side_effect=lambda *a: nullcontext(1))
        self.home = self.fake(lean, '_android_present', return_value=True)
        self.fake(io, 'download_identity', return_value='bound')
        self.fake(io.MainlineReturnAndroid, 'wait_ready')
        self.fake(lean.lean_boot, 'restore_streams', side_effect=lambda folder: nullcontext(None))
        self.fake(lean.lean_boot, 'capture_transfer', side_effect=lambda argv, folder, **kw:
                  self.raw(argv, folder, 'odin', timeout=kw['timeout'], stdout_maximum=kw['maximum'],
                           stderr_maximum=kw['maximum'], before_spawn=kw['before_spawn']))
        self.fake(lean, 'load_acm', return_value=SimpleNamespace(diagnostic=self.observe))
        self.raw = self.fake(io.raw, 'acquire_command', side_effect=self.command)
        self.calls = []
        self.fail = None
        self.other = ''
        self.tools = []
        self.temp = 270
        self.generation = 1

    def ap(self, name, extra=()):
        p = self.root/'workspace/private'/name/'AP.tar.md5'
        p.parent.mkdir()
        payload = lz4_frame_store(name[0].encode()*64)
        p.write_bytes(ap_with_members([('boot.img.lz4', payload), *extra]))
        return lean.pin(p)

    def snapshot(self, *args):
        return dict(snapshot=dict(path=f'/dev/bus/usb/001/{self.generation:03}', birth_time_ns=self.generation, st_ino=self.generation),
                    identity='bound')

    def endpoint(self, deadline, guard, previous):
        if self.fail == 'no-return' and previous['snapshot']['birth_time_ns'] > 1:
            raise TimeoutError
        if self.fail != 'stale-return' or self.generation == 1:
            self.generation += 1

    def observe(self, path, port, serial, deadline, stop):
        path.mkdir()
        lean.publish(path/'result.json', dict(status='ABSENT' if self.fail == 'boot' else 'DATA'))

    def command(self, argv, path, name, **kwargs):
        if name == 'download':
            argv = argv[-5:]
        if name == 'odin':
            self.assertIn('/usr/bin/bwrap', argv)
            argv = argv[-6:]
        self.tools.append(argv)
        self.assertGreater(kwargs['timeout'], 0)
        if 'before_spawn' in kwargs:
            kwargs['before_spawn']()
        out = ''
        if name == 'census':
            if path.name != 'd0':
                out = argv[argv.index('--dev-bind')+2]+'\n'
        elif name == 'odin':
            if self.fail == 'setup-'+path.name:
                return io.raw.publish_captured_bytes(path, name, stdout=b'', returncode=125)
            self.calls.append(path.name)
            if self.fail == 'dead-'+path.name:
                raise ProcessDeath
            if self.fail == 'parse-'+path.name:
                out = lean.lean_boot.MARKER+b'Reboot into normal mode\nFail parse '+argv[argv.index('-a')+1].encode()+b'\n'
                return io.raw.publish_captured_bytes(path, name, stdout=out, returncode=1)
            if self.fail == 'truncated' and path.name == 'restore':
                return io.raw.publish_captured_bytes(path, name, stdout=b'Fail parse', returncode=1)
            if self.fail == path.name:
                raise TimeoutError('uncertain transfer')
            if self.fail == 'expire-after-transfer':
                self.now.return_value = 2_000_000_000
            self.assertEqual(argv[4:], ['-d', self.snapshot()['snapshot']['path']])
            device = 'wrong' if self.fail == 'wrong-path' and path.name == 'candidate' else argv[5]
            out = (lean.lean_boot.MARKER.decode()+f'Reboot into normal mode\nCheck file : {argv[3]}\n{device}\n'
                   'Setup Connection Upload Binaries boot.img.lz4 100% Close Connection')
        elif name == 'download':
            self.calls.append('download')
            self.home.return_value = False
            if self.fail == 'dead-download':
                raise ProcessDeath
            if self.fail == 'expire-in-download':
                self.now.return_value = 2_000_000_000
        elif name != 'predeparture-odin':
            if path.name == 'final':
                self.home.return_value = True
            boot = '00000000-0000-0000-0000-00000000000' + (
                '2' if path.name == 'final' and self.fail != 'same-boot' else '1')
            if name == 'battery':
                self.home.return_value = True
                out = boot+'\n'+('12' if self.fail == 'low' else '80')
            elif name == 'session-properties':
                out = f'boot_id={boot}\ndebug_level=0x4f4c\nbattery_temp_decic={self.temp}'
            elif name[:2] in ('00', '04'):
                selected = 'other' if self.fail == 'target' else 'fixture'
                out = f'List of devices attached\n{self.other}{selected} device usb:2-1.3 model:SM_S906N device:g0q'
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

    def trial(self, *, present=False):
        if not self.task_path.exists():
            lean.publish(self.task_path, self.task)
        return lean.run(self.task_path, self.root/lean.SESSION, present=present)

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

    def test_grant_rejects_ignored_revocation(self):
        # Read a simulated object only. Never issue a grant.
        path = self.root/lean.SESSION
        path.touch(mode=0o600)
        with patch.object(lean, 'read', return_value=dict(self.session.return_value, revoked=True)):
            with self.assertRaisesRegex(ValueError, 'session fields'):
                read_grant(path)

    def storage_pair(self):
        # server6-short compiled limits. No real session or storage is opened.
        self.task['storage'] = dict(scope='trial home', blocks=1048576, flushes=16384)
        grant = self.session.return_value
        grant['storage'] = dict(self.task['storage'], end_unix=1_900_010_000, away=False)
        return grant

    def test_storage_explicit_pair_and_recorded_counts(self):
        grant = self.storage_pair()
        path = self.root/lean.SESSION
        path.touch(mode=0o600)
        with patch.object(lean, 'read', return_value=grant):
            self.assertEqual(read_grant(path), grant)
        # Runs 25, 29 and 31. Replay counts as lower-bound requests, not new caps.
        for blocks, flushes in ((22, 10), (113424, 18), (38603, 24), (1048576, 16384)):
            self.task['storage'].update(blocks=blocks, flushes=flushes)
            self.assertEqual(lean._authorize(self.task, grant), 'attended')
        for t, g in ((self.task, {k:v for k,v in grant.items() if k != 'storage'}),
                     ({k:v for k,v in self.task.items() if k != 'storage'}, grant)):
            with self.assertRaisesRegex(ValueError, 'check=storage_.* value=missing limit='):
                lean._authorize(t, g)

    def test_storage_refusals_before_contact(self):
        grant = self.storage_pair()
        for obj, changes in ((grant, [None, {}, dict(extra=True), dict(scope=' '), dict(away=1),
                                     dict(blocks=False), dict(flushes=-1), dict(end_unix=True),
                                     dict(end_unix=grant['end_unix']+1), dict(end_unix=int(self.now()))]),
                             (self.task, [None, {}, dict(scope='other'), dict(away=True), dict(blocks=True),
                                          dict(blocks=1048577), dict(flushes=16385), dict(flushes=0),
                                          dict(blocks=1.0), dict(flushes='10')])):
            for change in changes:
                value = dict(obj['storage'], **change) if change else change
                with self.subTest(change=change), patch.dict(obj, storage=value):
                    with self.assertRaisesRegex(ValueError, 'check=storage_.* value=.* limit='):
                        lean._authorize(self.task, grant)
        grant['storage']['end_unix'] = int(self.now())+1
        with self.assertRaisesRegex(ValueError, 'recovery time'):
            self.trial()
        self.assertFalse(self.calls)

    def test_storage_away_narrows_existing_attendance(self):
        grant = self.storage_pair()
        grant['attendance'] = 'mixed'
        self.assertEqual(lean._authorize(self.task, grant, True), 'attended')
        with self.assertRaisesRegex(ValueError, 'check=storage_away value=False limit=true'):
            lean._authorize(self.task, grant, 1)
        grant['storage']['away'] = True
        with self.assertRaisesRegex(ValueError, 'automatic return'):
            lean._authorize(self.task, grant)
        first = self.root/self.trial(present=True)['evidence']
        grant['hands_off'] = [str(first/'result.json')]
        self.assertEqual(lean._authorize(self.task, grant), 'unattended')
        grant['attendance'] = 'unattended'
        grant['storage']['away'] = False
        with self.assertRaisesRegex(ValueError, 'storage_away'):
            lean._authorize(self.task, grant, True)

    def test_storage_change_before_transfer_still_restores(self):
        grant = self.storage_pair()
        publish = lean.publish
        def change(path, value):
            saved = publish(path, value)
            if path.name == 'intent.json' and path.parent.name == 'candidate':
                # False and 0 compare equal as Python values but differ on the wire.
                self.session.return_value = dict(grant, storage=dict(grant['storage'], away=0))
            return saved
        with patch.object(lean, 'publish', side_effect=change):
            self.assertEqual(self.trial()['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(self.calls, ['download', 'restore'])

    def test_image_limited_grant(self):
        self.session.return_value['ap_sha256'] = self.original['sha256']
        with self.assertRaisesRegex(ValueError, 'scope'):
            self.trial()
        self.raw.assert_not_called()

    def test_expiry_during_owner_fsync(self):
        publish = lean.publish
        def expire(path, value):
            result = publish(path, value)
            if path == self.root/registry.F1_OWNER:
                self.now.return_value = 2_000_000_000
            return result
        with patch.object(lean, 'publish', side_effect=expire), self.assertRaisesRegex(ValueError, 'expired'):
            self.trial()
        self.assertFalse(self.calls)
        registry.require_no_f1_owner(self.root)

    def test_expiry_opening_candidate_streams(self):
        # Use the real raw command writer. The child must never be spawned.
        def command(argv, path, name, **kwargs):
            if name == 'odin' and path.name == 'candidate':
                self.now.return_value = 2_000_000_000
                return acquire_command(argv, path, name, **kwargs)
            return self.command(argv, path, name, **kwargs)
        self.raw.side_effect = command
        with patch.object(io.raw.subprocess, 'Popen') as spawn:
            self.assertEqual(self.trial()['candidate'], 'NOT_SENT')
        spawn.assert_not_called()
        self.assertEqual(self.calls, ['download', 'restore'])

    def test_generation_change_after_restore_intent_does_not_consume_send(self):
        def command(argv, path, name, **kwargs):
            if name == 'odin' and path.name == 'restore':
                return acquire_command(argv, path, name, **kwargs)
            return self.command(argv, path, name, **kwargs)
        def change(port, folder):
            snapshot = self.snapshot()
            if folder.name == 'restore' and (folder/'intent.json').exists():
                snapshot['identity'] = 'different-generation'
            return snapshot
        self.raw.side_effect = command
        io.usb_snapshot.side_effect = change
        with patch.object(io.raw.subprocess, 'Popen') as spawn:
            self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        spawn.assert_not_called()
        self.raw.side_effect = self.command
        io.usb_snapshot.side_effect = self.snapshot
        self.assertTrue(lean.recover()['restored'])
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_udev_changing_a_new_node_is_only_waited_out(self):
        seen = {}
        def change(port, folder):
            seen[folder.name] = seen.get(folder.name, 0)+1
            if folder.name in ('candidate', 'restore') and seen[folder.name] <= 2:
                raise io.usbfs.UsbfsIdentityError('usbfs endpoint changed during snapshot')
            return self.snapshot()
        io.usb_snapshot.side_effect = change
        with patch.object(lean, 'SETTLE', 10*lean.NS):
            self.assertEqual(self.trial()['candidate'], 'TRANSFERRED')
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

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

    def test_misnamed_ap_fails_before_download(self):
        src = Path(self.task['ap']['path'])
        self.task['ap']['path'] = str(src.rename(src.with_name('candidate.AP.tar.md5')))
        with self.assertRaisesRegex(ValueError, 'AP name'):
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

    def test_other_run_and_recovery_during_station(self):
        import test_s20plus_lean as peer
        self.station_fixture()
        def soak(*args):
            trial = peer.Trial()
            try:
                trial.setUp(shared=self.root)
                trial.fake(lean.lean_boot, 'capture_transfer', capture_transfer)
                trial.fake(lean.lean_boot, 'restore_streams', restore_streams)
                with self.assertRaises(BlockingIOError), lean.lean_boot.session(self.root, lean.RUNS):
                    raise AssertionError('second S22+ owner')
                with self.assertRaises(registry.RegistryError), registry.target_session_lease(self.root):
                    raise AssertionError('legacy owner')
                trial.failure = 'dead-candidate'
                with self.assertRaises(peer.Death):
                    trial.trial()
                self.assertEqual(peer.lean.recover()['status'], peer.OK)
                self.assertEqual(trial.effects, peer.EFFECTS)
                self.assertTrue((self.root/registry.F1_OWNER).exists())
                self.assertFalse(peer.lean.OWNER.exists())
                return 'HEALTHY_30M'
            finally:
                trial.doCleanups()
        with patch.object(bv.Station, 'collect', side_effect=soak):
            result = self.trial()
        self.assertEqual((result['station'], result['status']), ('HEALTHY_30M', peer.OK))
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])
        with registry.target_session_lease(self.root):
            registry.require_no_f1_owner(self.root)

    def test_wrong_transfer_path_is_uncertain(self):
        self.fail = 'wrong-path'
        self.assertEqual(self.trial()['candidate'], 'UNCERTAIN')
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_two_runs_one_session(self):
        for _ in range(2):
            result = self.trial()
            self.assertEqual(result['status'], 'ANDROID_CLOSED_HEALTHY')
            self.assertEqual(result['diagnostic'], 'DATA')
        self.assertEqual(self.calls, ['download', 'candidate', 'restore']*2)
        self.assertEqual(sum(a[-2:] == ['/odin4', '-l'] for a in self.tools), 6)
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

    def test_unattended_cannot_qualify_itself(self):
        self.trial()
        first = next((self.root/lean.RUNS).glob('*/result.json'))
        self.session.return_value.update(attendance='unattended', hands_off=[str(first)])
        second = self.root/self.trial()['evidence']/'result.json'
        self.session.return_value['hands_off'] = [str(second)]
        with self.assertRaisesRegex(ValueError, 'automatic return'):
            self.trial()
        self.assertEqual(self.calls.count('candidate'), 2)

    def test_full_before_departure(self):
        self.fake(lean.os, 'posix_fallocate', side_effect=OSError(errno.ENOSPC, 'full'))
        with self.assertRaises(OSError):
            self.trial()
        self.assertFalse(self.calls)
        registry.require_no_f1_owner(self.root)

    def test_space_survives_candidate_failure_and_is_released_for_restore(self):
        def command(argv, path, name, **kwargs):
            if name == 'odin':
                reserved = path.parent/lean.RESERVE
                if path.name == 'candidate':
                    self.assertGreater(reserved.stat().st_blocks, 0)
                    raise OSError(errno.ENOSPC, 'full')
                self.assertEqual(reserved.stat().st_size, 24 << 20)
            return self.command(argv, path, name, **kwargs)
        self.raw.side_effect = command
        self.assertEqual(self.trial()['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(self.calls, ['download', 'restore'])

    def test_restore_stream_open_failure_before_intent(self):
        def command(argv, path, name, **kwargs):
            if path.name == 'restore' and name == 'odin':
                (path/'odin.stdout.bin').touch()
                raise OSError(errno.ENOSPC, 'full')
            return self.command(argv, path, name, **kwargs)
        self.raw.side_effect = command
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.raw.side_effect = self.command
        self.assertTrue(lean.recover()['restored'])
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_owner_interrupted_before_reboot_no_flash_of_healthy_android(self):
        publish = lean.publish
        def stop(path, value):
            result = publish(path, value)
            if path == self.root/registry.F1_OWNER:
                raise ProcessDeath
            return result
        with patch.object(lean, 'publish', side_effect=stop), self.assertRaises(ProcessDeath):
            self.trial()
        self.home.return_value = True
        io.wait_departure.side_effect = TimeoutError()
        self.fail = 'same-boot'
        self.assertFalse(lean.recover()['restored'])
        self.assertFalse(self.calls)
        registry.require_no_f1_owner(self.root)

    def test_android_swap_during_owner_publication(self):
        self.home.side_effect = [False]
        with self.assertRaisesRegex(ValueError, 'Android moved'):
            self.trial()
        self.assertFalse(self.calls)
        registry.require_no_f1_owner(self.root)

    def test_expiry_during_delayed_android_departure(self):
        self.fail = 'expire-in-download'
        self.home.side_effect = [True, True, False, True]
        self.assertEqual(self.trial()['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(self.calls, ['download', 'restore'])

    def test_recovery_waits_for_orphan_child_and_full_guest_window(self):
        self.task['return_seconds'] = 3400
        self.fail = 'dead-candidate'
        with self.assertRaises(ProcessDeath):
            self.trial()
        folder = Path(lean.read(self.root/registry.F1_OWNER)['run_dir'])
        with lean._exclusive(folder), self.assertRaises(BlockingIOError):
            lean.recover()
        self.assertTrue((folder/lean.RESERVE).is_file())
        self.assertTrue(lean.recover()['restored'])
        self.assertGreater((self.download.call_args.args[0]-lean.clock())/lean.NS, 3300)
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_late_download_on_bound_port_only(self):
        self.foreign_download()
        dev = self.root/'2-1.3'/'devnum'
        previous = dict(snapshot=dict(path='/dev/bus/usb/002/009', st_ino=123))
        # Old Download is still present, then absent. Another Samsung
        # remains in Download while the target is missing.
        product = dev.with_name('idProduct')
        def tick(_):
            if product.exists():
                if dev.read_text() == '10':
                    (self.root/'2-2'/'idProduct').unlink()
                else:
                    product.unlink()
            else:
                dev.write_text('10')
                product.write_text('685d')
        self.fake(lean, 'USB_ROOT', self.root)
        self.fake(lean.time, 'sleep', side_effect=tick)
        self.fake(lean, 'clock', side_effect=range(1, 20))
        real_stat = os.stat
        def stat(path, **kwargs):
            return SimpleNamespace(st_ino=123) if path == previous['snapshot']['path'] else real_stat(path, **kwargs)
        with patch.object(os, 'stat', side_effect=stat):
            wait_download(12, lambda: None, previous)
        self.assertEqual(dev.read_text(), '10')
        self.assertEqual(lean.time.sleep.call_count, 2)

    def test_peer_inventory_churn_during_health(self):
        def churn(argv, path, name, **kw):
            self.other = 'peer device usb:2-2 model:SM_G986N device:y2q\n' if name.startswith('04') else ''
            return self.command(argv, path, name, **kw)
        self.raw.side_effect = churn
        self.assertEqual(self.trial()['status'], 'ANDROID_CLOSED_HEALTHY')

    def test_wrong_census_never_sends(self):
        def ambiguous(argv, path, name, **kw):
            if name == 'census' and path.name != 'd0':
                return io.raw.publish_captured_bytes(path, name, stdout=b'/dev/bus/usb/002/099\n')
            return self.command(argv, path, name, **kw)
        self.raw.side_effect = ambiguous
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.calls, ['download'])
        self.raw.side_effect = self.command
        self.assertTrue(lean.recover()['restored'])

    def test_setup_failure_uses_pre_download_generation_for_return(self):
        self.fail = 'setup-candidate'
        self.assertEqual(self.trial()['candidate'], 'NOT_SENT')
        self.assertEqual(self.download.call_args.args[2]['snapshot']['birth_time_ns'], 1)
        self.assertEqual(self.calls, ['download', 'restore'])

    def test_truncated_parse_is_not_proof_of_no_transfer(self):
        self.fail = 'truncated'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertFalse(lean.recover()['restored'])
        self.assertEqual(self.calls.count('restore'), 1)

    def test_unattended_requires_exact_image(self):
        self.trial()
        evidence = next((self.root/lean.RUNS).glob('*/result.json'))
        self.session.return_value.update(attendance='unattended', hands_off=[str(evidence)])
        self.assertEqual(self.trial()['status'], 'ANDROID_CLOSED_HEALTHY')
        self.task_path = self.task_path.with_name('swap.json')
        self.task['ap'] = self.ap('swapped')
        with self.assertRaisesRegex(ValueError, 'automatic return'):
            self.trial()

    def swapped(self):
        self.trial()
        self.session.return_value.update(attendance='mixed',
            hands_off=[str(next((self.root/lean.RUNS).glob('*/result.json')))])
        self.task_path = self.task_path.with_name('swap.json')
        self.task['ap'] = self.ap('swapped')

    def test_new_image_away_needs_a_stated_same_return(self):
        self.swapped()
        for reason in (None, '', '  ', True):
            self.task.pop('unattended', None)
            if reason is not None:
                self.task['unattended'] = reason
            with self.assertRaisesRegex(ValueError, 'automatic return'):
                lean._authorize(self.task, self.session.return_value)
        self.task['unattended'] = 'same guardian, kernel and DTB'
        self.assertEqual(lean._authorize(self.task, self.session.return_value), 'unattended')
        self.session.return_value['hands_off'] = []
        with self.assertRaisesRegex(ValueError, 'automatic return'):
            lean._authorize(self.task, self.session.return_value)

    def test_mixed_counts_as_attended_only_on_true(self):
        self.swapped()
        self.assertEqual(lean._authorize(self.task, self.session.return_value, True), 'attended')
        for word in (False, None, 1, 'yes'):
            with self.assertRaisesRegex(ValueError, 'automatic return'):
                lean._authorize(self.task, self.session.return_value, word)

    def test_mixed_crash_and_recovery_keep_away_stop(self):
        grant = self.session.return_value
        grant.update(attendance='mixed')
        first = self.root/self.trial(present=True)['evidence']
        grant['hands_off'] = [str(first/'result.json')]
        self.fail = 'dead-candidate'
        with self.assertRaises(ProcessDeath):
            self.trial(present=1)
        folder = Path(lean.read(self.root/registry.F1_OWNER)['run_dir'])
        self.assertFalse((folder/'result.json').exists())
        recovered = lean.recover()
        self.assertTrue(recovered['restored'])
        self.fail = None
        grant['end_unix'] += 3600
        with self.assertRaisesRegex(ValueError, 'operator check'):
            self.trial()
        self.assertEqual(self.calls, ['download', 'candidate', 'restore']*2)
        self.assertEqual(lean.read(first/'download.json')['attendance'], 'attended')
        self.assertEqual(lean.read(folder/'download.json')['attendance'], 'unattended')
        self.assertEqual(recovered['attendance'], 'unattended')
        self.assertEqual(self.trial(present=True)['attendance'], 'attended')
        grant['checked_runs'] = [first.name]
        with self.assertRaisesRegex(ValueError, 'operator check'):
            self.trial()
        grant['checked_runs'] = [folder.name]
        self.assertEqual(self.trial()['attendance'], 'unattended')

    def test_stop_checked_inside_lease_even_for_old_result_mtime(self):
        first = self.root/self.trial()['evidence']
        self.session.return_value.update(attendance='mixed', hands_off=[str(first/'result.json')])
        lease = lean.lean_boot.session
        def intervening_run(root, runs):
            folder = root/lean.RUNS/'intervening'
            folder.mkdir()
            result = folder/'result.json'
            lean.publish(result, dict(attendance='unattended', status='RECOVERY_FAILED'))
            os.utime(result, (1, 1))
            return lease(root, runs)
        # A newer file stands in for the session timestamp. No grant is written.
        with patch.object(lean, 'SESSION', self.task_path), patch.object(
                lean.lean_boot, 'session', side_effect=intervening_run):
            with self.assertRaisesRegex(ValueError, 'operator check'):
                self.trial()
        self.assertEqual(self.calls.count('download'), 1)

    def test_only_explicit_mixed_grant_extends_image_coverage(self):
        self.swapped()
        self.task['unattended'] = 'same guardian'
        grant = self.session.return_value
        grant['attendance'] = 'unattended'
        with self.assertRaisesRegex(ValueError, 'automatic return'):
            lean._authorize(self.task, grant, True)
        grant.update(attendance='mixed', hands_off={grant['hands_off'][0]: False})
        with self.assertRaises(ValueError):
            lean._authorize(self.task, grant)

    def test_one_failure_away_stops_the_rest(self):
        self.swapped()
        self.task['unattended'] = 'same return'
        folder = self.root/lean.RUNS/'away'
        folder.mkdir()
        result = folder/'result.json'
        result.write_text(json.dumps(dict(attendance='unattended', status='RECOVERY_FAILED')))
        with self.assertRaisesRegex(ValueError, 'operator check'):
            lean._authorize(self.task, self.session.return_value)
        self.assertEqual(lean._authorize(self.task, self.session.return_value, True), 'attended')
        result.write_text(json.dumps(dict(attendance='unattended', status='ANDROID_CLOSED_HEALTHY')))
        self.assertEqual(lean._authorize(self.task, self.session.return_value), 'unattended')
        (folder/'recover-1').mkdir()
        with self.assertRaisesRegex(ValueError, 'operator check'):
            lean._authorize(self.task, self.session.return_value)

    def test_insufficient_battery(self):
        self.fail = 'low'
        with self.assertRaisesRegex(ValueError, 'battery recovery'):
            self.trial()
        self.assertEqual(self.calls, [])

    def test_insufficient_time(self):
        self.session.return_value['end_unix'] = int(self.now.return_value)+600
        with self.assertRaisesRegex(ValueError, 'recovery time'):
            self.trial()
        self.assertEqual(self.calls, [])

    def test_s20_android_never_selected(self):
        self.other = 'second device usb:2-2 model:SM_G986N device:y2q\n'
        self.assertEqual(self.trial()['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertEqual({a[2] for a in self.tools if a[1] == '-s'}, {'fixture'})
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_s20_cannot_be_named_in_grant(self):
        self.other = 'second device usb:2-2 model:SM_G986N device:y2q\n'
        self.task['target']['serial'] = 'second'
        with self.assertRaisesRegex(ValueError, 'target identity'):
            self.trial()
        self.assertFalse(any('-s' in a for a in self.tools))

    def foreign_download(self):
        # Same vendor, product and bus, but the only ticket belongs to the other port.
        for node, number in [('2-1.3', 9), ('2-2', 2)]:
            path = self.root/node
            path.mkdir()
            for name, value in dict(busnum='2', devnum=str(number), idVendor='04e8', idProduct='685d',
                                    product='SAMSUNG USB', manufacturer='Samsung').items():
                (path/name).write_text(value)
        io.download_identity.side_effect = lambda dev: download_identity(dev, usb_root=self.root)
        io.usb_snapshot.side_effect = lambda *args: dict(self.snapshot(), snapshot=dict(
            self.snapshot()['snapshot'], path='/dev/bus/usb/002/002'))

    def test_s20_download_during_departure_and_recovery(self):
        self.foreign_download()
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        with self.assertRaisesRegex(ValueError, 'lane identity'):
            lean.recover()
        self.assertFalse(any('--reboot' in a for a in self.tools))
        self.assertEqual(self.calls, ['download'])

    def test_swapped_download_profiles_even_when_alone(self):
        self.foreign_download()
        (self.root/'2-1.3/product').write_text('SM8250')
        (self.root/'2-2/idProduct').unlink()
        io.usb_snapshot.side_effect = lambda *args: dict(self.snapshot(), snapshot=dict(
            self.snapshot()['snapshot'], path='/dev/bus/usb/002/009'))
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.calls, ['download'])

    def test_recover_no_owner(self):
        with self.assertRaises(FileNotFoundError):
            lean.recover()
        self.raw.assert_not_called()

    def test_recover_dead_candidate_without_grant_or_candidate_files(self):
        self.fail = 'dead-candidate'
        with self.assertRaises(ProcessDeath):
            self.trial()
        self.session.side_effect = AssertionError('must never open grant')
        Path(self.task['ap']['path']).unlink()
        self.task_path.unlink()
        self.assertTrue(lean.recover()['restored'])
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])
        with self.assertRaises(FileNotFoundError):
            lean.recover()

    def test_recover_dead_departure_only_original(self):
        self.fail = 'dead-download'
        with self.assertRaises(ProcessDeath):
            self.trial()
        self.assertTrue(lean.recover()['restored'])
        self.assertEqual(self.calls, ['download', 'restore'])
        self.assertEqual([a[a.index('-a')+1] for a in self.tools if '-a' in a], [self.original['path']])

    def test_recover_lost_after_restore_intent_never_resends(self):
        self.fail = 'dead-restore'
        with self.assertRaises(ProcessDeath):
            self.trial()
        self.fail = 'same-boot'
        with self.assertRaisesRegex(ValueError, 'unchanged Android'):
            lean.recover()
        self.assertTrue((self.root/registry.F1_OWNER).exists())
        self.fail = None
        self.assertFalse(lean.recover()['restored'])
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_recover_after_health_error_only_rechecks_health(self):
        self.fail = 'same-boot'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.fail = None
        self.assertFalse(lean.recover()['restored'])
        self.assertEqual(self.calls.count('restore'), 1)

    def test_recover_after_proved_local_setup_rejection(self):
        self.fail = 'setup-restore'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.fail = None
        self.assertTrue(lean.recover()['restored'])
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_recover_cannot_replay_its_own_uncertain_restore(self):
        self.fail = 'no-return'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.fail = 'dead-restore'
        with self.assertRaises(ProcessDeath):
            lean.recover()
        self.assertFalse(lean.recover()['restored'])
        self.assertEqual(self.calls.count('restore'), 1)

    def test_recover_changed_owner(self):
        self.fail = 'no-return'
        self.trial()
        owner = self.root/registry.F1_OWNER
        record = lean.read(owner)
        owner.unlink()
        lean.publish(owner, dict(record, binding_sha256='0'*64))
        with self.assertRaises(registry.RegistryError):
            lean.recover()
        self.assertNotIn('restore', self.calls)

    def test_recover_rechecks_original(self):
        self.fail = 'no-return'
        self.trial()
        Path(self.original['path']).write_bytes(b'changed')
        with self.assertRaises(lean.transport.F1TransportError):
            lean.recover()
        self.assertNotIn('restore', self.calls)

    def station_fixture(self, seconds=1800, study=None):
        # Use the d610de6877 synthetic adapter and real raw address/route decoders.
        from test_s22plus_lan_observation import Adapter
        fixture = Adapter()
        fixture.setUp()
        link = dict(plan=fixture.plan, station=fixture.route['dst'], mac=fixture.mac)
        here = self.task_path.parent
        item = self.task['recovery_evidence']
        study = study or {1800: 'charge-stop', 43200: 'BV2-12H', 259200: 'BV2-72H'}[seconds]
        value = dict(study=study, variant='BV21', duration=seconds, ap=self.task['ap'],
                     boot=dict(sha256=self.task['boot_sha256']), port=47649, control_port=48479,
                     acm=True, network=dict(serial=self.task['acm_serial']),
                     lan_identity=lean.publish(here/'link.json', link), lan_plan=fixture.plan,
                     binding=item, credentials={}, wifi_key=item)
        self.task.update(station=lean.publish(here/'delivery.json', value), return_seconds=seconds+1600)
        self.index = self.fake(bv.station.socket, 'if_nametoindex', return_value=fixture.row['ifindex'])
        self.fake(access, 'host_command', side_effect=fixture.capture)
        self.fake(bv.station, 'tls_context')
        # Station resolves these before calling pin. A clean CI host need
        # not have NetworkManager. Leave all delivery paths untouched.
        tools = {'/usr/bin/nmcli', '/usr/sbin/ip'}
        self.fake(bv, 'Path', side_effect=lambda p: Path(item['path'] if p in tools else p))
        self.fake(bv, 'pin', return_value=item)
        return fixture

    def test_station_bound_lan_and_independent_acm(self):
        fixture = self.station_fixture()
        def collect(adapter, request, value, folder, guard, bound, *, window):
            guard()
            self.assertEqual(value['lan_plan']['ifindex'], fixture.row['ifindex'])
            self.assertNotEqual(value['lan_plan']['ifindex'], fixture.plan['ifindex'])
            self.assertEqual(window['duration'], 1800)
            self.assertLess(bound['end_ns'], window['end_ns'])
            self.assertEqual(request, {})
            return dict(report=dict(verdict='HEALTHY_30M'))
        with patch.object(bv.station, 'collect_bound', side_effect=collect) as called:
            result = self.trial()
        called.assert_called_once()
        self.assertEqual((result['diagnostic'], result['station']), ('DATA', 'HEALTHY_30M'))

    def armed_trial(self, delay, *, missing=False):
        self.station_fixture(study=bv.station.ARMED_STUDY)
        # Only the command paths are fake pins. Use the real restore receipt.
        bv.pin.side_effect = lambda p, **kw: lean.pin(p, **kw) if p.is_relative_to(self.root) else self.original
        at = lean.clock()
        def pending(adapter, request, value, folder, guard, bound, *, window):
            if missing:
                raise FileNotFoundError('no signed finish')
            (folder/'station').mkdir()
            note = lean.publish(folder/'station/shutdown.json', dict(at=at))
            return dict(report=dict(verdict='AWAITING_DOWNLOAD', shutdown=dict(
                shutdown=note, received_ns=at, download_before_ns=at+12*lean.NS)))
        def snapshot(*args):
            return dict(self.snapshot(), boottime_ns=at+delay)
        with patch.object(io, 'usb_snapshot', side_effect=snapshot), \
                patch.object(bv.station, 'collect_bound', side_effect=pending):
            result = self.trial()
        saved = lean.read(self.root/result['evidence']/'result.json')
        self.assertEqual(saved['station'], result['station'])
        return saved

    def test_armed_finish_requires_verified_direct_return(self):
        saved = self.armed_trial(6*lean.NS)
        self.assertEqual(saved['station'], 'HEALTHY_30M')
        proof = saved['armed_finish']
        self.assertEqual(lean.read(lean.verify(proof['restore_intent']))['boottime_ns'], proof['download_ns'])
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_armed_plain_reset_is_not_success_even_with_fast_download(self):
        saved = self.armed_trial(6*lean.NS, missing=True)
        self.assertEqual((saved['status'], saved['station']), ('ANDROID_CLOSED_HEALTHY', 'NO_PROOF'))
        self.assertNotIn('armed_finish', saved)

    def test_armed_late_return_preserves_recovery(self):
        saved = self.armed_trial(12*lean.NS)
        self.assertEqual((saved['status'], saved['station']), ('ANDROID_CLOSED_HEALTHY', 'NO_PROOF'))
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_armed_noncausal_return_is_not_success(self):
        self.assertEqual(self.armed_trial(0)['station'], 'NO_PROOF')

    def test_armed_stale_generation_is_not_success(self):
        self.fail = 'stale-return'
        self.assertEqual(self.armed_trial(5*lean.NS)['station'], 'NO_PROOF')
        self.assertNotIn('restore', self.calls)

    def test_armed_failed_health_is_not_success(self):
        self.fail = 'same-boot'
        saved = self.armed_trial(6*lean.NS)
        self.assertEqual((saved['station'], saved['status']), ('NO_PROOF', 'RECOVERY_FAILED'))

    def test_repeat_uses_closed_task_data_without_old_authority(self):
        self.station_fixture()
        folder = self.task_path.parent/'old'
        folder.mkdir()
        image = dict(ap=self.task['ap'], qualification=self.task['station'])
        old = dict(target=self.task['target'], N=image, recovery_evidence=self.task['recovery_evidence'],
                   operations=['mainline-ram'], seconds=5100, operation_budget=1, recovery_mode='attended')
        closed = lean.publish(folder/'closed.json', dict(task=lean.publish(folder/'task.json', old),
            terminal_state='ANDROID_CLOSED_HEALTHY', grant='consumed'))
        repeat = dict(repeat_from=dict(path=str((folder/'closed.json').relative_to(self.root)),
                                      sha256=closed['sha256']),
                      ap_sha256=image['ap']['sha256'], delivery_sha256=image['qualification']['sha256'],
                      **{k:self.task[k] for k in ('scope','min_battery_pct','return_seconds','boot_sha256')})
        lean.publish(self.task_path, repeat)
        self.assertEqual(lean.load_task(self.task_path), self.task)
        lean.publish(folder/'repeat.json', dict(repeat, unattended='same guardian'))
        self.assertEqual(lean.load_task(folder/'repeat.json'), dict(self.task, unattended='same guardian'))
        for key in ('boot_sha256', 'ap_sha256', 'delivery_sha256'):
            path = folder/key
            lean.publish(path, dict(repeat, **{key:'0'*64}))
            with self.assertRaisesRegex(ValueError, 'wrong retained'):
                lean.load_task(path)
        self.session.assert_not_called()
        self.raw.assert_not_called()

    def test_lan_loss_during_soak_preserves_restore(self):
        self.station_fixture(43200)
        def disconnect(adapter, request, value, folder, guard, bound, *, window):
            self.index.side_effect = OSError()
            guard()
        with patch.object(bv.station, 'collect_bound', side_effect=disconnect) as called:
            result = self.trial()
        called.assert_called_once()
        self.assertEqual((result['station'], result['status']), ('NO_PROOF', 'ANDROID_CLOSED_HEALTHY'))
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def storage_verdict(self, change, verdict='THERMAL_STOP'):
        grant = self.storage_pair()
        self.station_fixture()
        def finish(*args, **kwargs):
            if change == 'expired':
                self.now.return_value = grant['storage']['end_unix']
            elif change == 'withdrawn':
                self.session.return_value = {k: v for k, v in grant.items() if k != 'storage'}
            else:
                self.session.return_value = dict(grant, storage=None)
            return dict(report=dict(verdict=verdict))
        with patch.object(bv.station, 'collect_bound', side_effect=finish):
            result = self.trial()
        if verdict == 'THERMAL_STOP':
            self.assertTrue(result['station'] == 'THERMAL_STOP', result)
            self.assertEqual(result['status'], 'RECOVERY_FAILED')
            self.assertEqual(self.calls, ['download', 'candidate'])
            self.assertTrue((self.root/registry.F1_OWNER).exists())
        return result

    def test_thermal_stop_survives_storage_expiry(self):
        self.storage_verdict('expired')

    def test_thermal_stop_survives_storage_withdrawal(self):
        self.storage_verdict('withdrawn')

    def test_thermal_stop_survives_malformed_storage(self):
        self.storage_verdict('malformed')

    def test_healthy_station_still_rechecks_storage(self):
        result = self.storage_verdict('withdrawn', 'HEALTHY_30M')
        self.assertEqual((result['station'], result['status']), ('NO_PROOF', 'ANDROID_CLOSED_HEALTHY'))
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_thermal_stop_holds_automatic_restore_until_safe(self):
        self.station_fixture()
        with patch.object(bv.Station, 'collect', return_value='THERMAL_STOP'):
            self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.calls, ['download', 'candidate'])
        self.assertTrue(lean.recover()['restored'])

    def test_bv2_refused_reentry_reserve(self):
        self.station_fixture()
        self.task['return_seconds'] = 1800 + bv.RETURN_MARGIN - 1
        with self.assertRaisesRegex(ValueError, 'duration'):
            self.trial()
        self.raw.assert_not_called()

    def test_grant_removal_ends_observation_without_network_retry(self):
        with patch.object(sys, 'path', [str(SCRIPTS), *sys.path]):
            import s22plus_soak12h_owner_v1 as soak
        self.station_fixture()
        def observe(adapter, request, value, folder, guard, bound, *, window):
            obs = soak.Observer(folder, bytes(32), guard, [], bytes(16))
            self.session.side_effect = FileNotFoundError()
            soak.probe.observe_slot(obs, 0)
        with patch.object(bv.station, 'collect_bound', side_effect=observe), \
                patch.object(soak.socket, 'socket') as sock, patch.object(soak.Observer, 'wait_until') as wait:
            result = self.trial()
        wait.assert_not_called()
        sock.assert_called_once()
        sock.return_value.__enter__.return_value.sendall.assert_not_called()
        saved = lean.read(self.root/result['evidence']/'result.json')
        self.assertEqual((saved['station'], saved['station_error']), ('NO_PROOF', 'SessionError'))
        self.assertEqual(result['status'], 'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(self.calls, ['download', 'candidate', 'restore'])

    def test_withdrawal_during_service_connect_stops_permit(self):
        from unittest.mock import MagicMock
        with patch.object(sys, 'path', [str(SCRIPTS), *sys.path]):
            import s22plus_soak12h_owner_v1 as soak
        stream = MagicMock()
        def withdrawn(*args):
            self.session.side_effect = ValueError('revoked')
        stream.connect.side_effect = withdrawn
        self.fake(soak.socket, 'if_nametoindex', return_value=7)
        obs = soak.Observer(self.task_path.parent, bytes(32), self.session,
                            [('fixture',7,'local','remote')], bytes(16))
        with patch.object(soak.socket, 'socket') as sock, self.assertRaisesRegex(ValueError, 'revoked'):
            sock.return_value.__enter__.return_value = stream
            obs.exchange('A', 0)
        stream.sendall.assert_not_called()

    def test_bv21_replay_with_panel_startup_and_authenticated_shutdown(self):
        # Use the actual A extension, per-boot key derivation, 336-byte
        # rows, slot decoder and shutdown MAC for both finish formats.
        import base64
        import hmac
        import uuid
        with patch.object(sys, 'path', [str(SCRIPTS), *sys.path]):
            import s22plus_soak12h_owner_v1 as soak
            import bv21
            import test_s22plus_base_v2_registration as samples
            from test_s22plus_dsi0_panel_off import frame
        self.enterContext(patch.dict(sys.modules, probe=soak.probe, bv21=bv21))
        key = bytes(range(32))
        boot = str(uuid.UUID(bytes=b'B'*16))
        session = hmac.digest(key, b'SK02'+b'B'*16, 'sha256')
        policies = (b'0:0 1 2 3:schedutil\n', b'4:4 5 6:schedutil\n', b'7:7:schedutil\n')
        for study in ('BV2-30M', 'charge-stop', bv.station.ARMED_STUDY):
            folder = self.task_path.parent/study
            folder.mkdir()
            (folder/'key').write_bytes(key)
            value = dict(variant='BV21', study=study, duration=1800, wifi_key=lean.pin(folder/'key'))
            window = dict(study=study, duration=1800, from_ns=0, end_ns=3000*lean.NS)
            bound = dict(window, end_ns=240*lean.NS)
            def record(name, **data):
                return lean.publish(folder/(name+'.json'), data)
            trace = dict(boot=boot, send_accepted=True, virtual=False, events=[dict(ms=50000)]*27,
                         consumed=record('consumed', boot=boot, owner=bound, at=1),
                         finished=record('finished', at=1), packet_received=record('received', source='fixture'))
            route = b'BV2ROUTE'+boot.encode()+b'x'*12+(50000).to_bytes(8, 'big')
            record('route-consumed', raw=(route+hmac.digest(key,route,'sha256')).hex(),
                   boot=boot, owner=bound, virtual=False, at=0, source='fixture')
            original = samples.sample
            def sample(n):
                if study != bv.station.ARMED_STUDY:
                    return original(n)
                fields = list(bv21.battery.ROW.unpack(original(n)))
                fields[soak.probe.FIELDS.index('kicks')] = max(0, 6*(n-1)-1)
                return bv21.battery.ROW.pack(*fields)
            with patch.object(samples, 'KEY', session), patch.object(samples, 'sample', sample):
                events = samples.trace(1800)
            body = soak.probe.HEADER.pack(b'BV21', b'B'*16, 0, 0, 0)
            body += b''.join(s.ljust(32,b'\0') for s in policies)+frame()
            body += hmac.digest(session, events[0]['token'].encode()+body, 'sha256')
            raw = f'HTTP/1.0 200 OK\r\nContent-Length: {len(body)}\r\n\r\n'.encode()+body
            events[1]['raw'] = base64.b64encode(raw).decode()
            path = folder/'trace.jsonl'
            path.write_bytes(b''.join(lean.canonical(event) for event in events))
            end = events[-1]['ns']+(4*lean.NS if study==bv.station.ARMED_STUDY else 2)
            intent = record('soak-intent', station=trace, owner=window, at=1)
            result = dict(end=1800, samples=61, counts=dict(A=1,H=31,S=31,U=7,W=0),
                          reset=False, transient=dict(H=0,S=0,U=0))
            record('soak-end', intent=intent, trace=lean.pin(path), result=result, at=end)
            close = b'BV2CLOSE'+route[8:]+(1865000).to_bytes(8,'big')+(366).to_bytes(4,'big')
            if study==bv.station.ARMED_STUDY:
                def sign(data):
                    return data+hmac.digest(key, data, 'sha256')
                def armed(feed, kicks=362, stamp=1868500):
                    return sign(b'BV2ARMED'+route[8:]+stamp.to_bytes(8,'big')+
                                kicks.to_bytes(4,'big')+feed.to_bytes(8,'big'))
                def check(raw, at=end-1):
                    record('shutdown', at=at, source='fixture', raw=raw.hex())
                    try:
                        return soak.proof_bound(value,folder,trace,bound,window)['report']
                    finally:
                        (folder/'shutdown.json').unlink()
                good = armed(1865000)
                report = check(good)
                self.assertEqual(report['verdict'], 'AWAITING_DOWNLOAD')
                note = report['shutdown']
                self.assertTrue(note['armed'])
                self.assertFalse(note['disabled'])
                self.assertEqual(note['last_feed_ms'],1865000)
                self.assertEqual(note['download_before_ns'], events[-3]['ns']+15*lean.NS)
                early = events[-1]['ns']+1
                self.assertEqual(check(good, early)['shutdown']['download_before_ns'],early+12*lean.NS)
                for bad in (sign(close), good[:-1], good+b'x', good[:-1]+bytes([good[-1]^1]),
                            sign(good[:44]+b'y'*12+good[56:-32]), armed(1868501), armed(1855000),
                            armed(1864999), armed(1860001,360), armed(1853500,360), armed(1865000,359)):
                    with self.subTest(raw=bad[:8]), self.assertRaises(ValueError):
                        check(bad)
                with self.assertRaises(FileNotFoundError):
                    soak.proof_bound(value,folder,trace,bound,window)
                continue
            record('shutdown', at=end-1, source='fixture', raw=(close+hmac.digest(key,close,'sha256')).hex())
            report = soak.proof_bound(value,folder,trace,bound,window)['report']
            self.assertEqual((report['verdict'], report['samples']), ('HEALTHY_30M', 61))
            self.assertTrue(report['shutdown']['disabled'])
            (folder/'shutdown.json').unlink()
            with self.assertRaises(FileNotFoundError):
                soak.proof_bound(value,folder,trace,bound,window)

    def test_lan_drift_before_departure(self):
        fixture = self.station_fixture()
        capture = access.host_command.side_effect
        def drift(plan, tool, args, folder, label):
            if folder.name == 'preflight':
                fixture.row['ifindex'] += 1
            return capture(plan, tool, args, folder, label)
        access.host_command.side_effect = drift
        with self.assertRaisesRegex(ValueError, 'link drift'):
            self.trial()
        self.assertFalse(self.calls)

    def test_72h_and_return_headroom(self):
        self.station_fixture(72*3600)
        with patch.object(bv.station, 'collect_bound', return_value=dict(report=dict(verdict='HEALTHY_72H'))) as collect:
            self.assertEqual(self.trial()['station'], 'HEALTHY_72H')
        self.assertEqual(collect.call_args.kwargs['window']['duration'], 259200)
        self.task_path = self.task_path.with_name('short.json')
        self.task['return_seconds'] = 72*3600
        with self.assertRaisesRegex(ValueError, 'duration'):
            self.trial()

    def test_station_ap_mismatch(self):
        self.station_fixture()
        self.task.update(ap=self.ap('second'), boot_sha256=lean.digest(b's'*64))
        with self.assertRaisesRegex(ValueError, 'delivery'):
            self.trial()
        self.raw.assert_not_called()

    def test_lean_station_consumes_real_route_once_without_legacy_owner(self):
        import hmac
        import uuid
        from unittest.mock import MagicMock
        from mainline.s22plus_root_handoff_h0 import m4_collect
        with patch.object(sys, 'path', [str(SCRIPTS), *sys.path]):
            import s22plus_soak12h_owner_v1 as soak
        fixture = self.station_fixture(43200)
        station = bv.station
        self.fake(station, 'owner', side_effect=AssertionError('legacy task'))
        self.fake(soak, 'active', side_effect=AssertionError('legacy grant'))
        self.fake(station, 'start_acm', side_effect=AssertionError('duplicate ACM'))
        boot = str(uuid.UUID(int=123))
        material = Path(self.task['recovery_evidence']['path']).read_bytes()
        request = b'BV2ROUTE'+boot.encode()+bytes(range(12))+(50000).to_bytes(8,'big')
        udp = self.fake(station, 'receiver').return_value.__enter__.return_value
        peer = (fixture.route['dst'], 123)
        udp.recvfrom.return_value = (request+hmac.digest(material, request, 'sha256'), peer)
        udp.sendto.return_value = 32
        self.fake(station.socket, 'socket')
        station.tls_context.return_value = (MagicMock(), None)
        self.fake(station, 'clock', side_effect=lambda: lean.clock()+11*lean.NS)
        found = dict(interface='fixture')
        self.fake(m4_collect, 'wait_endpoint', return_value=found)
        self.fake(access, 'configure', return_value=found)
        self.fake(access, 'capture_endpoint')
        self.fake(access, 'endpoint', return_value=found)
        self.fake(station, 'exchange')
        self.fake(station, 'decode', return_value=dict(packet_received=lean.publish(
            self.task_path.parent/'packet.json', dict(source=peer[0]))))
        collect = self.fake(soak, 'collect_bound')
        self.fake(soak, 'proof_bound', return_value=dict(report=dict(verdict='HEALTHY_12H')))
        delivery = lean.read(Path(self.task['station']['path']))
        delivery['network'].update(host_ip='fixture', device_ip='fixture')
        self.task['station'] = lean.publish(self.task_path.parent/'network.json', delivery)
        result = self.trial()
        self.assertEqual(result['station'], 'HEALTHY_12H')
        self.assertEqual(result['diagnostic'], 'DATA')
        self.assertEqual(collect.call_args.args[-2]['duration'], 43200)
        udp.sendto.assert_called_once_with(hmac.digest(material, b'BV2ALLOW'+request[8:], 'sha256'), peer)
        self.assertTrue((self.root/result['evidence']/'station/route-consumed.json').is_file())
