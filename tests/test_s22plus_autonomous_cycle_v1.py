"""Host-only tests for the S22+ autonomous `cycle` CLI. No device path is touched:
device steps use fakes, qualification steps are local python subprocesses."""
import gzip
import hashlib
import importlib.util
import io
import json
import os
import stat
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'workspace/public/src/scripts/revalidation/s22plus_autonomous_cycle_v1.py'
spec = importlib.util.spec_from_file_location('s22plus_autonomous_cycle_v1', SOURCE)
cycle_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cycle_mod)
records = cycle_mod.records
Refused, Stop, NotWired = cycle_mod.Refused, cycle_mod.Stop, cycle_mod.NotWired


class Clock:
    def __init__(self, now):
        self.now = float(now)

    def __call__(self):
        return self.now


def cpio(members):
    parts = []
    for i, (name, data) in enumerate([*members, ('TRAILER!!!', b'')], 1):
        n = name.encode() + b'\0'
        hdr = b'070701' + ''.join('%08x' % v for v in (i, 0o100644, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(n), 0)).encode() + n
        parts += [hdr, bytes(-len(hdr) % 4), data, bytes(-len(data) % 4)]
    return gzip.compress(b''.join(parts), mtime=0)


def ko(name):
    return b'\x7fELF' + b'\0' * 64 + b'\0vermagic=5.10 SMP\0' + b'\0name=' + name.encode() + b'\0' + b'\0' * 32


def ap_tar(path, members=(('boot.img.lz4', b'boot'),)):
    with tarfile.open(path, 'w') as archive:
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / 'workspace/private/outputs').mkdir(parents=True)
        self.outputs = self.root / 'workspace/private/outputs'
        self.runbook = self.root / 'runbook.md'
        self.runbook.write_text('# runbook\n')
        self.sha = hashlib.sha256(self.runbook.read_bytes()).hexdigest()
        self.state = self.root / 'workspace/private/outputs/s22plus-autonomous-session-v1'
        self.allowlist = self.root / 'allow.json'
        self.allowlist.write_text(json.dumps(dict(schema='s22plus-autonomous-module-allowlist-v1',
                                                  modules=dict(g0q_ml030='ufs', good_mod='ok'))))
        self.tap = self.root / 'tap'
        self.tap.write_text('')
        self.clock = Clock(1796600000)

    def tearDown(self):
        self.tmp.cleanup()

    def cycle(self, **kw):
        kw.setdefault('clock', self.clock)
        return cycle_mod.Cycle(self.root, state=self.state, runbook=self.runbook, allowlist=self.allowlist,
                               tap=self.tap, **kw)

    def line(self, days=30, runs=24, sha=None):
        return 'APPROVE S22PLUS AUTONOMOUS SESSION V1 %s %dd %d/day' % (sha or self.sha, days, runs)

    def dispatch(self, name, mtime, transfers=None):
        base = self.outputs / name
        task = base / 'task-1/task.json'
        task.parent.mkdir(parents=True)
        task.write_text('{}')
        intent = base / 'terminal-tool-dispatch-v1/intent.json'
        intent.parent.mkdir()
        intent.write_text(json.dumps(dict(task=dict(path=str(task)))))
        os.utime(intent, (mtime, mtime))
        if transfers is not None:
            (task.parent / 'closed.json').write_text(json.dumps(dict(
                terminal_state='ANDROID_CLOSED_HEALTHY', original_N_transfers_total=transfers)))
        return task

    def health(self, name='h', **props):
        path = self.outputs / name / 'task-1/ready-x/health.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(dict(properties=props)))
        return path


class GrantTests(Base):
    def test_parse_valid_and_trailing_newline(self):
        self.assertEqual(cycle_mod.parse_grant_line(self.line()), (self.sha, 30, 24))
        self.assertEqual(cycle_mod.parse_grant_line(self.line(1, 1) + '\n'), (self.sha, 1, 1))

    def test_parse_rejects_edge_cases(self):
        bad = [self.line(31, 24), self.line(30, 25), self.line(0, 1), self.line(1, 0),
               self.line(sha=self.sha.upper()), self.line(sha=self.sha[:63]),
               ' ' + self.line(), self.line() + ' ', self.line() + '\n\n', self.line().replace('V1', 'V2'),
               self.line().replace(' 30d', ' 030d'), self.line().replace('  ', ' ').replace(' 30d', '  30d'),
               self.line().replace('24/day', '24/days'), self.line().lower(), self.line() + '\r', '', None, 5]
        for line in bad:
            with self.subTest(line=line), self.assertRaises(Refused):
                cycle_mod.parse_grant_line(line)

    def test_record_binds_runbook_and_expiry(self):
        c = self.cycle()
        value = c.record_grant(self.line(2, 3))
        self.assertEqual(value['runbook']['sha256'], self.sha)
        self.assertEqual(value['expires_unix'], self.clock.now + 2 * 86400)
        self.assertTrue(c.grant_state()['valid'])
        self.assertEqual(oct((self.state / 'grant.json').stat().st_mode & 0o777), '0o400')

    def test_record_refuses_sha_mismatch_and_absent_runbook(self):
        with self.assertRaises(Refused):
            self.cycle().record_grant(self.line(sha='0' * 64))
        self.runbook.unlink()
        with self.assertRaises(Refused):
            self.cycle().record_grant(self.line())
        self.assertFalse((self.state / 'grant.json').exists())

    def test_active_grant_not_replaced_expired_rotated(self):
        c = self.cycle()
        c.record_grant(self.line(1, 1))
        with self.assertRaises(Refused):
            c.record_grant(self.line(2, 2))
        self.clock.now += 86400
        self.assertEqual(c.grant_state()['reason'], 'GRANT_EXPIRED')
        c.record_grant(self.line(2, 2))
        self.assertEqual(len(list((self.state / 'grants').iterdir())), 1)
        self.assertEqual(c.grant_state()['grant']['runs_per_day'], 2)

    def test_runbook_change_and_tamper_invalidate(self):
        c = self.cycle()
        c.record_grant(self.line())
        self.runbook.write_text('# changed\n')
        self.assertEqual(c.grant_state()['reason'], 'RUNBOOK_SHA_MISMATCH')
        self.runbook.write_text('# runbook\n')
        path = self.state / 'grant.json'
        value = json.loads(path.read_text())
        value['days'] = 29
        os.chmod(path, 0o600)
        path.write_text(json.dumps(value))
        self.assertEqual(c.grant_state()['reason'], 'GRANT_RECORD_INVALID')
        self.clock.now -= 10
        value['days'] = 30
        path.write_text(json.dumps(value))
        self.assertEqual(c.grant_state()['reason'], 'CLOCK_BEFORE_GRANT')


class LeaseTests(Base):
    def test_take_renew_refuse_release(self):
        c = self.cycle()
        self.assertEqual(c.take('claude', 's1', pid=1)['generation'], 1)
        self.assertEqual(c.take('claude', 's1', pid=1)['generation'], 1)
        with self.assertRaises(Refused):
            c.take('codex', 'g1', pid=1)
        with self.assertRaises(Refused):
            c.heartbeat('codex', 'g1')
        c.release('claude', 's1')
        self.assertEqual(c.take('codex', 'g1', pid=1)['generation'], 2)

    def test_stale_boundary_and_takeover_without_effect(self):
        c = self.cycle()
        c.take('claude', 's1', pid=1)
        self.clock.now += cycle_mod.STALE_SECONDS
        with self.assertRaises(Refused):
            c.take('codex', 'g1', pid=1)
        self.clock.now += 1
        lease = c.take('codex', 'g1', pid=1)
        self.assertEqual(lease['previous_owner']['driver'], 'claude')
        with self.assertRaises(Refused):
            c.heartbeat('claude', 's1')
        rows, _ = c.log_rows()
        self.assertEqual(rows[-1]['result'], 'TAKEN_STALE')

    def test_stale_takeover_refused_with_open_effect(self):
        c = self.cycle()
        c.take('claude', 's1', pid=1)
        c.set_effect('claude', 's1', dict(run_id='cyc-x', base='/nonexistent', task='/nonexistent/task-1/task.json'))
        with self.assertRaises(Refused):
            c.release('claude', 's1')
        self.clock.now += cycle_mod.STALE_SECONDS + 1
        with self.assertRaisesRegex(Refused, 'cycle recover'):
            c.take('codex', 'g1', pid=1)
        self.assertEqual(c.read_lease()['owner']['driver'], 'claude')

    def test_recover_takes_stale_lease_and_closes_via_original_owner(self):
        task = self.dispatch('s22plus-x-attended-h0-20261208-1', self.clock.now, transfers=1)
        adapter = FakeAdapter(state='CLOSED_BY_ORIGINAL_OWNER')
        c = self.cycle(adapter=adapter)
        c.take('claude', 's1', pid=1)
        c.set_effect('claude', 's1', dict(run_id='cyc-x', base=str(task.parents[1]), task=str(task)))
        with self.assertRaises(Refused):
            c.recover('codex', 'g1', pid=1)          # live heartbeat: holder owns recovery
        self.clock.now += cycle_mod.STALE_SECONDS + 1
        result = c.recover('codex', 'g1', pid=1)
        self.assertEqual(result['run_id'], 'cyc-x')
        lease = c.read_lease()
        self.assertIsNone(lease['open_effect'])
        self.assertEqual(lease['owner']['driver'], 'codex')
        self.assertEqual(adapter.recovered, [])

    def test_recover_uncertain_dispatch_goes_through_not_wired_route(self):
        task = self.dispatch('s22plus-x-attended-h0-20261208-1', self.clock.now)
        c = self.cycle(adapter=FakeAdapter(state='DISPATCH_UNCERTAIN', wired_recover=False))
        c.take('claude', 's1', pid=1)
        c.set_effect('claude', 's1', dict(run_id='cyc-x', base=str(task.parents[1]), task=str(task)))
        with self.assertRaises(NotWired):
            c.recover('claude', 's1', pid=1)
        self.assertIsNotNone(c.read_lease()['open_effect'])

    def _race(self, prep_stale):
        if prep_stale:
            c = self.cycle(clock=time.time)
            c.take('claude', 'old', pid=1)
            path = self.state / 'lease.json'
            value = json.loads(path.read_text())
            value['heartbeat_unix'] -= cycle_mod.STALE_SECONDS + 60
            cycle_mod.atomic_replace(path, value)
        argv = [sys.executable, str(SOURCE), '--root', str(self.root), '--state', str(self.state),
                '--runbook', str(self.runbook), 'lease', 'take']
        procs = [subprocess.Popen(argv + ['--driver', 'codex' if i % 2 else 'claude', '--session', 'r%d' % i],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) for i in range(12)]
        codes = [p.wait(60) for p in procs]
        for p in procs:
            p.stdout.close()
            p.stderr.close()
        return codes

    def test_concurrent_take_has_one_winner(self):
        codes = self._race(False)
        self.assertEqual(codes.count(0), 1, codes)
        self.assertEqual(codes.count(2), 11, codes)
        self.assertEqual(self.cycle(clock=time.time).read_lease()['generation'], 1)

    def test_concurrent_stale_takeover_has_one_winner(self):
        codes = self._race(True)
        self.assertEqual(codes.count(0), 1, codes)
        lease = self.cycle(clock=time.time).read_lease()
        self.assertEqual(lease['generation'], 2)
        self.assertEqual(lease['previous_owner']['session'], 'old')


class DailyCapTests(Base):
    def setUp(self):
        super().setUp()
        self._tz = os.environ.get('TZ')
        os.environ['TZ'] = 'Asia/Seoul'
        time.tzset()
        self.midnight = time.mktime((2026, 12, 8, 0, 0, 0, 0, 0, -1))

    def tearDown(self):
        if self._tz is None:
            os.environ.pop('TZ', None)
        else:
            os.environ['TZ'] = self._tz
        time.tzset()
        super().tearDown()

    def test_midnight_boundary(self):
        c = self.cycle()
        self.dispatch('s22plus-a-attended-h0-20261207-1', self.midnight - 1, transfers=1)
        self.dispatch('s22plus-b-attended-h0-20261208-1', self.midnight, transfers=1)
        self.dispatch('s22plus-c-attended-h0-20261208-2', self.midnight + 60)        # unclosed counts one
        self.dispatch('s22plus-d-attended-h0-20261208-3', self.midnight + 90, transfers=0)
        self.assertEqual(c.transfers_today(self.midnight - 0.5)[0], 3)              # yesterday's view: a + later rows
        self.assertEqual(c.transfers_today(self.midnight + 120)[0], 2)
        self.assertEqual(c.transfers_today(self.midnight + 86400)[0], 0)

    def test_log_dispatch_rows_count_and_dedupe(self):
        self.clock.now = self.midnight + 5
        c = self.cycle()
        task = self.dispatch('s22plus-b-attended-h0-20261208-1', self.midnight + 1, transfers=1)
        c.log('dispatch', 'STARTED', run_id='r1', detail=dict(task=str(task)))
        c.log('dispatch', 'STARTED', run_id='r2', detail=dict(task='/elsewhere/task.json'))
        self.assertEqual(c.transfers_today(self.midnight + 10)[0], 2)

    def test_run_gate_refuses_at_cap_and_reopens_after_midnight(self):
        self.clock.now = self.midnight - 3600
        c = self.cycle()
        c.record_grant(self.line(2, 1))
        c.take('claude', 's1', pid=1)
        self.health(debug_level='0x4f4c', battery_temp_decic='280')
        self.dispatch('s22plus-a-attended-h0-20261207-1', self.midnight - 60, transfers=1)
        with self.assertRaisesRegex(Refused, 'daily cap'):
            c.run_gates('claude', 's1', now=self.clock.now)
        self.clock.now = self.midnight + 1
        c.heartbeat('claude', 's1')
        self.assertEqual(c.run_gates('claude', 's1', now=self.clock.now)['runs_per_day'], 1)


class LogTests(Base):
    def test_fsync_per_line_and_fields(self):
        c = self.cycle()
        real = os.fsync
        calls = []

        def spy(fd):
            calls.append(stat.S_ISREG(os.fstat(fd).st_mode))
            return real(fd)
        with mock.patch.object(cycle_mod.os, 'fsync', side_effect=spy):
            for i in range(5):
                c.log('step', 'OK', driver='claude', run_id='r', detail=dict(i=i))
        self.assertEqual(calls.count(True), 5)      # one data fsync per appended line
        rows, torn = c.log_rows()
        self.assertEqual((len(rows), torn), (5, 0))
        self.assertEqual(set(rows[0]), {'schema', 'time', 'unix', 'driver', 'run_id', 'step', 'result', 'detail'})

    def test_torn_tail_isolated(self):
        c = self.cycle()
        c.log('a', 'OK')
        with open(self.state / 'cycle-log.jsonl', 'ab') as stream:
            stream.write(b'{"schema":"s22plus-autonomous-cycle-log-v1","ti')
        c.log('b', 'OK')
        rows, torn = c.log_rows()
        self.assertEqual([r['step'] for r in rows], ['a', 'b'])
        self.assertEqual(torn, 1)

    def test_concurrent_appends(self):
        argv = [sys.executable, str(SOURCE), '--root', str(self.root), '--state', str(self.state),
                'note', '--driver', 'claude', '--session', 's', '--step', 'x', '--result', 'OK']
        self.cycle().ensure_state()
        procs = [subprocess.Popen(argv + ['--run-id', 'p%d' % i], stdout=subprocess.DEVNULL) for i in range(16)]
        self.assertEqual([p.wait(60) for p in procs], [0] * 16)
        rows, torn = self.cycle().log_rows()
        self.assertEqual((len(rows), torn), (16, 0))
        self.assertEqual(sorted(r['run_id'] for r in rows), sorted('p%d' % i for i in range(16)))


class FakeAdapter:
    def __init__(self, state='PROCESS_EXITED', wired=True, wired_recover=True, health=None, cycle=None):
        self.state, self.wired, self.wired_recover, self.health = state, wired, wired_recover, health
        self.cycle = cycle
        self.started, self.recovered = [], []

    def readiness(self, base):
        return self.health

    def start(self, base, approval):
        lease = self.cycle.read_lease()
        rows, _ = self.cycle.log_rows()
        assert lease['open_effect'] is not None, 'effect must be durable before start'
        assert rows[-1]['step'] == 'dispatch' and rows[-1]['result'] == 'STARTED'
        self.started.append(base)
        if self.state == 'RAISE':
            raise RuntimeError('spawn failed after intent')
        return dict(dispatched=True)

    def wait(self, base):
        return dict(state=self.state)

    def dispatch_state(self, base):
        return dict(state=self.state)

    def recover(self, base, state):
        if not self.wired_recover:
            raise NotWired('fake not wired')
        self.recovered.append(base)


class FakeH0:
    def __init__(self, test):
        self.test = test
        self.closed_state = 'ANDROID_CLOSED_HEALTHY'

    def prepare(self, image, retained, output):
        output.mkdir(parents=True)
        task = records.publish(output / 'task.json', dict(review=dict(path='x', sha256='0' * 64, size=1)))
        records.publish(output / 'proposal.json', dict(task=task))
        return task

    def connector_preparation(self, base, task_pin, preceding):
        return cycle_mod.H0Backend(self.test.root).connector_preparation(base, task_pin, preceding)

    def close(self, task):
        (task.parent / 'closed.json').write_text(json.dumps(dict(
            terminal_state=self.closed_state, scientific_status='FAKE', original_N_transfers_total=1)))

    def step(self, step, candidate_dir, attempt):
        return cycle_mod.H0Backend(self.test.root).step(step, candidate_dir, attempt)


class CandidateMixin:
    def candidate(self, *, ap_members=(('boot.img.lz4', b'boot'),), init=b'init', modules=(('m/good.ko', ko('good_mod')),),
                  steps=None, reviewed=None):
        folder = self.root / 'workspace/private/outputs/cand'
        folder.mkdir(parents=True, exist_ok=True)
        ap = folder / 'AP.tar.md5'
        sha = ap_tar(ap, ap_members)
        (folder / 'init').write_bytes(init)
        (folder / 'initramfs.cpio.gz').write_bytes(cpio([('init', init), *modules]))
        (folder / 'odin.json').write_text(json.dumps(dict(status='ODIN_ACCEPTED_AP_NO_DEVICE', device_actions=0,
                                                          ap=dict(sha256=sha))))
        ok = [sys.executable, '-c', 'pass']
        if steps is None:
            steps = [dict(name='tests', **{'class': 'h0'}, argv=ok), dict(name='vm', **{'class': 'vm'}, argv=ok),
                     dict(name='odin', **{'class': 'odin'}, argv=ok),
                     dict(name='seal', **{'class': 'seal'}, argv=[sys.executable, '-c',
                          'import json;json.dump({"ap":{"sha256":"%s"}},open("delivery.json","w"))' % sha])]
        preceding = self.outputs / 'prev/task-1/closed.json'
        preceding.parent.mkdir(parents=True, exist_ok=True)
        if not preceding.exists():
            preceding.write_text('{"terminal_state":"ANDROID_CLOSED_HEALTHY"}')
        manifest = dict(schema='s22plus-cycle-candidate-v1', candidate_id='c1', ap='AP.tar.md5', ap_sha256=sha,
                        init='init', initramfs='initramfs.cpio.gz', odin_result='odin.json',
                        seal_result='delivery.json', steps=steps, reviewed_files=reviewed or {},
                        task=dict(image='img.json', retained_task='prev.json',
                                  owner=str(self.outputs / 's22plus-cyc-attended-h0-20261208-1'),
                                  preceding_closed=str(preceding)))
        (folder / 'cycle-candidate.json').write_text(json.dumps(manifest))
        return folder


class DenyQualifyTests(CandidateMixin, Base):
    def test_clean_candidate_passes_mechanical(self):
        deny = self.cycle().denycheck(self.candidate())
        self.assertEqual(deny['status'], 'PASS_MECHANICAL')
        self.assertEqual(set(deny['mechanical']), {'payload_only_boot', 'block_references', 'module_allowlist'})
        self.assertIn('panel', deny['needs_review'])

    def test_extra_payload_fails(self):
        deny = self.cycle().denycheck(self.candidate(ap_members=(('boot.img.lz4', b'b'), ('vbmeta.img', b'v'))))
        self.assertEqual(deny['failed'], ['payload_only_boot'])

    def test_block_reference_fails_unless_reviewed_by_sha(self):
        init = b'open("/dev/block/by-name/efs")'
        self.assertIn('block_references', self.cycle().denycheck(self.candidate(init=init))['failed'])
        reviewed = dict(init=dict(sha256=hashlib.sha256(init).hexdigest(), reason='fixture'))
        self.assertEqual(self.cycle().denycheck(self.candidate(init=init, reviewed=reviewed))['status'], 'PASS_MECHANICAL')

    def test_module_outside_allowlist_fails_even_embedded(self):
        deny = self.cycle().denycheck(self.candidate(init=b'x' + ko('evil_mod')))
        self.assertEqual(deny['failed'], ['module_allowlist'])
        self.assertIn('evil_mod', json.dumps(deny))

    def test_qualify_pass_then_ap_change_invalidates(self):
        c = self.cycle()
        folder = self.candidate()
        self.assertEqual(c.qualify(folder)['status'], 'PASS')
        manifest = c.manifest(folder)
        self.assertEqual(c.latest_qualification(manifest)['attempt'], 1)
        (folder / 'AP.tar.md5').write_bytes(b'changed')
        with self.assertRaises(Refused):
            c.latest_qualification(manifest)

    def test_missing_tap_is_incomplete_and_unsealed(self):
        self.tap.unlink()
        value = self.cycle().qualify(self.candidate())
        self.assertEqual(value['status'], 'INCOMPLETE')
        self.assertEqual(value['steps'][-1]['result'], 'NOT_RUN')

    def test_failing_step_fails(self):
        ok = [sys.executable, '-c', 'pass']
        steps = [dict(name='tests', **{'class': 'h0'}, argv=[sys.executable, '-c', 'raise SystemExit(1)']),
                 dict(name='vm', **{'class': 'vm'}, argv=ok), dict(name='odin', **{'class': 'odin'}, argv=ok),
                 dict(name='seal', **{'class': 'seal'}, argv=ok)]
        self.assertEqual(self.cycle().qualify(self.candidate(steps=steps))['status'], 'FAIL')

    def test_device_tool_steps_refused(self):
        ok = [sys.executable, '-c', 'pass']
        for bad in (dict(name='adb', **{'class': 'h0'}, argv=['/usr/bin/adb', 'devices']),
                    dict(name='odin', **{'class': 'odin'}, argv=['/usr/bin/bwrap', '--unshare-all', '/usr/bin/odin4']),
                    dict(name='odin', **{'class': 'odin'}, argv=['/usr/bin/odin4', '-l'])):
            steps = [bad, *(dict(name=c, **{'class': c}, argv=ok) for c in ('h0', 'vm', 'odin', 'seal'))]
            with self.subTest(step=bad), self.assertRaises(Refused):
                self.cycle().qualify(self.candidate(steps=steps))


class RunTests(CandidateMixin, Base):
    def ready(self, c, folder=None):
        c.record_grant(self.line())
        c.take('claude', 's1', pid=1)
        self.health(debug_level='0x4f4c', battery_temp_decic='300')
        folder = folder or self.candidate()
        self.assertEqual(c.qualify(folder)['status'], 'PASS')
        return folder

    def test_gates(self):
        c = self.cycle()
        folder = self.candidate()
        with self.assertRaisesRegex(Refused, 'lease'):
            c.run(folder, 'claude', 's1')
        c.take('claude', 's1', pid=1)
        with self.assertRaisesRegex(Refused, 'grant invalid'):
            c.run(folder, 'claude', 's1')
        c.record_grant(self.line())
        with self.assertRaisesRegex(Refused, 'NO_HEALTH_READ'):
            c.run(folder, 'claude', 's1')
        self.health('h1', battery_temp_decic='300')
        with self.assertRaisesRegex(Refused, 'DEBUG_LEVEL_NOT_RECORDED'):
            c.run(folder, 'claude', 's1')
        self.health('h2', debug_level='0x4948', battery_temp_decic='300')
        os.utime(self.outputs / 'h2/task-1/ready-x/health.json', (time.time() + 5,) * 2)
        with self.assertRaisesRegex(Refused, 'DEBUG_LEVEL_NOT_LOW'):
            c.run(folder, 'claude', 's1')
        self.health('h3', debug_level='0x4f4c', battery_temp_decic='520')
        os.utime(self.outputs / 'h3/task-1/ready-x/health.json', (time.time() + 10,) * 2)
        with self.assertRaisesRegex(Refused, 'BATTERY_TEMP_OUT_OF_RANGE'):
            c.run(folder, 'claude', 's1')

    def test_not_wired_refuses_before_any_effect(self):
        c = self.cycle(h0=FakeH0(self))
        folder = self.ready(c)
        with self.assertRaises(NotWired):
            c.run(folder, 'claude', 's1')
        self.assertIsNone(c.read_lease()['open_effect'])
        rows, _ = c.log_rows()
        self.assertFalse([r for r in rows if r['step'] in ('dispatch', 'run-start', 'prepare')])
        result = c.run(folder, 'claude', 's1', prepare_only=True)
        self.assertFalse(result['dispatched'])
        self.assertIsNone(c.read_lease()['open_effect'])

    def test_wired_fake_run_then_close(self):
        adapter = FakeAdapter(health=None)
        c = self.cycle(adapter=adapter, h0=FakeH0(self))
        adapter.cycle = c
        folder = self.ready(c)
        adapter.health = self.health('fresh', debug_level='0x4f4c', battery_temp_decic='310')
        result = c.run(folder, 'claude', 's1')
        self.assertTrue(result['dispatched'])
        self.assertTrue((Path(c.read_lease()['open_effect']['base']) / 'session-approval.json').exists())
        with self.assertRaises(Refused):
            c.run(folder, 'claude', 's1')                 # effect open: no second run
        closed = c.close('claude', 's1')
        self.assertEqual(closed['scientific_status'], 'FAKE')
        self.assertIsNone(c.read_lease()['open_effect'])
        self.assertEqual(c.transfers_today()[0], 1)

    def test_unhealthy_close_is_stop_and_effect_stays(self):
        adapter = FakeAdapter()
        h0 = FakeH0(self)
        c = self.cycle(adapter=adapter, h0=h0)
        adapter.cycle = c
        folder = self.ready(c)
        adapter.health = self.health('fresh', debug_level='0x4f4c', battery_temp_decic='310')
        c.run(folder, 'claude', 's1')
        h0.closed_state = 'RECOVERY_REQUIRED'
        with self.assertRaises(Stop):
            c.close('claude', 's1')
        self.assertIsNotNone(c.read_lease()['open_effect'])

    def test_start_error_keeps_effect_open(self):
        adapter = FakeAdapter(state='RAISE')
        c = self.cycle(adapter=adapter, h0=FakeH0(self))
        adapter.cycle = c
        folder = self.ready(c)
        adapter.health = self.health('fresh', debug_level='0x4f4c', battery_temp_decic='310')
        with self.assertRaises(RuntimeError):
            c.run(folder, 'claude', 's1')
        self.assertIsNotNone(c.read_lease()['open_effect'])
        self.clock.now += cycle_mod.STALE_SECONDS + 1
        with self.assertRaisesRegex(Refused, 'cycle recover'):
            c.take('codex', 'g1', pid=1)

    def test_status_shape(self):
        c = self.cycle()
        c.record_grant(self.line(30, 24))
        c.take('codex', 'g1', pid=1)
        value = c.status()
        self.assertEqual(value['lease']['state'], 'HELD')
        self.assertEqual(value['remaining_runs_today'], 24)
        self.assertFalse(value['adapter_wired'])
        self.assertIn('lease=HELD(codex/g1)', value['human'])


if __name__ == '__main__':
    unittest.main()
