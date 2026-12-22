"""Disposable host-only S20+ lean trials. No real endpoints, tools or grants."""
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, 'path', [str(ROOT/'workspace/public/src/scripts/revalidation'), str(ROOT/'tests'), *sys.path]):
    from build_s22plus_direct_p3_boot import lz4_frame_store
    from test_s22plus_boot_verify import ap_with_members
    import test_s20plus_g986n_connector_acm as connector
    import s20plus_lean as lean
    from s22plus_native_records_v3 import digest, pin, publish, read

b0, raw = lean.b0, lean.raw
writer = raw.acquire_command
observe = lean._observe
read_grant = lean._grant
TABLE = ('\n## Binding Target Registry\n\n| Target | Current state | Binding target contract | Live process |\n'
         '| --- | --- | --- | --- |\n')
OK = 'ANDROID_CLOSED_HEALTHY'
EFFECTS = ['download', 'candidate', 'restore']
USBFS = '/dev/bus/usb/002/'


class Death(BaseException):
    pass


class Trial(unittest.TestCase):
    def fake(self, module, name, *args, **kwargs):
        return self.enterContext(patch.object(module, name, *args, **kwargs))

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT/'workspace/private/scratch')))
        self.private = self.root/'workspace/private'
        self.private.mkdir(parents=True)
        self.fake(lean, 'ROOT', self.root)
        self.fake(lean, 'OWNER', self.private/'runs/routine/active-action.json')
        self.fake(lean, 'CAMPAIGN_GUARD', self.private/'campaign')
        self.fake(lean, 'BOOT_SIZE', 16384)
        self.fake(lean, 'read_bytes', side_effect=lambda path:
                  (TABLE+lean.ROW+'\n').encode() if path.name == 'AGENTS.md' else
                  b'# S20+ lean contract\n' if path.name == 'S20PLUS_LEAN_CONTRACT.md' else path.read_bytes())
        reg = lean.registry
        lock = reg.registry_root(self.root)/reg.SESSION_LOCK_NAME
        lock.parent.mkdir()
        lock.write_bytes(reg.SESSION_LOCK_PAYLOAD)
        lock.chmod(0o600)
        self.fake(reg, '_validate_layout')
        for name in ['ADB', 'ODIN']:
            path = self.private/name
            path.write_bytes(b'fixture')
            self.fake(b0, name, path)
            if name == "ODIN":
                self.fake(lean.download, "ODIN", path)
            self.fake(b0, name+'_SIZE', 7)
            self.fake(b0, name+'_SHA256', digest(b'fixture'))
        original = self.ap('original')
        self.fake(b0, 'ROLLBACK_AP', Path(original['ap']['path']))
        self.fake(b0, 'ROLLBACK_AP_SIZE', original['ap']['size'])
        self.fake(b0, 'ROLLBACK_AP_SHA256', original['ap']['sha256'])
        self.fake(b0, 'ROLLBACK_BOOT_SHA256', original['decoded_boot']['sha256'])
        self.pair = dict(target=lean.DEVICE, nonce='a'*32, offline_reader_sha256=pin(lean.READER)['sha256'],
                         archives=dict(candidate=self.ap('candidate'), rollback=original))
        target = dict(serial_sha256=digest(b'fixture'), topology=lean.LANE)
        self.task = dict(target=target, recovery={}, scope='ram', min_battery_pct=30, return_seconds=5)
        self.proof = self.fake(lean, '_proved')
        self.grant = dict(device=lean.DEVICE, target=target.copy(), scope='ram', attendance='attended',
                          end_unix=2_000_000_000)
        self.session = self.fake(lean, '_grant', side_effect=lambda path: self.grant.copy())
        self.now = self.fake(lean.time, 'time', return_value=1_900_000_000)
        self.fake(lean, 'KEYS', 4)
        self.fake(lean, 'clock', side_effect=lambda: self.t*lean.NS)
        self.fake(lean.time, 'sleep', side_effect=self.tick)
        self.fake(lean.os, 'posix_fallocate', side_effect=lambda fd, *_: os.write(fd, b'reserved'))
        self.fake(lean, 'USB', self.root/'usb')
        self.fake(lean, '_lane', return_value='lane')
        self.observer = self.fake(lean, '_observe', return_value='LINE')
        self.fake(lean.usbfs, 'snapshot_node', side_effect=lambda path, **kw:
                  SimpleNamespace(birth_time_ns=self.generation, path=path, st_ino=self.generation))
        self.fake(lean.usbfs, 'immutable_identity', side_effect=lambda v: v.path+str(v.birth_time_ns))
        self.fake(lean.download, 'endpoint_stat', side_effect=lambda p: (1, self.generation, 3, 4))
        self.spawn = self.fake(raw.subprocess, 'Popen', side_effect=AssertionError('unexpected child'))
        self.commands = self.fake(raw, 'acquire_command', side_effect=self.command)
        self.fake(lean, 'print', create=True)
        self.effects = []
        self.t, self.generation = 1, 1
        self.failure = ''
        self.return_at = None
        self.level, self.temp = 80, 290
        self.boot = '00000000-0000-0000-0000-000000000001'
        self.android()
        self.addCleanup(self.spawn.assert_not_called)

    def ap(self, name, extra=()):
        path = self.private/name/'AP.tar.md5'
        path.parent.mkdir()
        image = name[0].encode()*16384
        payload = lz4_frame_store(image)
        path.write_bytes(ap_with_members([('boot.img.lz4', payload), *extra]))
        return dict(ap=pin(path), decoded_boot=dict(size=16384, sha256=digest(image)),
                    only_member=dict(name='boot.img.lz4', size=len(payload), sha256=digest(payload)))

    def port(self, name, number, **attrs):
        directory = lean.USB/name
        directory.mkdir(parents=True, exist_ok=True)
        for file in directory.iterdir():
            file.unlink()
        for key, value in dict(busnum='2', devnum=str(number), **attrs).items():
            (directory/key).write_text(value)

    def android(self):
        self.port('2-2', self.generation, serial='fixture', idVendor='04e8', idProduct='6860')

    def download(self):
        self.generation += 1
        self.port('2-2', self.generation, **b0.DOWNLOAD_USB)

    def other(self):
        self.port('2-1.3', 9, **dict(b0.DOWNLOAD_USB, product='SAMSUNG USB'))

    def tick(self, seconds):
        self.t += seconds
        if self.return_at and self.t >= self.return_at:
            self.return_at = None
            self.download()

    def command(self, argv, path, name, **kwargs):
        if self.failure == 'open-'+path.name and name == 'odin':
            (path/'odin.stdout.bin').touch()
            raise OSError('stream failure')
        if self.failure == 'expire-streams' and path.name == 'candidate' and name == 'odin':
            self.now.return_value = self.grant['end_unix']
            return writer(argv, path, name, **kwargs)
        if name == 'odin' and self.failure == 'swap-'+path.name:
            return writer(argv, path, name, **kwargs)
        kwargs['before_spawn']()
        if '-s' in argv:
            self.assertEqual(argv[2], 'fixture')
        out = b''
        if name == 'odin':
            role = path.name
            self.assertEqual(argv[1:], ['--reboot', '-a', self.pair['archives'][
                'candidate' if role == 'candidate' else 'rollback']['ap']['path'], '-d', USBFS+f'{self.generation:03}'])
            self.assertTrue((path/'intent.json').is_file())
            self.assertTrue(kwargs['pass_fds'])
            self.effects.append(role)
            if self.failure == 'parse-'+role:
                out = b'Reboot into normal mode\nFail parse '+os.fsencode(argv[3])+b'\n'
                return raw.publish_captured_bytes(path, name, stdout=out, returncode=1)
            if role == 'candidate':
                if self.failure != 'stale':
                    self.port('2-2', self.generation)
                    if self.failure != 'late':
                        self.return_at = self.t+(7 if self.failure == 'keys' else 2)
                if self.failure == 'expire-after':
                    self.now.return_value = self.grant['end_unix']
            else:
                self.generation += 1
                if self.failure != 'same':
                    self.boot = self.boot[:-1]+str(int(self.boot[-1])+1)
                self.android()
                if self.failure == 'partial':
                    return raw.publish_captured_bytes(path, name, stdout=b'Fail parse', returncode=1)
            if self.failure == 'dead-'+role:
                raise Death
            if self.failure == role:
                raise TimeoutError
            out = b'Setup Connection Upload Binaries boot.img.lz4 100% Close Connection'
        elif name == 'download':
            self.effects.append(name)
            if self.failure != 'home':
                self.download()
            if self.failure == 'peer':
                self.other()
            if self.failure == 'wrong-product':
                (lean.USB/'2-2/product').write_text('SAMSUNG USB')
            if self.failure == 'dead-download':
                raise Death
            if self.failure == 'home':
                raise TimeoutError
        elif argv[1] == '-l':
            self.assertFalse((lean.USB/'2-1.3').exists())
            if name != 'empty':
                out = (USBFS+f'{self.generation:03}\n').encode()
        elif name.startswith('inventory'):
            row = 'fixture device usb:2-2 product:y2qksx model:SM_G986N device:y2q'
            if self.failure == 'wrong-target':
                row = row.replace('SM_G986N', 'SM_S906N')
            out = ('List of devices attached\npeer device usb:2-1.3 model:SM_S906N device:g0q\n'+row+'\n').encode()
        elif name.startswith('port-'):
            out = b'usb:2-2\n'
        elif name.startswith('public') or name == 'after':
            out = ('model=SM-G986N\ndevice=y2q\nproduct_name=y2qksx\nincremental=G986NKSS8IYC2\n'
                   f'boot_completed=1\nbootanim=stopped\nselinux=Enforcing\nboot_id={self.boot}\n').encode()
        elif name == 'first-id':
            out = (self.boot+'\n').encode()
        elif name == 'root-boot':
            if self.failure == 'dead-'+('initial' if path.name == 'd0' else 'health'):
                raise Death
            wrong = self.failure == ('bad-start' if path.name == 'd0' else 'bad-return')
            out = b''.join(f'S{i:02}\n'.encode() for i in range(len(lean.boot.STAGES)))
            out += b'BOOT_DIFFERENT\n' if wrong else b'BOOT_MATCH\n'
        elif name == 'battery':
            out = f'{self.boot}\n{self.level}\n{self.temp}\n'.encode()
        elif name == 'recorder':
            self.assertIn('/proc/last_kmsg', argv[-1])
            self.assertIn(digest(self.boot.encode()), argv[-1])
            if self.failure == 'dead-recorder':
                raise Death
            if self.failure == 'observation':
                out = b'UR1,2097136,0,080b013f05090109\n'
            else:
                out = b'bad' if self.failure == 'recorder' else b'UR1,2097136,0\n'
        else:
            raise AssertionError(name)
        return raw.publish_captured_bytes(path, name, stdout=out)

    def trial(self, report=None):
        path = self.private/'candidate/pair.json'
        task = self.private/'task.json'
        if not path.exists():
            self.task['pair'] = publish(path, self.pair)
            publish(task, self.task)
        return lean.run(task, self.root/lean.SESSION, report_return=report)

    def test_self_return(self):
        result = self.trial(lambda: 'self')
        self.assertEqual((result['status'], result['return_by'], result['diagnostic']), (OK, 'self', 'LINE'))
        self.assertEqual(result['recorder']['state'], 'no_record')
        self.assertEqual(self.effects, EFFECTS)
        self.assertFalse(lean.OWNER.exists())

    def test_keys(self):
        self.failure = 'keys'
        result = self.trial(lambda: 'keys')
        self.assertEqual((result['status'], result['arrival'], result['return_by']), (OK, 'after_cue', 'keys'))
        lean.print.assert_called_once()

    def test_no_enumeration_does_not_prove_self(self):
        self.observer.return_value = None
        result = self.trial()
        self.assertEqual((result['status'], result['return_by'], result['diagnostic']), (OK, 'unknown', 'UNKNOWN'))
        self.assertEqual(result['recorder']['state'], 'no_record')

    def test_failed_guest_observer_and_bad_recorder(self):
        self.observer.side_effect = OSError()
        self.failure = 'recorder'
        result = self.trial()
        self.assertEqual((result['status'], result['diagnostic'], result['recorder']['state']),
                         (OK, 'FAILED', 'unknown'))

    def test_recorder_independent_of_usb(self):
        self.observer.return_value = None
        self.failure = 'observation'
        result = self.trial()
        self.assertEqual(result['recorder']['observations'][0]['outcome'], 'usb-readback')

    def test_read_only_acm_on_paired_connector(self):
        fixture = connector.ConnectorTest()
        fixture.root, fixture.usb = self.root, self.root/'buses'
        fixture.tty, typec = self.root/'tty', self.root/'typec'
        port = typec/'port0'
        port.mkdir(parents=True)
        fixture.tty.mkdir()
        fixture.usb.mkdir()
        fixture.add_port(2, 2, '3.10', port)
        slow = fixture.add_port(1, 4, '2.00', port)
        self.fake(lean, 'USB', fixture.usb)
        self.fake(lean, 'TYPEC', typec)
        self.fake(lean.acm, 'TTY_ROOT', fixture.tty)
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        pts = Path(os.ttyname(slave))
        dev = pts.stat().st_rdev
        fixture.serial = 'y2q-'+self.pair['nonce']
        node = fixture.attach(slow, dev=f'{os.major(dev)}:{os.minor(dev)}')

        class FakeDev:
            def __truediv__(self, name):
                if name != 'ttyACM1':
                    raise AssertionError(name)
                return pts

        self.fake(lean.acm, 'DEV_ROOT', FakeDev())
        self.assertIsNone(observe(self.private, 'b'*32))
        self.assertFalse((self.private/'descriptor.json').exists())
        line = b'S20PLUS_Y2Q_MAINLINE_V1 id='+self.pair['nonce'].encode()+b' pid=1 route=080b013f05090109\n'
        setraw = lean.tty.setraw

        def emit(fd, when):
            setraw(fd, when)
            os.write(master, line)

        self.fake(lean.tty, 'setraw', side_effect=emit)
        self.assertEqual(observe(self.private, self.pair['nonce']), 'LINE')
        self.assertEqual(read(self.private/'acm.json')['raw'], line.hex())
        self.assertEqual(read(self.private/'descriptor.json')[-1], fixture.serial)
        (node/'serial').write_text('different')
        self.assertIsNone(observe(self.private, self.pair['nonce']))

    def test_late_download(self):
        self.failure = 'late'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        with self.assertRaises(ValueError):
            self.trial()
        self.download()
        self.assertEqual(lean.recover(report_return=lambda:'keys')['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_failed_boot_keys_and_no_enumeration(self):
        self.failure = 'keys'
        self.observer.return_value = None
        result = self.trial(lambda: 'keys')
        self.assertEqual((result['status'], result['return_by'], result['diagnostic']), (OK, 'keys', 'UNKNOWN'))
        self.assertEqual(self.effects, EFFECTS)

    def test_death_during_late_recovery(self):
        self.failure = 'late'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.download()
        self.failure = 'dead-restore'
        with self.assertRaises(Death):
            lean.recover()
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_reserve_available_before_restore_capture(self):
        def check(argv, path, name, **kwargs):
            if name == 'odin':
                self.assertEqual((path.parent/lean.RESERVE).exists(), path.name == 'candidate')
            return self.command(argv, path, name, **kwargs)
        self.commands.side_effect = check
        self.assertEqual(self.trial()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_stale_download(self):
        self.failure = 'stale'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, EFFECTS[:2])
        self.assertTrue(lean.OWNER.exists())

    def test_s22_already_in_download(self):
        self.other()
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.effects)

    def test_s22_after_reboot(self):
        self.failure = 'peer'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, ['download'])

    def test_s22_arrives_during_candidate_intent(self):
        def peer(path, value):
            result = publish(path, value)
            if path.name == 'intent.json':
                self.other()
            return result
        self.failure = 'swap-candidate'
        self.fake(lean, 'publish', side_effect=peer)
        self.assertEqual(self.trial()['candidate'], 'NOT_SENT')
        self.assertEqual(self.effects, ['download'])

    def test_wrong_product_on_same_port(self):
        self.failure = 'wrong-product'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, ['download'])

    def test_wrong_android(self):
        self.failure = 'wrong-target'
        with self.assertRaises(RuntimeError):
            self.trial()
        self.assertFalse(any('-s' in call.args[0] for call in self.commands.call_args_list))

    def test_uncertain_candidate(self):
        self.failure = 'candidate'
        result = self.trial()
        self.assertEqual((result['candidate'], result['status']), ('UNCERTAIN', OK))
        self.assertEqual(self.effects, EFFECTS)

    def test_uncertain_restore(self):
        self.failure = 'restore'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_partial_parse_never_retries(self):
        self.failure = 'partial'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_proved_local_candidate_rejection(self):
        self.failure = 'parse-candidate'
        self.assertEqual(self.trial()['candidate'], 'NOT_SENT')
        self.assertEqual(self.effects, EFFECTS)

    def test_local_restore_rejection(self):
        self.failure = 'parse-restore'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.failure = ''
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, EFFECTS+['restore'])

    def test_missing_restore_stream(self):
        self.failure = 'open-restore'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.failure = ''
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_same_boot(self):
        self.failure = 'same'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertTrue(lean.OWNER.exists())

    def test_wrong_resident(self):
        self.failure = 'bad-start'
        with self.assertRaisesRegex(ValueError, 'resident'):
            self.trial()
        self.assertFalse(self.effects)

    def test_wrong_restored_boot(self):
        self.failure = 'bad-return'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertTrue(lean.OWNER.exists())

    def test_wrong_candidate_boot(self):
        self.pair['archives']['candidate']['decoded_boot']['sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'BOOT digest'):
            self.trial()
        self.commands.assert_not_called()

    def test_wrong_rollback(self):
        self.pair['archives']['rollback']['ap']['sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'wrong BOOT'):
            self.trial()
        self.commands.assert_not_called()

    def test_extra_partition(self):
        part = self.ap('other', [('recovery.img.lz4', b'x')])
        self.pair['archives']['candidate'] = part
        Path(part['ap']['path']).replace(self.private/'candidate/AP.tar.md5')
        with self.assertRaises(lean.transport.F1TransportError):
            self.trial()
        self.commands.assert_not_called()

    def test_legacy_owner(self):
        lean.OWNER.parent.mkdir(parents=True)
        publish(lean.OWNER, dict(run_dir=str(self.private/'candidate')))
        with self.assertRaisesRegex(ValueError, 'pending'):
            self.trial()
        with self.assertRaisesRegex(ValueError, 'not a lean owner'):
            lean.recover()
        self.commands.assert_not_called()

    def test_health_only_after_uncertain_reboot(self):
        self.failure = 'home'
        result = self.trial()
        self.assertEqual(result['status'], OK)
        self.assertEqual(self.effects, ['download'])

    def test_before_any_effect(self):
        self.failure = 'dead-initial'
        with self.assertRaises(Death):
            self.trial()
        with self.assertRaises(FileNotFoundError):
            lean.recover()
        self.assertFalse(self.effects)

    def test_interrupted_before_control(self):
        def die(path, value):
            result = publish(path, value)
            if path == lean.OWNER:
                raise Death
            return result
        self.fake(lean, 'publish', side_effect=die)
        with self.assertRaises(Death):
            self.trial()
        self.assertEqual(lean.recover()['status'], OK)
        self.assertFalse(self.effects)

    def test_owner_publication_expiry(self):
        def expire(path, value):
            result = publish(path, value)
            if path == lean.OWNER:
                self.now.return_value = self.grant['end_unix']
            return result
        self.fake(lean, 'publish', side_effect=expire)
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.effects)
        self.assertFalse(lean.OWNER.exists())

    def test_death_after_candidate_intent_no_same_endpoint_restore(self):
        def die(path, value):
            result = publish(path, value)
            if path.name == 'intent.json' and path.parent.name == 'candidate':
                raise Death
            return result
        self.fake(lean, 'publish', side_effect=die)
        with self.assertRaises(Death):
            self.trial()
        self.assertEqual(lean.recover()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, ['download'])
        self.download()
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, ['download', 'restore'])

    def test_death_after_restore_intent_no_replay(self):
        def die(path, value):
            result = publish(path, value)
            if path.name == 'intent.json' and path.parent.name == 'restore':
                raise Death
            return result
        self.fake(lean, 'publish', side_effect=die)
        with self.assertRaises(Death):
            self.trial()
        self.assertEqual(lean.recover()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, EFFECTS[:2])
        self.assertTrue(lean.OWNER.exists())

    def test_death_after_result_observes_only(self):
        def die(path, value):
            result = publish(path, value)
            if path.name == 'result.json':
                raise Death
            return result
        with patch.object(lean, 'publish', side_effect=die), self.assertRaises(Death):
            self.trial()
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)
        self.assertEqual([c.args[2] for c in self.commands.call_args_list].count('recorder'), 1)

    def test_lost_first_boot_result_does_not_sample_a_successor(self):
        def lose(argv, path, name, **kwargs):
            if name == 'first-id':
                (path/'first-id.stdout.bin').touch()
                raise Death
            return self.command(argv, path, name, **kwargs)
        self.commands.side_effect = lose
        with self.assertRaises(Death):
            self.trial()
        self.boot = self.boot[:-1]+'3'
        result = lean.recover()
        self.assertEqual((result['status'], result['recorder']['state']), (OK, 'unknown'))
        self.assertNotIn('recorder', [c.args[2] for c in self.commands.call_args_list])

    def test_intervention_report_unavailable(self):
        def lost():
            raise EOFError
        result = self.trial(lost)
        self.assertEqual((result['status'], result['return_by']), (OK, 'unknown'))
        self.assertNotIn('recovery_error', result)

    def test_generation_switch_at_restore_launch(self):
        def swap(path, value):
            result = publish(path, value)
            if path.name == 'intent.json' and path.parent.name == 'restore':
                self.download()
            return result
        self.failure = 'swap-restore'
        self.fake(lean, 'publish', side_effect=swap)
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, EFFECTS[:2])
        self.failure = ''
        lean.publish.side_effect = publish
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_expired(self):
        self.now.return_value = self.grant['end_unix']
        with self.assertRaisesRegex(ValueError, 'expired'):
            self.trial()
        self.commands.assert_not_called()

    def test_expiry_after_candidate(self):
        self.failure = 'expire-after'
        self.assertEqual(self.trial()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_expiry_before_candidate(self):
        self.failure = 'expire-streams'
        self.assertEqual(self.trial()['status'], OK)
        self.assertEqual(self.effects, ['download', 'restore'])

    def test_hot(self):
        self.temp = 450
        with self.assertRaisesRegex(ValueError, 'battery'):
            self.trial()
        self.assertFalse(self.effects)

    def test_no_power_reserve(self):
        self.level = 9
        with self.assertRaisesRegex(ValueError, 'battery'):
            self.trial()
        self.assertFalse(self.effects)

    def test_no_storage(self):
        lean.os.posix_fallocate.side_effect = OSError()
        with self.assertRaises(OSError):
            self.trial()
        self.assertFalse(self.effects)

    def test_no_time(self):
        self.grant['end_unix'] = int(self.now.return_value)+600
        with self.assertRaisesRegex(ValueError, 'time'):
            self.trial()
        self.commands.assert_not_called()

    def test_image_limit(self):
        self.grant['ap_sha256'] = 'f'*64
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            self.trial()
        self.commands.assert_not_called()

    def test_unknown_session_fields(self):
        path = self.root/lean.SESSION
        path.touch(mode=0o600)
        with patch.object(lean, 'read', return_value=dict(self.grant, revoked=True)), self.assertRaises(ValueError):
            read_grant(path)

    def test_withdrawn_at_candidate_dispatch(self):
        def withdraw(path, value):
            result = publish(path, value)
            if path.name == 'intent.json' and path.parent.name == 'candidate':
                self.session.side_effect = FileNotFoundError()
            return result
        self.failure = 'swap-candidate'
        self.fake(lean, 'publish', side_effect=withdraw)
        self.assertEqual(self.trial()['status'], OK)
        self.assertEqual(self.effects, ['download', 'restore'])

    def test_unattended_requires_attended_hands_off(self):
        self.grant['attendance'] = 'unattended'
        with self.assertRaisesRegex(ValueError, 'attended'):
            self.trial()
        self.commands.assert_not_called()

    def test_unattended_rejects_keys_and_unknown(self):
        for by in ('keys', 'unknown'):
            self.grant['attendance'] = 'attended'
            result = self.trial(lambda: by)
            self.grant.update(attendance='unattended', hands_off=[result['evidence']+'/result.json'])
            with self.assertRaisesRegex(ValueError, 'attended'):
                self.trial()

    def test_only_same_attended_image_can_qualify(self):
        result = self.trial(lambda: 'self')
        self.grant.update(attendance='unattended', hands_off=[result['evidence']+'/result.json'])
        task = lean.load_task(self.private/'task.json')
        with self.assertRaisesRegex(ValueError, 'attended'):
            lean._authorize(dict(task, ap=dict(sha256='0'*64)), self.grant)
        second = self.trial()
        self.assertEqual(second['status'], OK)
        self.grant['hands_off'] = [second['evidence']+'/result.json']
        with self.assertRaisesRegex(ValueError, 'attended'):
            self.trial()

    def test_crash_in_observer(self):
        self.observer.side_effect = Death
        with self.assertRaises(Death):
            self.trial()
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_no_recorder_on_later_boot(self):
        self.failure = 'dead-health'
        with self.assertRaises(Death):
            self.trial()
        self.failure = ''
        self.boot = self.boot[:-1]+'3'
        self.assertEqual(lean.recover()['recorder']['state'], 'unknown')
        self.assertNotIn('recorder', [c.args[2] for c in self.commands.call_args_list])

    def test_ambiguous_or_inactive(self):
        for text in ('', TABLE+lean.ROW+'\n'+lean.ROW, TABLE+lean.ROW.replace('LEAN', 'OLD')):
            with patch.object(lean, 'read_bytes', return_value=text.encode()), self.assertRaises(ValueError):
                self.trial()
        self.session.assert_not_called()
        self.commands.assert_not_called()


def interrupted(step):
    def test(self):
        self.failure = 'dead-'+step
        with self.assertRaises(Death):
            self.trial()
        folder = Path(read(lean.OWNER)['run_dir'])
        with lean._exclusive(folder), self.assertRaises(BlockingIOError):
            lean.recover()
        self.session.side_effect = AssertionError('no grant for recovery')
        Path(self.pair['archives']['candidate']['ap']['path']).unlink()
        (self.private/'task.json').unlink()
        self.failure = ''
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, ['download', 'restore'] if step == 'download' else EFFECTS)
        with self.assertRaises(FileNotFoundError):
            lean.recover()
    return test


for step in ('download', 'candidate', 'restore', 'health', 'recorder'):
    setattr(Trial, 'test_dead_'+step, interrupted(step))
