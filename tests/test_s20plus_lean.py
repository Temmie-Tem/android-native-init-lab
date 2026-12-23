"""Disposable host-only S20+ lean trials. No real endpoints, tools or grants."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, 'path', [str(ROOT/'workspace/public/src/scripts/revalidation'), str(ROOT/'tests'), *sys.path]):
    from build_s22plus_direct_p3_boot import lz4_frame_store
    from test_s22plus_boot_verify import ap_with_members
    import test_s20plus_g986n_connector_acm as connector
    import lean_boot
    import s20plus_lean as lean
    from s22plus_native_records_v3 import digest, pin, publish, read

b0, raw = lean.b0, lean.raw
observe = lean._observe
read_grant = lean._grant
proved = lean._proved
lane = lean._lane
TABLE = ('\n## Binding Target Registry\n\n| Target | Current state | Binding target contract | Live process |\n'
         '| --- | --- | --- | --- |\n')
OK = 'ANDROID_CLOSED_HEALTHY'
EFFECTS = ['download', 'candidate', 'restore']
USBFS = '/dev/bus/usb/002/'


class Death(BaseException):
    pass


class Capture(unittest.TestCase):
    def test_regular_file_capture_and_bounds(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'workspace/private/scratch') as tmp:
            folder = Path(tmp)
            with lean_boot._exclusive(folder) as fd:
                code = ("import os,stat; assert os.getsid(0) == os.getpid(); "
                        "assert stat.S_ISREG(os.fstat(1).st_mode); os.write(1, b'123456789')")
                lean_boot.capture_transfer([sys.executable, '-B', '-c', code], folder,
                                           maximum=8, timeout=5, env={}, fd=fd, before_spawn=lambda: None)
            handle = raw.load_handle(folder/'odin.capture.json')
            self.assertTrue(handle.output_exceeded)
            self.assertEqual(raw.read_stdout(handle, maximum=8), b'12345678')
            self.assertEqual(handle.returncode, 0)

    def test_killed_parent_leaves_child_with_output_and_exclusive_lock(self):
        child = """
import os, time
for i in range(500):
    if os.path.exists('proceed'):
        os.write(1, b'survived')
        time.sleep(60)  # only the independent timeout can end this child
        break
    time.sleep(0.01)
"""
        parent = """
import os, sys, subprocess
from pathlib import Path
import lean_boot
spawn = subprocess.Popen
def launch(*a, **kw):
    spawn(*a, **kw)
    os._exit(0)
subprocess.Popen = launch
root = Path.cwd()
with lean_boot.session(root, lean_boot.S20) as held, lean_boot._exclusive(root) as fd:
    lean_boot.capture_transfer(lean_boot.bounded([sys.executable, '-B', '-c', sys.argv[1]], 1), Path.cwd(),
                               timeout=5, maximum=4096, env={}, fd=fd, locks=held, before_spawn=lambda: None)
"""
        with tempfile.TemporaryDirectory(dir=ROOT/'workspace/private/scratch') as tmp:
            folder = Path(tmp)
            (folder/'workspace/private').mkdir(parents=True)
            lean.registry.initialize(folder)
            subprocess.run([sys.executable, '-B', '-c', parent, child], cwd=tmp, check=True, timeout=10,
                           env={'PYTHONPATH': str(Path(lean_boot.__file__).parent)})
            with self.assertRaises(BlockingIOError), lean_boot._exclusive(folder):
                self.fail('orphan lost its lock')
            with self.assertRaises(BlockingIOError), lean_boot.session(folder, lean_boot.S20):
                self.fail('orphan lost phone exclusion')
            with self.assertRaises(lean.registry.RegistryError), lean.registry.target_session_lease(folder):
                self.fail('orphan lost legacy exclusion')
            with lean_boot.session(folder, lean_boot.S22):
                (folder/'proceed').touch()
            for _ in range(500):
                try:
                    with lean_boot._exclusive(folder):
                        self.assertEqual((folder/'odin.stdout.bin').read_bytes(), b'survived')
                        return
                except BlockingIOError:
                    time.sleep(0.01)
            self.fail('child lock was never released')


    def test_marker_boundary_after_good_census(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        missing = str(root/'missing')
        # Run the real outer supervisor and launch script on harmless local commands.
        for case, command, unused in (
                ('no-timeout', [missing], True), ('no-bwrap', [missing], True),
                ('failed-bwrap', ['/bin/false'], True),
                ('wrong-inode', ['/bin/sh', '-c', 'exit 125'], True),
                ('no-odin', ['/bin/sh', '-ec', lean_boot.EXEC, 'guard', missing], True),
                ('before', ['/bin/sh', '-c', 'kill -9 $$'], True),
                ('after', ['/bin/sh', '-ec', lean_boot.EXEC, 'guard', '/bin/sh', '-c', 'kill -9 $$'], False),
                ('partial', ['/bin/sh', '-c', 'echo LEAN; exit 1'], False)):
            with self.subTest(case=case):
                run = root/case
                folder = run/'restore'
                folder.mkdir(parents=True)
                with lean_boot._exclusive(run) as fd:
                    lean_boot.census(['/bin/sh','-c','echo fixture'], folder, lambda: None, (fd,), 'fixture')
                    def launch():
                        publish(folder/'intent.json', dict(launch=lean_boot.FORMAT))
                    argv = command if case == 'no-timeout' else lean_boot.bounded(command, 2)
                    try:
                        lean_boot.capture_transfer(argv, folder, maximum=4096, timeout=3, env=lean_boot.ENV,
                                                   fd=fd, before_spawn=launch)
                    except lean_boot.DispatchRefused:
                        self.assertEqual(case, 'no-timeout')
                self.assertEqual(lean_boot._unused_restore(run, {}), unused)
                self.assertEqual((folder/'odin.stdout.bin').read_bytes().startswith(lean_boot.MARKER), case == 'after')
        # Old unmarked processes never acquire the new empty-capture proof.
        old = root/'old'/'restore'
        old.mkdir(parents=True)
        publish(old/'intent.json', {})
        raw.publish_captured_bytes(old, 'odin', stdout=b'', returncode=125)
        self.assertFalse(lean_boot._unused_restore(old.parent, dict(path='unused')))

    def test_interrupt_between_intent_and_launch_keeps_the_restore(self):
        run = Path(self.enterContext(tempfile.TemporaryDirectory()))
        folder = run/'restore'
        folder.mkdir()
        calls = []
        def check():
            calls.append(1)
            if len(calls) == 2:
                self.assertTrue((folder/'intent.json').exists())
                raise KeyboardInterrupt
            return {}
        tool = Mock(descriptor=0, path='/odin4')
        transport = Mock(build_odin_boot_only_command=Mock(return_value=['/odin4', '-a', 'x']))
        with lean_boot._exclusive(run) as fd, patch.object(lean_boot, 'census'), \
                patch.object(lean_boot, 'view', return_value=['/bin/false']), \
                patch.object(lean_boot, 'bound_node', return_value=nullcontext(0)), \
                patch.object(lean_boot.subprocess, 'Popen') as spawn, \
                self.assertRaises(lean_boot.DispatchRefused):
            lean_boot.send(transport, folder, tool, tool, 'fixture', 0, (fd,), check, publish,
                           legacy=False, writer=None)
        spawn.assert_not_called()
        self.assertTrue(lean_boot._unused_restore(run, {}))

    def test_daemonizing_fake_client_cannot_keep_leases(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        tool = root/'client'
        tool.write_text("""#!/usr/bin/python3
import os, time
from pathlib import Path
if os.fork(): os._exit(0)
os.setsid()
Path('alive').touch()
for i in range(300):
    if Path('release').exists(): break
    time.sleep(.01)
Path('done').touch()
""")
        tool.chmod(0o700)
        dirs = [root/str(i) for i in range(3)]
        for d in dirs:
            d.mkdir()
        from contextlib import ExitStack
        with ExitStack() as stack, tool.open('rb') as client:
            leases = tuple(stack.enter_context(lean_boot._exclusive(d)) for d in dirs)
            cmd = lean_boot.reboot(client.fileno(), 'fixture', leases)
            subprocess.run(cmd, pass_fds=(*leases, client.fileno()), cwd=root, check=True, timeout=5)
        for flag in ('alive','done'):
            for _ in range(150):
                if (root/flag).exists(): break
                time.sleep(.01)
            self.assertTrue((root/flag).exists())
            if flag == 'alive':
                for d in dirs:
                    with lean_boot._exclusive(d):
                        self.assertFalse((root/'done').exists())
                (root/'release').touch()


class Trial(unittest.TestCase):
    def fake(self, module, name, *args, **kwargs):
        return self.enterContext(patch.object(module, name, *args, **kwargs))

    def setUp(self, shared=None):
        self.root = shared or Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT/'workspace/private/scratch')))
        self.private = self.root/'workspace/private/s20' if shared else self.root/'workspace/private'
        self.private.mkdir(parents=True)
        self.fake(lean, 'ROOT', self.root)
        self.fake(lean, 'OWNER', self.root/lean_boot.S20_OWNER)
        self.fake(lean, 'CAMPAIGN_GUARD', self.root/lean_boot.S20_CAMPAIGN)
        self.fake(lean, 'BOOT_SIZE', 16384)
        self.fake(lean, 'read_bytes', side_effect=lambda path:
                  (TABLE+lean.ROW+'\n').encode() if path.name == 'AGENTS.md' else
                  b'# S20+ lean contract\n' if path.name == 'S20PLUS_LEAN_CONTRACT.md' else path.read_bytes())
        reg = lean.registry
        lock = reg.registry_root(self.root)/reg.SESSION_LOCK_NAME
        if not shared:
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
        self.space = self.fake(os, 'posix_fallocate', side_effect=lambda fd, _, size: os.ftruncate(fd, size))
        self.fake(lean_boot, 'bound_node', side_effect=lambda *a: nullcontext(1))
        self.fake(lean, 'USB', self.root/'usb')
        self.lane = self.fake(lean, '_lane', return_value=dict(host='host', generation='gen', physical='pair'))
        self.observer = self.fake(lean, '_observe', return_value='LINE')
        self.fake(lean.usbfs, 'snapshot_node', side_effect=lambda path, **kw:
                  SimpleNamespace(birth_time_ns=self.generation, path=path, st_ino=self.generation))
        self.fake(lean.usbfs, 'immutable_identity', side_effect=lambda v: v.path+str(v.birth_time_ns))
        self.fake(lean.download, 'endpoint_stat', side_effect=lambda p: (1, self.generation, 3, 4))
        self.spawn = self.fake(raw.subprocess, 'Popen', side_effect=self.transfer)
        self.allocate = self.fake(lean_boot, '_allocate_stream', side_effect=self.reserve)
        self.commands = self.fake(raw, 'acquire_command', side_effect=self.command)
        self.fake(lean, 'print', create=True)
        self.effects = []
        self.t, self.generation = 1, 1
        self.failure = ''
        self.return_at = None
        self.level, self.temp = 80, 290
        self.boot = '00000000-0000-0000-0000-000000000001'
        self.android()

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

    def reserve(self, fd, limit):
        path = Path(os.readlink(f'/proc/self/fd/{fd}')).parent
        if self.failure == 'expire-streams' and path.name == 'candidate':
            self.now.return_value = self.grant['end_unix']
        if self.failure == 'full-'+path.name:
            raise OSError('disk full')

    def transfer(self, argv, **kwargs):
        self.assertEqual(argv[0], '/usr/bin/timeout')
        self.assertTrue(kwargs['start_new_session'])
        path = Path(os.readlink(f"/proc/self/fd/{kwargs['stdout']}")).parent
        return self.commands(argv, path, 'odin', **kwargs)

    def command(self, argv, path, name, **kwargs):
        if name != 'odin':
            kwargs['before_spawn']()
        if name == 'download':
            self.assertIn(f"/proc/self/fd/{kwargs['pass_fds'][0]}", argv)
            argv = [str(b0.ADB), *argv[-4:]]
        if name in ('census', 'odin'):
            if '/usr/bin/bwrap' in argv:
                self.assertEqual('--die-with-parent' in argv, name == 'census')
                if path.name != 'd0':
                    self.assertEqual(argv[argv.index('--dev-bind')+2], USBFS+f'{self.generation:03}')
            else:
                self.assertEqual(path.name, 'restore')
            argv = argv[-6:] if name == 'odin' else argv[-2:]
        if argv[0] == str(b0.ADB):
            self.assertEqual(kwargs['env']['ADB_SERVER_SOCKET'], 'tcp:5037')
        else:
            self.assertEqual(kwargs['env'], b0.ODIN_FIXED_ENV)
        if '-s' in argv:
            self.assertEqual(argv[2], 'fixture')
        out = b''
        if name == 'odin':
            def completed(out, code=0):
                os.write(kwargs['stdout'], out)
                return SimpleNamespace(poll=lambda: code, returncode=code)

            role = path.name
            self.assertEqual(argv[1:], ['--reboot', '-a', self.pair['archives'][
                'candidate' if role == 'candidate' else 'rollback']['ap']['path'], '-d', USBFS+f'{self.generation:03}'])
            self.assertTrue((path/'intent.json').is_file())
            self.assertTrue(kwargs['pass_fds'])
            if self.failure == 'setup-'+role:
                return completed(b'', 125)
            os.write(kwargs['stdout'], lean_boot.MARKER)
            self.effects.append(role)
            if self.failure == 'parse-'+role:
                out = b'Reboot into normal mode\nFail parse '+os.fsencode(argv[3])+b'\n'
                return completed(out, 1)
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
                    return completed(b'Fail parse', 1)
            if self.failure == 'dead-'+role:
                raise Death
            if self.failure == role:
                raise TimeoutError
            out = (b'Reboot into normal mode\nCheck file : '+os.fsencode(argv[3])+b'\n'
                   +os.fsencode(argv[5])+b'\nSetup Connection\ninitializeConnection\nReceive PIT Info\n'
                   b'success getpit\nUpload Binaries\nboot.img.lz4\n(46%)\r(93%)\r(100%)\rClose Connection\n')
            if role == 'candidate' and self.failure == 'wrong-output':
                out = out.replace(os.fsencode(argv[5]), (USBFS+'099').encode())
            if role == 'restore' and self.failure == 'bad-close':
                out = out.replace(b'Close Connection', b'FAIL\nClose Connection')
            return completed(out)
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
            if path.name != 'd0' and (self.failure != 'blind' or argv[0] != '/odin4'):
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
        elif name.startswith('root-boot'):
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

    def trial(self, report=None, *, present=False):
        path = self.private/'candidate/pair.json'
        task = self.private/'task.json'
        if not path.exists():
            self.task['pair'] = publish(path, self.pair)
            publish(task, self.task)
        return lean.run(task, self.root/lean.SESSION, report_return=report, present=present)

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

    def test_reset_during_keys_waits_for_new_stable_download(self):
        self.failure = 'keys'
        lean.KEYS = 40
        settled = []

        def tick(seconds):
            self.tick(seconds)
            if seconds == lean.KEY_SETTLE:
                settled.append(self.generation)
                if len(settled) == 1:
                    self.download()

        lean.time.sleep.side_effect = tick
        result = self.trial(lambda: 'keys')
        self.assertEqual((result['status'], result['arrival'], result['return_by']), (OK, 'after_cue', 'keys'))
        self.assertEqual(settled, [3, 4])
        self.assertEqual(self.effects, EFFECTS)

    def test_after_cue_report_is_not_unattended_proof(self):
        self.failure = 'keys'
        result = self.trial(lambda: 'self')
        self.assertEqual(result['arrival'], 'after_cue')
        self.grant.update(attendance='unattended', hands_off=[result['evidence']+'/result.json'])
        with self.assertRaisesRegex(ValueError, 'attended'):
            self.trial()

    def test_reappears_at_deadline_without_cue(self):
        self.task['return_seconds'] = 2
        result = self.trial()
        self.assertEqual((result['status'], result['arrival'], result['return_by']), (OK, 'before_cue', 'unknown'))
        lean.print.assert_not_called()

    def test_early_download_already_present_after_transfer(self):
        def early(argv, path, name, **kwargs):
            output = self.command(argv, path, name, **kwargs)
            if name == 'odin' and path.name == 'candidate':
                self.return_at = None
                self.download()
            return output
        self.commands.side_effect = early
        result = self.trial()
        self.assertEqual((result['status'], result['arrival'], result['return_by']), (OK, 'before_cue', 'unknown'))
        self.assertEqual(self.effects, EFFECTS)
        lean.print.assert_not_called()

    def test_android_appears_during_wait_without_download(self):
        self.failure = 'late'
        def tick(seconds):
            self.tick(seconds)
            if self.t == 3:
                self.boot = self.boot[:-1]+'2'
                self.generation += 1
                self.android()
        lean.time.sleep.side_effect = tick
        result = self.trial(lambda: 'self')
        self.assertEqual((result['status'], result['return_by']), (OK, 'unknown'))
        self.assertNotIn('arrival', result)
        self.assertEqual(self.effects, EFFECTS[:2])
        lean.print.assert_not_called()

    def test_magisk_ready_after_boot_completed(self):
        def starting(argv, path, name, **kwargs):
            if name == 'root-boot' and path.name != 'd0':
                kwargs['before_spawn']()
                return raw.publish_captured_bytes(path, name, stdout=b'', stderr=b'su not ready', returncode=1)
            return self.command(argv, path, name, **kwargs)
        self.commands.side_effect = starting
        result = self.trial()
        self.assertEqual((result['status'], result['recorder']['state']), (OK, 'no_record'))
        names = [c.args[2] for c in self.commands.call_args_list]
        self.assertEqual(names.count('first-id'), 1)
        self.assertLess(names.index('root-boot-1'), names.index('recorder'))
        self.assertEqual(self.effects, EFFECTS)

    def test_reboot_while_waiting_for_magisk_loses_first_log(self):
        def reboot(argv, path, name, **kwargs):
            if name == 'root-boot' and path.name != 'd0':
                self.boot = self.boot[:-1]+'3'
                raise raw.RawCaptureError('su transport lost')
            return self.command(argv, path, name, **kwargs)
        self.commands.side_effect = reboot
        result = self.trial()
        self.assertEqual((result['status'], result['recorder']['state']), (OK, 'unknown'))
        self.assertNotIn('recorder', [c.args[2] for c in self.commands.call_args_list])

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

    def test_host_reboot_same_physical_connector_only(self):
        self.failure = 'dead-candidate'
        with self.assertRaises(Death):
            self.trial()
        # A new host can reuse the old bus number, devnum and inode.
        self.return_at = None
        self.port('2-2', self.generation, **b0.DOWNLOAD_USB)
        self.lane.return_value = dict(host='host', generation='new', physical='pair')
        self.assertEqual(lean.recover()['status'], 'RECOVERY_FAILED')
        self.lane.return_value = dict(host='next', generation='new', physical='different')
        self.assertEqual(lean.recover()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, EFFECTS[:2])
        self.lane.return_value = dict(host='next', generation='new', physical='pair')
        result = lean.recover(report_return=lambda: 'self')
        self.assertEqual((result['status'], result['return_by']), (OK, 'unknown'))
        self.assertEqual(self.effects, EFFECTS)

    def test_real_connector_fingerprint_preserves_port_paths(self):
        from dataclasses import replace
        fixture = connector.ConnectorTest()
        fixture.root, fixture.usb = self.root, self.root/'buses'
        typec = self.root/'typec'
        port = typec/'port0'
        port.mkdir(parents=True)
        fixture.usb.mkdir()
        fixture.add_port(2, 2, '3.10', port)
        fixture.add_port(1, 4, '2.00', port)
        current = lean.Connector.bind(lean.TOPOLOGY, fixture.usb, typec)
        binding = self.fake(lean, '_connector', return_value=current)
        before = lane()
        binding.return_value = replace(current, inode=current.inode+1)
        self.assertNotEqual(before['generation'], lane()['generation'])
        self.assertEqual(before['physical'], lane()['physical'])
        binding.return_value = replace(current, usb2=replace(current.usb2, node=fixture.usb/'1-5'))
        self.assertNotEqual(before['physical'], lane()['physical'])

    def test_no_first_id_before_host_death_no_later_log(self):
        self.failure = 'dead-restore'
        with self.assertRaises(Death):
            self.trial()
        self.boot = self.boot[:-1]+'3'
        result = lean.recover(report_return=lambda: 'self')
        self.assertEqual((result['status'], result['return_by'], result['recorder']['state']),
                         (OK, 'unknown', 'unknown'))
        self.assertFalse({'first-id', 'recorder'} & {c.args[2] for c in self.commands.call_args_list})
        self.assertEqual(self.effects, EFFECTS)

    def test_disk_full_after_departure_saves_space_for_original(self):
        self.failure = 'full-candidate'
        result = self.trial()
        self.assertEqual((result['status'], result['candidate']), (OK, 'NOT_SENT'))
        self.assertEqual(self.effects, ['download', 'restore'])

    def test_full_before_restore_has_no_transfer_intent(self):
        self.failure = 'full-restore'
        with self.assertRaises(OSError):
            self.trial()
        self.assertFalse(self.effects)
        self.assertFalse(lean.OWNER.exists())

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
                self.assertTrue((path.parent/lean.RESERVE).exists())
            return self.command(argv, path, name, **kwargs)
        self.commands.side_effect = check
        self.assertEqual(self.trial()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_stale_download(self):
        self.failure = 'stale'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, EFFECTS[:2])
        self.assertTrue(lean.OWNER.exists())
        lean.print.assert_called_once()

    def test_s22_already_in_download(self):
        self.other()
        self.assertEqual(self.trial()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_blind_sandbox_leaves_only_single_phone_recovery(self):
        self.failure = 'blind'
        result = self.trial()
        self.assertEqual(self.effects, ['download'])
        self.assertEqual(result['status'], 'RECOVERY_FAILED')
        for role in ('candidate', 'restore'):
            self.assertFalse((self.root/result['evidence']/role/'intent.json').exists())
        self.other()
        self.assertEqual(lean.recover(legacy=True)['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, ['download'])
        (lean.USB/'2-1.3/idProduct').unlink()
        self.assertEqual(lean.recover(legacy=True)['status'], 'RECOVERY_FAILED')
        (lean.USB/'2-1.3').rename(self.private/'disconnected')
        self.assertEqual(lean.recover(legacy=True)['status'], OK)
        self.assertEqual(self.effects, ['download', 'restore'])

    def test_peer_owner_format_and_legacy_recheck(self):
        peer = self.root/lean_boot.S22/'peer'
        peer.mkdir(parents=True)
        owner = self.root/lean.registry.F1_OWNER
        lean.registry.begin_f1_owner(self.root, peer, publish(peer/'download.json', {})['sha256'])
        with self.assertRaisesRegex(ValueError, 'legacy'):
            self.trial()
        owner.unlink()
        (peer/'download.json').unlink()
        binding = publish(peer/'download.json', dict(isolation=lean_boot.FORMAT))['sha256']
        lean.registry.begin_f1_owner(self.root, peer, binding)
        self.failure = 'blind'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        def reappear(path, data):
            receipt = publish(path, data)
            if path.name == 'intent.json':
                self.port('3-1.3', 9, idProduct='0104')
            return receipt
        with patch.object(lean, 'publish', side_effect=reappear):
            self.assertEqual(lean.recover(legacy=True)['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, ['download'])
        (lean.USB/'3-1.3').rename(self.private/'gone')
        self.assertEqual(lean.recover(legacy=True)['status'], OK)
        self.assertEqual(self.effects, ['download', 'restore'])
        lean.registry.require_f1_owner(self.root, peer, binding)

    def test_prepared_record_does_not_pin_orphan_space(self):
        stale = self.root/lean.RUNS/('a'*32)
        (stale/'restore').mkdir(parents=True)
        record = publish(stale/'download.json', dict(prepared=True))
        for name in ('restore.space','restore/odin.stderr.bin','restore/odin.stdout.bin'):
            (stale/name).touch()
        self.assertEqual(self.trial()['status'], OK)
        self.assertEqual(pin(stale/'download.json'), record)
        self.assertFalse((stale/'restore.space').exists())
        self.assertFalse(list((stale/'restore').iterdir()))

    def test_free_block_and_inode_floor(self):
        for blocks, inodes in ((1, 9999), (2**22, 1)):
            state = SimpleNamespace(f_frsize=4096, f_bavail=blocks, f_favail=inodes)
            with patch.object(os, 'statvfs', return_value=state), self.assertRaisesRegex(ValueError, 'inodes'):
                self.trial()
        self.assertFalse(self.effects)

    def test_same_usbfs_path_reborn_after_intent(self):
        def reattached(path, value):
            receipt = publish(path, value)
            if path.name == 'intent.json' and path.parent.name == 'candidate':
                # Recycled devnum and inode. Only the birth changed.
                lean.usbfs.snapshot_node.side_effect = lambda p, **kw: SimpleNamespace(
                    birth_time_ns=3, path=p, st_ino=self.generation)
            return receipt
        self.fake(lean, 'publish', side_effect=reattached)
        self.assertEqual(self.trial()['candidate'], 'NOT_SENT')
        self.assertEqual(self.effects, ['download', 'restore'])

    def test_candidate_replaced_at_intent(self):
        def replace(path, value):
            receipt = publish(path, value)
            if path.name == 'intent.json' and path.parent.name == 'candidate':
                (self.private/'candidate/AP.tar.md5').write_bytes(b'foreign')
            return receipt
        self.fake(lean, 'publish', side_effect=replace)
        self.assertEqual(self.trial()['candidate'], 'NOT_SENT')
        self.assertEqual(self.effects, ['download', 'restore'])

    def test_s22_after_reboot(self):
        self.failure = 'peer'
        self.assertEqual(self.trial()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)
        lean.print.assert_not_called()

    def test_key_cue_during_peer_restore(self):
        self.failure = 'late'
        def returning(seconds):
            self.tick(seconds)
            if self.effects == EFFECTS[:2] and self.t == 2:
                self.other()
        lean.time.sleep.side_effect = returning
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.assertEqual(self.effects, EFFECTS[:2])
        self.assertEqual(lean._ports(), {'2-1.3'})
        lean.print.assert_called_once()

    def test_second_download_during_return_clears_before_restore(self):
        def tick(seconds):
            self.tick(seconds)
            if self.t == 3:
                self.other()
            if self.t == 5:
                (lean.USB/'2-1.3/idProduct').write_text('6860')
        lean.time.sleep.side_effect = tick
        result = self.trial()
        self.assertEqual(result['status'], OK)
        self.assertEqual(self.effects, EFFECTS)
        lean.print.assert_not_called()

    def test_s22_arrives_during_candidate_intent(self):
        def peer(path, value):
            result = publish(path, value)
            if path.name == 'intent.json':
                self.other()
            return result
        self.fake(lean, 'publish', side_effect=peer)
        self.assertEqual(self.trial()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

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

    def test_interrupted_child_blocks_automatic_recovery_too(self):
        held = []
        def interrupt(argv, path, name, **kwargs):
            output = self.command(argv, path, name, **kwargs)
            if name == 'odin' and path.name == 'candidate':
                held.append(os.dup(kwargs['pass_fds'][0]))
                raise KeyboardInterrupt
            return output
        self.commands.side_effect = interrupt
        try:
            with self.assertRaises(BlockingIOError):
                self.trial()
            self.assertEqual(self.effects, EFFECTS[:2])
            with self.assertRaises(BlockingIOError):
                lean.recover()
        finally:
            for fd in held:
                os.close(fd)
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_odin_printed_different_endpoint_is_not_success(self):
        self.failure = 'wrong-output'
        result = self.trial(lambda: 'self')
        self.assertEqual((result['candidate'], result['return_by'], result['status']), ('UNCERTAIN','unknown', OK))
        self.assertEqual(self.effects, EFFECTS)

    def test_odin_error_after_100_percent_never_replays(self):
        self.failure = 'bad-close'
        self.assertEqual(self.trial()['restore'], 'UNCERTAIN')
        self.assertEqual(lean.recover()['status'], OK)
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
        self.failure = 'setup-candidate'
        self.assertEqual(self.trial()['candidate'], 'NOT_SENT')
        self.assertEqual(self.effects, ['download', 'restore'])

    def test_local_restore_rejection(self):
        self.failure = 'setup-restore'
        self.assertEqual(self.trial()['status'], 'RECOVERY_FAILED')
        self.failure = ''
        self.assertEqual(lean.recover()['status'], OK)
        self.assertEqual(self.effects, EFFECTS)

    def test_after_marker_even_parse_error_never_replays(self):
        self.failure = 'parse-restore'
        self.assertEqual(self.trial()['restore'], 'UNCERTAIN')
        self.assertEqual(lean.recover()['restore'], 'PRIOR_INTENT')
        self.assertEqual(self.effects, EFFECTS)

    def test_missing_restore_stream(self):
        original = raw._open_stream
        def fail(path):
            if path.parent.name == 'restore' and path.name == 'odin.stderr.bin':
                raise OSError('stream failure')
            return original(path)
        with patch.object(raw, '_open_stream', side_effect=fail), self.assertRaises(OSError):
            self.trial()
        self.assertFalse(self.effects)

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

    def test_original_cannot_be_sent_as_both_transfers(self):
        original = self.pair['archives']['rollback']
        self.pair['archives']['candidate'] = original
        (self.private/'candidate/AP.tar.md5').write_bytes(b0.ROLLBACK_AP.read_bytes())
        with self.assertRaisesRegex(ValueError, 'duplicates original'):
            self.trial()
        self.commands.assert_not_called()

    def test_physical_recovery_requires_same_port_and_rollback_endpoint(self):
        root = self.private/'recovery'
        root.mkdir()
        identity = dict(serial_sha256=self.task['target']['serial_sha256'], topology_sha256=digest(b'usb:2-2'),
                        target=b0.TARGET, boot_id_sha256=digest(b'pre'))
        endpoint = dict(device=USBFS+'024', endpoint_identity=[7, 2, 3, 4], endpoint_sha256=digest((USBFS+'024').encode()),
                        topology_sha256=lean.TOPOLOGY, usb=dict(b0.DOWNLOAD_USB, serial_absent=True))
        receipt = dict(label='rollback', returncode=0, ap=dict(sha256=b0.ROLLBACK_AP_SHA256),
                       command_shape=['odin4', '--reboot', '-a', 'AP.tar.md5', '-d', 'USBFS'],
                       endpoint_path_sha256=endpoint['endpoint_sha256'], endpoint_pre_identity=[7, 2, 3, 5])
        common = dict(binding_sha256=digest(b'run'))
        data = {
            'preflight': identity,
            'final-health': dict(common, health=dict(identity, boot_id_sha256=digest(b'post')),
                                 rollback_transfer_completed=True, rollback_outcome_proved=True, resident_boot_healthy=True),
            'terminal': dict(common, rollback_attempts=1, rollback_replay_permitted=False, rollback_transfer_completed=True),
            'physical-rollback-arrival': dict(common, branch='attended-entry', endpoint=endpoint),
            'rollback-result': dict(common, kind='rollback', receipt=receipt, replay_permitted=False,
                                    classification='odin_transfer_completed'),
        }
        def verify(name):
            directory = root/name
            directory.mkdir()
            pins = {k: publish(directory/(k+'.json'), v)['sha256'] for k,v in data.items()}
            proved(dict(path=str(directory.relative_to(self.root)), sha256=pins), self.task['target'])

        verify('good')
        # The older transport accepts a second topology. This runner may not.
        other, = lean.download.EXPECTED_DOWNLOAD_TOPOLOGY_SHA256 - {lean.TOPOLOGY}
        with patch.dict(endpoint, topology_sha256=other), self.assertRaisesRegex(ValueError, 'physical'):
            verify('other-port')
        with patch.dict(receipt, endpoint_pre_identity=[7, 8, 3, 5]), self.assertRaisesRegex(ValueError, 'physical'):
            verify('different-device')
        with patch.dict(receipt, label='candidate'), self.assertRaisesRegex(ValueError, 'physical'):
            verify('different-ap')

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
        folder = Path(read(lean.OWNER)['run_dir'])
        self.assertEqual(read(folder/'restore/intent.json')['arrival'], 'before_cue')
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
        result = self.trial(lambda: 'self')
        self.assertEqual((result['status'], result['arrival'], result['return_by']),
                         (OK, 'initial_download', 'unknown'))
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
        self.space.side_effect = OSError()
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

    def test_missing_grant(self):
        self.session.side_effect = read_grant
        with self.assertRaises(FileNotFoundError):
            self.trial()
        self.commands.assert_not_called()

    def test_checkout_relative_paths_without_packaging_worktree(self):
        self.pair['archives']['candidate']['ap']['path'] = '/gone/packaged/AP.tar.md5'
        self.pair['archives']['rollback']['ap']['path'] = '/gone/rollback/AP.tar.md5'
        self.task['pair'] = publish(self.private/'candidate/pair.json', self.pair)
        self.task['pair']['path'] = 'workspace/private/candidate/pair.json'
        publish(self.private/'task.json', self.task)
        task = lean.load_task('workspace/private/task.json')
        self.assertEqual(task['ap']['path'], str(self.private/'candidate/AP.tar.md5'))
        (self.root/lean.SESSION).touch(mode=0o600)
        with patch.object(lean, 'read', return_value=self.grant) as read_session:
            self.assertEqual(read_grant(lean.SESSION), self.grant)
            read_session.assert_called_once_with(self.root/lean.SESSION)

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

    def test_unattended_rejects_keys(self):
        result = self.trial(lambda: 'keys')
        self.grant.update(attendance='unattended', hands_off=[result['evidence']+'/result.json'])
        with self.assertRaisesRegex(ValueError, 'attended'):
            self.trial()

    def test_operator_listing_confirms_an_unreported_return(self):
        result = self.trial()
        self.assertEqual(result['return_by'], 'unknown')
        self.grant.update(attendance='mixed', hands_off=[result['evidence']+'/result.json'])
        task = lean.load_task(self.private/'task.json')
        self.assertEqual(lean._authorize(task, self.grant), 'unattended')
        self.assertEqual(lean._authorize(task, self.grant, True), 'attended')
        other = dict(task, ap=dict(sha256='0'*64))
        with self.assertRaisesRegex(ValueError, 'attended'):
            lean._authorize(other, self.grant)
        self.assertEqual(lean._authorize(dict(other, unattended='same timer'), self.grant), 'unattended')
        self.grant['hands_off'] = []
        with self.assertRaisesRegex(ValueError, 'attended'):
            lean._authorize(dict(other, unattended='same timer'), self.grant)

    def test_failed_close_needs_a_healthy_recover_beside_it(self):
        self.failure = 'bad-return'
        evidence = self.root/self.trial()['evidence']/'result.json'
        task = lean.load_task(self.private/'task.json')
        self.assertIsNone(lean._returned(evidence, task))
        (evidence.parent/'recover-1').mkdir()
        (evidence.parent/'recover-1/result.json').write_text(json.dumps(dict(status=OK)))
        self.assertIsNone(lean._returned(evidence, task))
        self.failure = ''
        self.assertEqual(lean.recover()['status'], OK)
        self.assertTrue(lean._returned(evidence, task))

    def test_keys_reported_at_health_recheck_disqualify_return(self):
        self.failure = 'bad-return'
        result = self.trial()
        self.failure = ''
        self.assertEqual(lean.recover(report_return=lambda: 'keys')['return_by'], 'keys')
        self.grant.update(attendance='mixed', hands_off=[result['evidence']+'/result.json'])
        with self.assertRaisesRegex(ValueError, 'attended'):
            self.trial()

    def test_recovered_crash_stops_away_even_after_renewal(self):
        self.grant['attendance'] = 'mixed'
        proof = self.trial(present=True)
        self.assertEqual(proof['attendance'], 'attended')
        self.grant['hands_off'] = [proof['evidence']+'/result.json']
        self.failure = 'dead-health'
        with self.assertRaises(Death):
            self.trial(present='yes')
        folder = Path(read(lean.OWNER)['run_dir'])
        self.assertFalse((folder/'result.json').exists())
        self.failure = ''
        closed = lean.recover()
        self.assertEqual((closed['status'], closed['attendance']), (OK, 'unattended'))
        self.grant['end_unix'] += 3600
        with self.assertRaisesRegex(ValueError, 'operator check'):
            self.trial()
        self.assertEqual(self.effects, EFFECTS*2)
        self.grant['checked_runs'] = [folder.name]
        self.assertEqual(self.trial()['attendance'], 'unattended')

    def test_away_keys_even_before_cue_stop_renewed_session(self):
        proof = self.trial()
        self.grant.update(attendance='mixed', hands_off=[proof['evidence']+'/result.json'])
        helped = self.trial(lambda: 'keys')
        self.assertEqual((helped['arrival'], helped['return_by']), ('before_cue', 'keys'))
        os.utime(self.root/helped['evidence']/'result.json', (1, 1))
        self.grant['end_unix'] += 3600
        with patch.object(lean, 'SESSION', self.private/'task.json'):
            with self.assertRaisesRegex(ValueError, 'operator check'):
                self.trial()
        self.assertEqual(self.trial(present=True)['attendance'], 'attended')

    def test_fixed_unattended_grant_keeps_original_proof_rules(self):
        proof = self.trial()
        self.grant.update(attendance='unattended', hands_off=[proof['evidence']+'/result.json'])
        with self.assertRaisesRegex(ValueError, 'attended'):
            self.trial(present=True)

    def test_one_failure_away_stops_the_rest(self):
        result = self.trial()
        self.grant.update(attendance='mixed', hands_off=[result['evidence']+'/result.json'])
        task = lean.load_task(self.private/'task.json')
        folder = lean.ROOT/lean.RUNS/'away'
        folder.mkdir()
        for bad in (dict(status='RECOVERY_FAILED'), dict(status=OK, arrival='after_cue')):
            (folder/'result.json').write_text(json.dumps(dict(bad, attendance='unattended')))
            with self.assertRaisesRegex(ValueError, 'operator check'):
                lean._authorize(task, self.grant)
            self.assertEqual(lean._authorize(task, self.grant, True), 'attended')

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

class RealLaunchTests(unittest.TestCase):
    """Every launch through a held descriptor must hand that descriptor over."""

    def test_reboot_keeps_the_pinned_tool_open(self):
        import ast
        tree = ast.parse(Path(lean.__file__).read_text())
        seen = 0
        for call in ast.walk(tree):
            if not (isinstance(call, ast.Call) and getattr(call.func, 'attr', '') == 'acquire_command'):
                continue
            words = {k.arg: ast.unparse(k.value) for k in call.keywords}
            if 'executable' in words:
                seen += 1
                name = words['executable'].split('{')[1].split('}')[0]
                self.assertIn(name, words['pass_fds'])
        self.assertEqual(seen, 1)  # reboot uses the timeout supervisor and inherited fd

    def test_real_child_through_both_launchers(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp).resolve()
            tool = os.open('/bin/echo', os.O_RDONLY)
            lock = os.open(tmp, os.O_DIRECTORY)
            try:
                one = lean.raw.prepare_capture_dir(tmp, 'one')
                handle = lean.raw.acquire_command(['/bin/echo', 'reboot'], one, 'x', timeout=5,
                    stdout_maximum=64, stderr_maximum=64, pass_fds=(tool, lock),
                    env=lean._adb_env(), executable=f'/proc/self/fd/{tool}')
                self.assertEqual(lean.raw.read_stdout(lean.raw.require_success(handle), maximum=64), b'reboot\n')
                two = lean.raw.prepare_capture_dir(tmp, 'two')
                lean_boot.capture_transfer(['/bin/echo', 'sent'], two, timeout=5, maximum=1 << 16,
                    env=lean.b0.ODIN_FIXED_ENV, fd=lock, before_spawn=lambda: None)
                kept = lean.raw.require_success(lean.raw.load_handle(two/'odin.capture.json'))
                self.assertEqual(lean.raw.read_stdout(kept, maximum=64), b'sent\n')
            finally:
                os.close(tool)
                os.close(lock)

class BootNumberTests(unittest.TestCase):
    def test_block_number_is_read_each_boot(self):
        script = lean._boot_script('4be06728-0000-0000-0000-000000000000')
        self.assertNotRegex(script, '(259|103):7')
        self.assertEqual(script.count('259:$minor'), 4-0)
        self.assertEqual(script.count('103:$low'), 4)
        for kept in ('partition")" = 23', 'size")" = 131072', 'PARTNAME=boot', 'DEVNAME=sda23', '/by-name/boot'):
            self.assertIn(kept, script)
        self.assertEqual(subprocess.run(['sh', '-n'], input=script.encode()).returncode, 0)

