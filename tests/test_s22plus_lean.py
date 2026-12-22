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
    import s22plus_lean_station as bv
    import s22plus_mainline_access_v1 as access

io = lean.target
download_identity = io.download_identity
registry = lean.registry
transition = lean.transition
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
                         acm_serial='fixture', return_seconds=120, min_battery_pct=30, recovery_evidence=lean.pin(tool))
        self.session = self.fake(lean, '_grant', return_value=dict(device=io.TARGET, target=device,
            scope='ram', attendance='attended', end_unix=2_000_000_000))
        self.now = self.fake(lean.time, 'time', return_value=1_900_000_000)
        self.recovery = self.fake(lean.tasks, 'validate_recovery')
        self.fake(io.lane, 'capture_binding', return_value={'port':lean.LANE})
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
        self.other = ''
        self.tools = []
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
        self.tools.append(argv)
        self.assertGreater(kwargs['timeout'], 0)
        if 'before_spawn' in kwargs:
            kwargs['before_spawn']()
        out = ''
        if name == 'odin':
            self.calls.append(path.name)
            if self.fail == 'dead-'+path.name:
                raise ProcessDeath
            if self.fail == 'parse' and path.name == 'restore':
                return io.raw.publish_captured_bytes(path, name, stdout=b'Fail parse', returncode=1)
            if self.fail == path.name:
                raise TimeoutError('uncertain transfer')
            if self.fail == 'expire-after-transfer':
                self.now.return_value = 2_000_000_000
            out = 'Setup Connection Upload Binaries boot.img.lz4 100% Close Connection'
        elif name == 'download':
            self.calls.append('download')
            if self.fail == 'dead-download':
                raise ProcessDeath
            if self.fail == 'expire-in-download':
                self.now.return_value = 2_000_000_000
        elif name != 'predeparture-odin':
            boot = '00000000-0000-0000-0000-00000000000' + (
                '2' if path.name == 'final' and self.fail != 'same-boot' else '1')
            if name == 'battery':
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
        self.wait.side_effect = None
        ticket = transition.EndpointTicket('/dev/bus/usb/002/002', 'bound', 2, 0, '', '')
        self.wait.return_value = transition.WaitResult(ticket, 1, False)

    def test_s20_download_during_departure_and_recovery(self):
        self.foreign_download()
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        with self.assertRaisesRegex(ValueError, 'lane identity'):
            lean.recover()
        self.assertFalse(any('--reboot' in a for a in self.tools))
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

    def test_recover_after_proved_local_parse_rejection(self):
        self.fail = 'parse'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.fail = None
        self.assertTrue(lean.recover()['restored'])
        self.assertEqual(self.calls, ['download', 'candidate', 'restore', 'restore'])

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

    def station_fixture(self, seconds=1800):
        # Use the d610de6877 synthetic adapter and real raw address/route decoders.
        from test_s22plus_lan_observation import Adapter
        fixture = Adapter()
        fixture.setUp()
        link = dict(plan=fixture.plan, station=fixture.route['dst'], mac=fixture.mac)
        here = self.task_path.parent
        item = self.task['recovery_evidence']
        study = {1800: 'charge-stop', 43200: 'BV2-12H', 259200: 'BV2-72H'}[seconds]
        value = dict(study=study, variant='BV21', duration=seconds, ap=self.task['ap'],
                     boot=dict(sha256=self.task['boot_sha256']), port=47649, control_port=48479,
                     acm=True, network=dict(serial=self.task['acm_serial']),
                     lan_identity=lean.publish(here/'link.json', link), lan_plan=fixture.plan,
                     binding=item, credentials={}, wifi_key=item)
        self.task.update(station=lean.publish(here/'delivery.json', value), return_seconds=seconds+1600)
        self.index = self.fake(bv.station.socket, 'if_nametoindex', return_value=fixture.row['ifindex'])
        self.fake(access, 'host_command', side_effect=fixture.capture)
        self.fake(bv.station, 'tls_context')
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
        self.fake(station, 'clock', return_value=lean.clock()+11*lean.NS)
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
