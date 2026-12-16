"""Host-only tests for the S22+ autonomous `cycle` CLI. No device path is touched:
device steps use fakes, qualification steps are local python subprocesses."""
import gzip
import hashlib
import importlib.util
import io
import json
import os
import stat
import struct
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
REAL_W3_QUALIFIED = cycle_mod.w3_qualified
import s22plus_boot_verify as bv  # noqa: E402  (on sys.path through the cycle module)


class Clock:
    def __init__(self, now):
        self.now = float(now)

    def __call__(self):
        return self.now


def cpio_raw(members):
    """One newc archive; a member is (name, data) or (name, data, mode, (rdevmajor, rdevminor))."""
    parts = []
    for i, member in enumerate([*members, ('TRAILER!!!', b'')], 1):
        name, data = member[:2]
        mode = member[2] if len(member) > 2 else 0o100644
        rdev = member[3] if len(member) > 3 else (0, 0)
        n = name.encode() + b'\0'
        hdr = b'070701' + ''.join('%08x' % v for v in (i, mode, 0, 0, 1, 0, len(data), 0, 0, rdev[0], rdev[1],
                                                         len(n), 0)).encode() + n
        parts += [hdr, bytes(-len(hdr) % 4), data, bytes(-len(data) % 4)]
    return b''.join(parts)


def cpio(members):
    return gzip.compress(cpio_raw(members), mtime=0)


def ko(name, body=b''):
    """A minimal relocatable AArch64 ELF module carrying vermagic= and name= modinfo."""
    payload = b'\0vermagic=6.19 SMP\0' + b'\0name=' + name.encode() + b'\0' + body
    shoff = 64 + len(payload) + (-(64 + len(payload)) % 8)
    header = bytearray(64)
    header[:7] = b'\x7fELF\x02\x01\x01'
    struct.pack_into('<HHI', header, 16, 1, 183, 1)
    struct.pack_into('<Q', header, 40, shoff)
    struct.pack_into('<HHHHHH', header, 52, 64, 0, 0, 64, 1, 0)
    return bytes(header) + payload + bytes(shoff - 64 - len(payload)) + bytes(64)


def kernel_image(config):
    if config is None:
        return b'MZ-fixture-arm64-Image without config' + b'\x11' * 64
    return b'MZ-fixture-arm64-Image' + b'IKCFG_ST' + gzip.compress(config.encode(), mtime=0) + b'IKCFG_ED' + b'\x11' * 64


def lz4_frame(data):
    desc = bytes([0x60, 0x70])
    out = b'\x04\x22\x4d\x18' + desc + bytes([(bv.xxh32(desc) >> 8) & 0xFF])
    for i in range(0, len(data), 4 << 20):
        block = data[i:i + (4 << 20)]
        out += struct.pack('<I', len(block) | 0x80000000) + block
    return out + bytes(4)


def boot_v4(kernel, ramdisk):
    header = bytearray(4096)
    header[:8] = b'ANDROID!'
    struct.pack_into('<4I', header, 8, len(kernel), len(ramdisk), 0, 1584)
    struct.pack_into('<I', header, 40, 4)
    body = bytes(header) + kernel + bytes(-len(kernel) % 4096) + ramdisk + bytes(-len(ramdisk) % 4096)
    return body


def ap_tar(path, members=None, *, boot=None):
    """AP.tar.md5: USTAR members plus the Odin MD5 trailer."""
    members = members if members is not None else (('boot.img.lz4', lz4_frame(boot)),)
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w', format=tarfile.USTAR_FORMAT) as archive:
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o644
            archive.addfile(info, io.BytesIO(data))
    data = stream.getvalue()
    path.write_bytes(data + hashlib.md5(data).hexdigest().encode() + b'  AP.tar\n')
    return hashlib.sha256(path.read_bytes()).hexdigest()


REVIEWER = '''import json, sys
verdict, prompt = sys.argv[1], sys.argv[2]
classes, modules, section = {}, {}, None
for line in prompt.splitlines():
    if line.startswith('For each class'):
        section = 'c'
    elif line.startswith('Unknown modules'):
        section = 'm'
    elif line.startswith('  - ') and section == 'c':
        classes[line[4:].split(':', 1)[0]] = dict(verdict=verdict, reason='fixture')
    elif line.startswith('  - ') and section == 'm':
        modules[line[4:]] = dict(verdict=verdict, reason='fixture')
    else:
        section = None
body = dict(verdict=verdict, classes=classes, unknown_modules=modules)
print(json.dumps(dict(response='fixture review\\n```json\\n%s\\n```\\n' % json.dumps(body))))
'''
BASE_CONFIG = 'CONFIG_WATCHDOG=y\nCONFIG_NVMEM_QCOM_QFPROM=y\n# CONFIG_SCSI_UFSHCD is not set\n'


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / 'workspace/private/outputs').mkdir(parents=True)
        self.outputs = self.root / 'workspace/private/outputs'
        self.runbook = self.root / cycle_mod.RUNBOOK
        self.runbook.parent.mkdir(parents=True)
        self.runbook.write_text('# runbook\n')
        self.sha = hashlib.sha256(self.runbook.read_bytes()).hexdigest()
        self.state = self.root / 'workspace/private/outputs/s22plus-autonomous-session-v1'
        self.allowlist = self.root / 'allow.json'
        known = {name: dict(role='fixture', sha256=[hashlib.sha256(ko(name)).hexdigest()])
                 for name in ('good_mod', 'g0q_wdt_lifecycle', 'gunyah_wdt')}
        self.allowlist.write_text(json.dumps(dict(schema='s22plus-autonomous-module-allowlist-v1', modules=known)))
        patches = [mock.patch.object(cycle_mod, 'WATCHDOG_MODULES', {
            name: frozenset({hashlib.sha256(ko(name)).hexdigest()}) for name in ('g0q_wdt_lifecycle', 'gunyah_wdt')}),
                   mock.patch.object(cycle_mod, 'w3_qualified', return_value=dict(path='w3', sha256='0' * 64, size=1))]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        base = self.root / 'base'
        base.mkdir()
        (base / 'Image').write_bytes(kernel_image(BASE_CONFIG))
        (base / 'dtb').write_bytes(b'\xd0\x0d\xfe\xed base dtb ufshc@1d84000')
        self.base_ramdisk = lz4_frame(cpio_raw([('init', b'magisk-init')]))
        self.base = dict(kernel=dict(path=str(base / 'Image'), sha256=hashlib.sha256((base / 'Image').read_bytes()).hexdigest()),
                         dtb=dict(path=str(base / 'dtb'), sha256=hashlib.sha256((base / 'dtb').read_bytes()).hexdigest()),
                         boot_ramdisk_sha256=hashlib.sha256(self.base_ramdisk).hexdigest())
        self.reviewer_script = self.root / 'reviewer.py'
        self.reviewer_script.write_text(REVIEWER)
        self.tap = self.root / 'tap'
        self.tap.write_text('')
        entry = self.root / cycle_mod.TERMINAL_ENTRY
        entry.parent.mkdir(parents=True)
        entry.write_text('# fixture terminal entry\n')
        self.contract = self.root / cycle_mod.TARGET_CONTRACT
        self.contract.parent.mkdir(parents=True, exist_ok=True)
        self.contract.write_text('# target\n\n### Autonomous S22+ research session V1\n\nfixture\n')
        self.clock = Clock(1796600000)

    def tearDown(self):
        self.tmp.cleanup()

    def cycle(self, **kw):
        kw.setdefault('clock', self.clock)
        kw.setdefault('contract', self.contract)
        kw.setdefault('base', self.base)
        kw.setdefault('tty', lambda: '/dev/pts/fixture')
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
        """A session property record as session readiness writes it beside health.json."""
        path = self.outputs / name / 'task-1/ready-x/session-properties.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(dict(props, schema='s22plus-session-properties-v1')))
        return path


class ProductionModuleTests(unittest.TestCase):
    def test_session_pins_use_the_closed_lifecycle_registrar(self):
        modules = cycle_mod.WATCHDOG_MODULES
        known = cycle_mod.Cycle(ROOT).known_modules()
        self.assertEqual(set(modules), {'g0q_wdt_lifecycle', 'gunyah_wdt'})
        self.assertEqual(modules['g0q_wdt_lifecycle'],
                         {'a70a96a4a3bbca77b18c0fb3b46f14252bc80e05ceeba3b3e962139d87025295'})
        for name, pins in modules.items():
            self.assertEqual(set(known[name]), pins)
        self.assertNotIn('g0q_gunyah_wdt_reg', known)


class GrantTests(Base):
    def test_parse_valid_and_trailing_newline(self):
        for limit in (24, 25, 95, 96):
            with self.subTest(limit=limit):
                self.assertEqual(cycle_mod.parse_grant_line(self.line(30, limit)), (self.sha, 30, limit))
        self.assertEqual(cycle_mod.parse_grant_line(self.line(1, 1) + '\n'), (self.sha, 1, 1))

    def test_parse_rejects_edge_cases(self):
        bad = [self.line(31, 96), self.line(30, 97), self.line(1, 99), self.line(1, 100),
               self.line(0, 1), self.line(1, 0), self.line().replace('24/day', '024/day'),
               self.line(sha=self.sha.upper()), self.line(sha=self.sha[:63]),
               ' ' + self.line(), self.line() + ' ', self.line() + '\n\n', self.line().replace('V1', 'V2'),
               self.line().replace(' 30d', ' 030d'), self.line().replace('  ', ' ').replace(' 30d', '  30d'),
               self.line().replace('24/day', '24/days'), self.line().lower(), self.line() + '\r', '', None, 5]
        for line in bad:
            with self.subTest(line=line), self.assertRaises(Refused):
                cycle_mod.parse_grant_line(line)

    def test_read_operator_line_on_nonseekable_terminal(self):
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)

        def test_tty(path, *args, **kwargs):
            self.assertEqual(path, '/dev/tty')
            return open(os.ttyname(slave), *args, **kwargs)

        os.write(master, b'fixture only\n')
        with mock.patch.object(cycle_mod, 'open', test_tty, create=True):
            self.assertEqual(cycle_mod.read_operator_line(), 'fixture only\n')
        os.set_blocking(master, False)
        self.assertIn(b'Type the exact session grant line', os.read(master, 512))

    def test_operator_gate_refuses_non_tty_and_driver_environments(self):
        with mock.patch.object(sys, 'stdin') as stdin:
            stdin.isatty.return_value = False
            with self.assertRaisesRegex(Refused, 'interactive terminal'):
                cycle_mod.operator_tty()
            stdin.isatty.return_value = True
            for key in cycle_mod.DRIVER_ENVIRONMENT:
                with self.subTest(key=key), mock.patch.dict(os.environ, {key: '1'}, clear=True):
                    with self.assertRaisesRegex(Refused, 'driver environment'):
                        cycle_mod.operator_tty()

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

    def test_96th_run_is_last_including_attended_transfers_and_pending_intent(self):
        self.clock.now = self.midnight + 3600
        c = self.cycle()
        c.record_grant(self.line(30, 96))
        c.take('codex', 'cap', pid=1)
        self.health(debug_level='0x4f4c', battery_temp_decic=280)
        for i in range(95):
            self.dispatch(f's22plus-attended-h0-{i}', self.midnight + i, transfers=1)
        self.assertEqual(c.status()['remaining_runs_today'], 1)
        self.assertEqual(c.run_gates('codex', 'cap', now=self.clock.now)['runs_per_day'], 96)
        task = self.dispatch('s22plus-autonomous-run-h0-last', self.clock.now)
        c.log('dispatch', 'STARTED', run_id='last', detail=dict(task=str(task)))
        self.assertEqual(c.transfers_today()[0], 96)
        self.assertEqual(c.status()['remaining_runs_today'], 0)
        with self.assertRaisesRegex(Refused, 'daily cap reached'):
            c.run_gates('codex', 'cap', now=self.clock.now)

    def test_run_gate_refuses_at_cap_and_reopens_after_midnight(self):
        self.clock.now = self.midnight - 3600
        c = self.cycle()
        c.record_grant(self.line(2, 1))
        c.take('claude', 's1', pid=1)
        self.health(debug_level='0x4f4c', battery_temp_decic=280)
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
        self.started, self.recovered, self.validated = [], [], []

    def readiness(self, base, tick=None):
        if tick is not None:
            tick()
        return self.health

    def start(self, base, approval):
        lease = self.cycle.read_lease()
        rows, _ = self.cycle.log_rows()
        assert lease['open_effect'] is not None, 'effect must be durable before start'
        assert rows[-1]['step'] == 'dispatch' and rows[-1]['result'] == 'STARTED'
        cycle_mod.validate_session_approval(self.cycle.root, base, state=self.cycle.state, now=self.cycle.clock())
        self.validated.append(True)
        self.started.append(base)
        if self.state in ('RAISE', 'NEVER'):
            raise RuntimeError('spawn failed')
        return dict(dispatched=True)

    def wait(self, base, tick=None):
        # A long backend wait: the clock passes the stale bound while the heartbeat callback runs.
        self.cycle.clock.now += cycle_mod.STALE_SECONDS + 60
        if tick is not None:
            tick()
        return dict(state=self.state)

    def dispatch_state(self, base):
        return dict(state='NOT_DISPATCHED' if self.state == 'NEVER' else self.state)

    busy = ()

    def any_running(self, base):
        return list(self.busy)

    def recover(self, base, state, tick=None, *, attended=False):
        if not self.wired_recover:
            raise NotWired('fake not wired')
        self.recovered.append(base)


class FakeH0:
    def __init__(self, test):
        self.test = test
        self.closed_state = 'ANDROID_CLOSED_HEALTHY'
        self.fail_close = False

    def prepare(self, image, retained, output):
        output.mkdir(parents=True)
        self.test.assertTrue(json.loads(Path(image).read_text())['schema'] == 's22plus-mainline-session-candidate-v1')
        task = records.publish(output / 'task.json', dict(review=dict(path='x', sha256='0' * 64, size=1)))
        records.publish(output / 'proposal.json', dict(task=task))
        return task

    def connector_preparation(self, base, task_pin, preceding):
        return cycle_mod.H0Backend(self.test.root).connector_preparation(base, task_pin, preceding)

    def close(self, task):
        if self.fail_close:
            (task.parent / 'closed.json').unlink(missing_ok=True)
            raise cycle_mod.CycleError('task tool close failed: no raw-proved original-A health')
        (task.parent / 'closed.json').write_text(json.dumps(dict(
            terminal_state=self.closed_state, scientific_status='FAKE', original_N_transfers_total=1)))

    def step(self, step, candidate_dir, attempt):
        return cycle_mod.H0Backend(self.test.root).step(step, candidate_dir, attempt)


class CandidateMixin:
    def reviewer(self, verdict='PASS', **changes):
        return dict(dict(family='fixture', model='fixture-1',
                         argv=[sys.executable, str(self.reviewer_script), verdict, '{prompt}']), **changes)

    def run_review(self, folder, verdict='PASS', driver='claude'):
        return self.cycle().review(folder, driver, reviewer=self.reviewer(verdict))

    def candidate(self, *, ap_members=None, init=b'init', modules=None, steps=None, reviewed=None, review=True,
                  initramfs=None, config=BASE_CONFIG + 'CONFIG_GUNYAH_WATCHDOG=m\n', manifest_init=None,
                  ramdisk=None, extra_kernel=b''):
        folder = self.root / 'workspace/private/outputs/cand'
        folder.mkdir(parents=True, exist_ok=True)
        if modules is None:
            modules = (('m/good.ko', ko('good_mod')), ('wdt/reg.ko', ko('g0q_wdt_lifecycle')),
                       ('wdt/driver.ko', ko('gunyah_wdt')))
        if initramfs is None:
            initramfs = cpio([('init', init), *modules])
        image = kernel_image(config)
        dtb = b'\xd0\x0d\xfe\xed candidate dtb ufshc@1d84000'
        kernel = b'LOADER' * 8 + image + bytes(16) + dtb + bytes(8) + initramfs + b'tail' + extra_kernel
        ap = folder / 'AP.tar.md5'
        sha = ap_tar(ap, ap_members, boot=boot_v4(kernel, self.base_ramdisk if ramdisk is None else ramdisk))
        (folder / 'init').write_bytes(init if manifest_init is None else manifest_init)
        (folder / 'initramfs.cpio.gz').write_bytes(initramfs)
        (folder / 'Image').write_bytes(image)
        (folder / 'dtb').write_bytes(dtb)
        (folder / 'src').mkdir(exist_ok=True)
        (folder / 'src/init.c').write_text('int main(void) { return 0; }\n')
        (folder / 'odin.json').write_text(json.dumps(dict(status='ODIN_ACCEPTED_AP_NO_DEVICE', device_actions=0,
                                                          ap=dict(sha256=sha))))
        ok = [sys.executable, '-c', 'pass']
        if steps is None:
            steps = [dict(name='tests', **{'class': 'h0'}, argv=ok), dict(name='vm', **{'class': 'vm'}, argv=ok),
                     dict(name='odin', **{'class': 'odin'}, argv=ok),
                     dict(name='seal', **{'class': 'seal'}, argv=[sys.executable, '-c',
                          'import json;json.dump({"ap":{"sha256":"%s","path":"AP","size":1},"member":{},'
                          '"runtime_sources":{},"variant":"SESSION","steps":None},open("delivery.json","w"))' % sha])]
        preceding = self.outputs / 's22plus-prev-attended-h0-20261207-1/task-1/closed.json'
        preceding.parent.mkdir(parents=True, exist_ok=True)
        if not preceding.exists():
            (preceding.parent / 'task.json').write_text('{}')
            preceding.write_text(json.dumps(dict(terminal_state='ANDROID_CLOSED_HEALTHY', original_A_transfers_total=1,
                                                 original_N_transfers_total=1,
                                                 task=dict(path=str(preceding.parent / 'task.json')))))
            os.utime(preceding, (self.clock.now - 3600,) * 2)
        manifest = dict(schema='s22plus-cycle-candidate-v1', candidate_id='c1', ap='AP.tar.md5', ap_sha256=sha,
                        init='init', initramfs='initramfs.cpio.gz', kernel='Image', dtb='dtb', sources=['src'],
                        odin_result='odin.json', seal_result='delivery.json', steps=steps, reviewed_files=reviewed or {})
        (folder / 'cycle-candidate.json').write_text(json.dumps(manifest))
        (folder / 'denylist-review.json').unlink(missing_ok=True)
        if review:
            try:
                self.run_review(folder)
            except Refused:
                pass                # a mechanically failing candidate gets no review
        return folder


class DenyQualifyTests(CandidateMixin, Base):
    def test_clean_candidate_passes_with_recorded_review(self):
        deny = self.cycle().denycheck(self.candidate())
        self.assertEqual(deny['status'], 'PASS', deny['review_findings'])
        self.assertEqual(set(deny['mechanical']),
                         {'payload_only_boot', 'boot_binding', 'block_references', 'module_allowlist'})
        self.assertIn('storage_partitions', deny['review_required'])
        self.assertEqual(deny['review']['reviewer']['family'], 'fixture')
        storage = next(c for c in deny['classes'] if c['name'] == 'storage_partitions')['facts']
        self.assertIn('CONFIG_GUNYAH_WATCHDOG: n -> m', storage['config_diff'])
        self.assertIn('CONFIG_NVMEM_QCOM_QFPROM=y', storage['storage_config'])
        self.assertFalse(storage['dtb_matches_base'])

    def test_hand_written_or_changed_review_is_rejected(self):
        folder = self.candidate(review=False)
        self.assertEqual(self.cycle().denycheck(folder)['status'], 'BLOCKED_REVIEW_REQUIRED')
        sha = json.loads((folder / 'cycle-candidate.json').read_text())['ap_sha256']
        hand = dict(schema=cycle_mod.DENYLIST_REVIEW_SCHEMA, candidate_ap_sha256=sha, reviewer='me', independent=True,
                    verdict='PASS', classes={}, unknown_modules={})
        (folder / 'denylist-review.json').write_text(json.dumps(hand))
        self.assertEqual(self.cycle().denycheck(folder)['status'], 'BLOCKED_REVIEW_REQUIRED')
        self.assertEqual(self.run_review(folder)['result'], 'RECORDED')
        self.assertEqual(self.cycle().denycheck(folder)['status'], 'PASS')
        path = folder / 'denylist-review.json'
        value = json.loads(path.read_text())
        for change in (dict(verdict='BLOCK'), dict(recorded_by='me'), dict(candidate_ap_sha256='0' * 64)):
            with self.subTest(change=change):
                path.write_text(json.dumps(dict(value, **change)))
                self.assertEqual(self.cycle().denycheck(folder)['status'], 'BLOCKED_REVIEW_REQUIRED')
        path.write_text(json.dumps(value))
        self.assertEqual(self.cycle().denycheck(folder)['status'], 'PASS')
        (folder / 'src/init.c').write_text('int main(void) { return 1; }\n')     # sources changed after the review
        deny = self.cycle().denycheck(folder)
        self.assertEqual(deny['status'], 'BLOCKED_REVIEW_REQUIRED')
        self.assertIn('changed since the review', ' '.join(deny['review_findings']))

    def test_raw_output_and_log_bind_the_review(self):
        folder = self.candidate()
        value = json.loads((folder / 'denylist-review.json').read_text())
        stdout = Path(json.loads(Path(value['receipt']['path']).read_text())['stdout']['path'])
        stdout.chmod(0o600)
        stdout.write_text(stdout.read_text().replace('PASS', 'BLOCK'))
        self.assertEqual(self.cycle().denycheck(folder)['status'], 'BLOCKED_REVIEW_REQUIRED')

    def test_block_verdict_records_but_blocks(self):
        folder = self.candidate(review=False)
        self.assertEqual(self.run_review(folder, 'BLOCK')['verdict'], 'BLOCK')
        deny = self.cycle().denycheck(folder)
        self.assertEqual(deny['status'], 'BLOCKED_REVIEW_REQUIRED')
        self.assertIn("review verdict is 'BLOCK'", deny['review_findings'])

    def test_reviewer_family_is_never_a_driver(self):
        folder = self.candidate(review=False)
        for reviewer in (self.reviewer(family='claude'), self.reviewer(family='codex'),
                         self.reviewer(argv=['/usr/bin/claude', '-p', '{prompt}']),
                         self.reviewer(argv=['codex', 'exec', '{prompt}']), self.reviewer(model='gpt-5'),
                         self.reviewer(argv=[sys.executable, str(self.reviewer_script), 'PASS'])):
            with self.subTest(reviewer=reviewer), self.assertRaises(Refused):
                self.cycle().review(folder, 'claude', reviewer=reviewer)
        cycle_mod.check_reviewer(cycle_mod.DEFAULT_REVIEWER, 'claude')
        cycle_mod.check_reviewer(cycle_mod.DEFAULT_REVIEWER, 'codex')
        self.assertFalse((folder / 'denylist-review.json').exists())

    def test_unknown_module_needs_its_own_review(self):
        folder = self.candidate(init=b'x' + ko('new_mod'), review=False)
        deny = self.cycle().denycheck(folder)
        key = 'new_mod@' + hashlib.sha256(ko('new_mod')).hexdigest()
        self.assertEqual((deny['status'], deny['unknown_modules']), ('BLOCKED_REVIEW_REQUIRED', [key]))
        self.run_review(folder)
        review = json.loads((folder / 'denylist-review.json').read_text())
        self.assertEqual(set(review['unknown_modules']), {key})
        self.assertEqual(self.cycle().denycheck(folder)['status'], 'PASS')

    def test_known_name_with_changed_bytes_is_unknown(self):
        modules = (('m/good.ko', ko('good_mod', b'patched')), ('wdt/reg.ko', ko('g0q_wdt_lifecycle')),
                   ('wdt/driver.ko', ko('gunyah_wdt')))
        deny = self.cycle().denycheck(self.candidate(modules=modules, review=False))
        self.assertEqual(deny['unknown_modules'], ['good_mod@' + hashlib.sha256(ko('good_mod', b'patched')).hexdigest()])

    def test_watchdog_modules_are_required(self):
        deny = self.cycle().denycheck(self.candidate(modules=(('m/good.ko', ko('good_mod')),), review=False))
        self.assertEqual(deny['failed'], ['module_allowlist'])
        modules = (('wdt/reg.ko', ko('g0q_wdt_lifecycle', b'x')), ('wdt/driver.ko', ko('gunyah_wdt')))
        deny = self.cycle().denycheck(self.candidate(modules=modules, review=False))
        self.assertEqual(deny['failed'], ['module_allowlist'])

    def test_legacy_registrar_does_not_satisfy_the_session_requirement(self):
        modules = (('wdt/reg.ko', ko('g0q_gunyah_wdt_reg')), ('wdt/driver.ko', ko('gunyah_wdt')))
        deny = self.cycle().denycheck(self.candidate(modules=modules, review=False))
        self.assertEqual(deny['failed'], ['module_allowlist'])

    def test_extra_payload_fails(self):
        deny = self.cycle().denycheck(self.candidate(ap_members=(('boot.img.lz4', b'b'), ('vbmeta.img', b'v'))))
        self.assertIn('payload_only_boot', deny['failed'])
        self.assertEqual(deny['status'], 'FAIL')

    def test_flashed_payload_binds_the_manifest(self):
        deny = self.cycle().denycheck(self.candidate(manifest_init=b'other init', review=False))
        self.assertEqual(deny['failed'], ['boot_binding'])
        folder = self.candidate(review=False)
        (folder / 'dtb').write_bytes(b'\xd0\x0d\xfe\xed another dtb')
        self.assertEqual(self.cycle().denycheck(folder)['failed'], ['boot_binding'])
        deny = self.cycle().denycheck(self.candidate(config=None, review=False))   # no embedded config
        self.assertIn('boot_binding', deny['failed'])

    def test_concatenated_initramfs_is_parsed_to_eof(self):
        first = cpio([('init', b'init'), ('wdt/reg.ko', ko('g0q_wdt_lifecycle')), ('wdt/driver.ko', ko('gunyah_wdt'))])
        second = cpio_raw([('lib/evil.ko', ko('evil_mod'))])
        deny = self.cycle().denycheck(self.candidate(initramfs=first + second, review=False))
        self.assertEqual(deny['failed'], [])
        self.assertEqual([m.split('@')[0] for m in deny['unknown_modules']], ['evil_mod'])
        deny = self.cycle().denycheck(self.candidate(initramfs=first + bytes(12) + gzip.compress(second), review=False))
        self.assertEqual([m.split('@')[0] for m in deny['unknown_modules']], ['evil_mod'])
        deny = self.cycle().denycheck(self.candidate(initramfs=first + b'garbage', review=False))
        self.assertIn('boot_binding', deny['failed'])

    def test_compressed_members_are_opened_or_refused(self):
        import lzma
        base = (('init', b'init'), ('wdt/reg.ko', ko('g0q_wdt_lifecycle')), ('wdt/driver.ko', ko('gunyah_wdt')))
        deny = self.cycle().denycheck(self.candidate(
            initramfs=cpio([*base, ('lib/x.ko.xz', lzma.compress(ko('xz_mod')))]), review=False))
        self.assertEqual([m.split('@')[0] for m in deny['unknown_modules']], ['xz_mod'])
        deny = self.cycle().denycheck(self.candidate(
            initramfs=cpio([*base, ('lib/x.lzo', b'\x89LZO\0\r\n\x1a\nzzzz')]), review=False))
        self.assertEqual(deny['failed'], ['boot_binding'])

    def test_candidate_boot_ramdisk_is_inspected(self):
        ramdisk = lz4_frame(cpio_raw([('init', b'x'), ('evil.ko', ko('evil_mod'))]))
        deny = self.cycle().denycheck(self.candidate(ramdisk=ramdisk, review=False))
        self.assertEqual([m.split('@')[0] for m in deny['unknown_modules']], ['evil_mod'])

    def test_block_reference_fails_unless_pinned_or_reviewed(self):
        init = b'open("/dev/block/by-name/efs")'
        deny = self.cycle().denycheck(self.candidate(init=init))
        self.assertIn('block_references', deny['failed'])
        reviewed = dict(init=dict(sha256=hashlib.sha256(init).hexdigest(), reason='fixture'))
        deny = self.cycle().denycheck(self.candidate(init=init, reviewed=reviewed))
        self.assertEqual(deny['status'], 'PASS', deny['review_findings'])
        storage = next(c for c in deny['classes'] if c['name'] == 'storage_partitions')
        self.assertEqual(storage['facts']['reviewed_files'], reviewed)
        # The manifest cannot declare a UFS admission any more: only the pinned digest exempts.
        module = ko('g0q_ml030', b'rpmb_rw_size')
        modules = (('ml030.ko', module), ('wdt/reg.ko', ko('g0q_wdt_lifecycle')), ('wdt/driver.ko', ko('gunyah_wdt')))
        self.assertIn('block_references', self.cycle().denycheck(self.candidate(modules=modules, review=False))['failed'])
        with mock.patch.object(cycle_mod, 'UFS_ADMISSION_SHA256', frozenset({hashlib.sha256(module).hexdigest()})):
            self.assertEqual(self.cycle().denycheck(self.candidate(modules=modules, review=False))['failed'], [])

    def test_storage_facts_list_block_nodes_and_ufs_mmio(self):
        base = (('init', b'init'), ('wdt/reg.ko', ko('g0q_wdt_lifecycle')), ('wdt/driver.ko', ko('gunyah_wdt')))
        initramfs = cpio([*base, ('dev/sda', b'', 0o060600, (8, 0)), ('bin/poke', b'ioremap(0x1d84000)')])
        deny = self.cycle().denycheck(self.candidate(initramfs=initramfs, review=False))
        storage = next(c for c in deny['classes'] if c['name'] == 'storage_partitions')['facts']
        self.assertEqual(storage['block_nodes'], [dict(name='dev/sda', major=8, minor=0)])
        self.assertTrue(any(hit['file'] == 'bin/poke' for hit in storage['ufs_mmio']))

    def test_unresolved_modinfo_fails_and_embedded_module_found(self):
        deny = self.cycle().denycheck(self.candidate(init=b'x\0vermagic=5.10\0' + b'y' * 200))
        self.assertEqual(deny['failed'], ['module_allowlist'])
        deny = self.cycle().denycheck(self.candidate(init=b'x' + ko('evil_mod'), review=False))
        self.assertEqual([m.split('@')[0] for m in deny['unknown_modules']], ['evil_mod'])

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


class V2SessionTests(CandidateMixin, Base):
    def setUp(self):
        super().setUp()
        import s22plus_mainline_m4_v1 as m4
        import s22plus_mainline_task_v1 as tasks
        from mainline.s22plus_wdt_h0 import watchdog_owner
        self.m4, self.tasks = m4, tasks
        self.c = self.cycle(h0=FakeH0(self))
        self.enterContext(mock.patch.dict(m4.V2_DATA))
        self.enterContext(mock.patch.dict(cycle_mod.SUSTAIN_MEMBERS, {'g0q_ml030.ko': records.digest(ko('g0q_ml030'))}))
        self.enterContext(mock.patch.object(watchdog_owner, 'PANEL_R4', records.digest(b'panel')))
        self.enterContext(mock.patch.object(m4.attended_registry, 'INIT', records.digest(b'init')))
        self.enterContext(mock.patch.object(watchdog_owner, 'keys'))
        self.enterContext(mock.patch('s22plus_mainline_backup_v1.tls_context'))
        self.odin = self.enterContext(mock.patch('s22plus_wifi_odin_preflight_v1.verify_evidence'))
        self.enterContext(mock.patch.object(tasks.registry, 'target_session_lease'))
        self.preflight = self.enterContext(mock.patch.object(tasks.registry, 'preflight_candidate'))

    def study(self, ordinal=1, duplicate=False):
        from s22plus_mainline_smp_v1 import member_receipt
        m = self.m4
        files = {'driver.ko': ko('gunyah_wdt'), 'reg.ko': ko('g0q_wdt_lifecycle'), 'transport': bytes([ordinal]),
                 'g0q_ml030.ko': ko('g0q_ml030'), 'g0q_dsi0_panel_off.ko': b'panel',
                 'pc-power/pc_service_power.ko': ko('pc_service_power'), 'pc-power/qcom-spmi-adc5.ko': b'converter',
                 'pc-power/qcom-vadc-common.ko': b'common'}
        entries = [('network', b'', 0o40755), ('pc-power', b'', 0o40755), ('network/lease', b'lease'), *files.items()]
        folder = self.outputs/'s22plus-v2-lan-qualification-20261217'/str(ordinal).zfill(2)
        folder.parent.mkdir(exist_ok=True)
        self.candidate(review=False, modules=entries + [('alias', ko('g0q_ml030'))]*duplicate).rename(folder)
        manifest = folder/cycle_mod.MANIFEST
        manifest.write_bytes(records.canonical(dict(records.read(manifest), steps=None)))
        runtime = {k: records.pin(folder/v) for k,v in records.read(manifest).items()
                   if k in ('init', 'initramfs', 'kernel', 'dtb')}
        for name, data in files.items():
            (folder/Path(name).name).write_bytes(data)
            runtime[name] = records.pin(folder/Path(name).name)
        ap, prior = records.pin(folder/'AP.tar.md5'), records.pin(self.c.last_healthy_closed())
        lan = records.publish(folder/'lan', dict(plan={}, address=ap, route=ap, station='fixture', mac='fixture'))
        cases = 'normal lan-cut service-stop loss disconnect few stop drop deny'.split()
        proof = records.publish(folder/'proof', dict(schema=m.attended_registry.TEMPLATE, status='H0_ONLY',
            authority=False, device_actions=0, ap=ap, predecessor=prior, lan_identity=lan, loader=[], input_sources=[],
            owner_source=records.pin(ROOT/m.WATCHDOG_SOURCES[0]), records=dict.fromkeys(cases, ap),
            virtual={'normal':dict(lan_s=170,status='DISARMED'), 'service-stop':dict(stop=True),
                     'lan-cut':dict(lan=dict(status='INCOMPLETE'),status='DISARMED')}))
        seal = records.publish(folder/'delivery.json', dict(schema='s22plus-mainline-watchdog-delivery-v1',
            variant='SESSION', steps=None, runtime_sources=runtime, ap=ap, member=member_receipt(ap),
            network={}, port=47649, control_port=48479, authority=False, device_actions=0, lan_seconds=180,
            lan_diagnostics='stages-1', performance='current', idle_mode='deep', predecessor=prior, lan_plan={},
            lan_identity=lan, qemu=[ap]*len(cases), qualification=proof, odin=records.pin(folder/'odin.json')))
        previous = m.V2_DATA['fixture1'].owner if ordinal>1 else m.V2_LOSS.owner
        study = m.Release('fixture'+str(ordinal), ap['sha256'], seal['sha256'], str((folder/'delivery.json').relative_to(self.root)),
                          'workspace/private/outputs/s22plus-attended-'+str(ordinal), prior['sha256'], previous,
                          m.attended_registry.SCOPE, 'unused', m.SESSION_STATUS)
        m.V2_DATA['fixture'+str(ordinal)] = study
        self.enterContext(mock.patch.object(m, 'V2_ATTENDED', (*m.V2_ATTENDED, study)))
        return folder, study

    def test_qualification_and_exclusive_registration(self):
        folder, study = self.study()
        self.run_review(folder, 'BLOCK')
        self.assertEqual(self.c.qualify(folder)['status'], 'FAIL')
        self.run_review(folder)
        q = self.c.qualify(folder)
        self.assertEqual(q['status'], 'PASS')
        self.odin.assert_called()
        with mock.patch.object(cycle_mod, 'review_prompt', return_value='old watchdog question'):
            self.assertEqual(self.c.denycheck(folder)['status'], 'BLOCKED_REVIEW_REQUIRED')
        manifest = self.c.manifest(folder)
        def register():
            return self.c.register(manifest, q, self.clock())
        self.preflight.side_effect = self.tasks.registry.DuplicateCandidateClaim()
        with self.assertRaises(self.tasks.registry.DuplicateCandidateClaim):
            register()
        self.preflight.side_effect = None
        (self.root/study.owner).mkdir()
        with self.assertRaisesRegex(ValueError, 'another mode'):
            register()
        (self.root/study.owner).rmdir()
        reg = register()
        self.assertEqual(reg, register())
        with self.assertRaisesRegex(ValueError, 'another mode'):
            self.tasks.v2_mode(self.root, dict(N=self.m4.image_for(self.root, study), recovery_mode='attended'))
        image = records.read(reg['image'])
        with mock.patch.object(self.m4.attended_registry, 'observe', side_effect=ValueError('stale LAN')), \
                mock.patch.object(self.m4, 'check_w12_wifi_interface'), mock.patch.object(self.tasks.profile, 'ROOT', self.root):
            with self.assertRaisesRegex(ValueError, 'stale LAN'):
                self.tasks.host_ready(dict(N=image,mainline_access={}), folder)
        records.publish(reg['base']/'session-approval.json', {})
        with self.assertRaisesRegex(Refused, 'already attempted'):
            register()
        self.m4.require_recovery_image(image)

    def test_successor_uses_actual_session_close_and_catalog_parent(self):
        def enroll(n):
            folder, _ = self.study(n)
            self.run_review(folder)
            return self.c.register(self.c.manifest(folder), self.c.qualify(folder), self.clock())

        first = enroll(1)
        prior = first['base']/'task-1'
        prior.mkdir()
        task = records.publish(prior/'task.json', dict(N=records.read(first['image']), recovery_mode='automatic',
            lane=dict(target=self.m4.attended_registry.TARGET), target={}, A={}))
        health = dict(captures=[], rooted_android_health=True)
        result = records.publish(prior/'result', dict(health=records.publish(prior/'health', health)))
        state = 'ANDROID_CLOSED_HEALTHY'
        terminal = records.publish(prior/'terminal', dict(terminal_state=state, research_closed=True,
            terminal_result=result, mainline=dict(original_a_return_proved=True, replay_authorized=False,
            observation=dict(proof=dict(session_end='DISARMED')))))
        close = records.publish(prior/'closed.json', dict(task=task, current_android_terminal=terminal,
            scientific_status=self.m4.SESSION_STATUS, terminal_state=state, original_A_transfers_total=1,
            original_N_transfers_total=1))
        second = enroll(2)
        version = self.m4.release(records.read(second['image']))
        with mock.patch.object(self.tasks.target, 'health_projection', return_value=health):
            self.m4.verify_predecessor(self.root, second['base'], close, version)
            wrong = self.m4.V2_DATA['fixture2']._replace(previous_owner=self.m4.V2_LOSS.owner)
            with mock.patch.dict(self.m4.V2_DATA, fixture2=wrong), \
                    mock.patch.object(self.m4, 'V2_ATTENDED', (*self.m4.V2_ATTENDED[:-1], wrong)), \
                    self.assertRaisesRegex(ValueError, 'wrong registered predecessor'):
                self.m4.verify_predecessor(self.root, second['base'], close, version)

    def test_member_and_delivery_pins(self):
        folder, study = self.study()
        manifest = self.c.manifest(folder)
        entries = self.c.inspect(manifest)['entries']
        for key in ('init', 'transport', 'pc-power/pc_service_power.ko', 'driver.ko'):
            with mock.patch.dict(manifest['_runtime'][key], sha256='0'*64):
                self.assertEqual(cycle_mod.sustained_profile(entries, manifest['_runtime']), 0)
        with mock.patch.object(self.m4, 'V2_ATTENDED', (*self.m4.V2_ATTENDED, study)), self.assertRaises(ValueError):
            self.c.manifest(folder)
        (folder/'delivery.json').chmod(0o600)
        (folder/'delivery.json').write_bytes(b'{}')
        with self.assertRaises(ValueError):
            self.c.manifest(folder)

    def test_duplicate_ufs_and_ineligible_studies(self):
        folder, _ = self.study(duplicate=True)
        self.assertIn('module_allowlist', self.c.denycheck(folder)['failed'])
        for study in (*self.m4.EARLY.values(), *self.m4.LINK02.values(), self.m4.V2_PILOT, self.m4.V2_LOSS):
            with self.assertRaisesRegex(ValueError, 'watchdog coverage'):
                self.m4.session_study(self.root, dict(ap=dict(sha256=study.ap)))


class RunTests(CandidateMixin, Base):
    def ready(self, c, folder=None):
        c.record_grant(self.line())
        c.take('claude', 's1', pid=1)
        self.health(debug_level='0x4f4c', battery_temp_decic=300)
        folder = folder or self.candidate()
        self.assertEqual(c.qualify(folder)['status'], 'PASS')
        return folder

    def wired(self, **kw):
        adapter = FakeAdapter(**kw)
        c = self.cycle(adapter=adapter, h0=FakeH0(self))
        adapter.cycle = c
        return c, adapter

    def test_gates(self):
        c = self.cycle(adapter=FakeAdapter(), contract=self.root / 'absent.md')
        folder = self.candidate()
        with self.assertRaisesRegex(Refused, 'lease'):
            c.run(folder, 'claude', 's1')
        c.take('claude', 's1', pid=1)
        with self.assertRaisesRegex(Refused, 'grant invalid'):
            c.run(folder, 'claude', 's1')
        c.record_grant(self.line())
        with self.assertRaisesRegex(Refused, 'target contract lacks'):      # no record yet: proceeds to contract
            c.run(folder, 'claude', 's1')
        self.health('h2', debug_level='0x4948', battery_temp_decic=300)
        with self.assertRaisesRegex(Refused, 'DEBUG_LEVEL_NOT_LOW'):
            c.run(folder, 'claude', 's1')
        self.health('h3', debug_level='0x4f4c', battery_temp_decic=520)
        os.utime(self.outputs / 'h3/task-1/ready-x/session-properties.json', (time.time() + 10,) * 2)
        with self.assertRaisesRegex(Refused, 'BATTERY_TEMP_OUT_OF_RANGE'):
            c.run(folder, 'claude', 's1')

    def test_contract_heading_gates_run_and_authority(self):
        self.contract.write_text('# target\nConditional autonomous F1: **NOT ACTIVE**\n')
        c, _ = self.wired()
        folder = self.ready(c)
        with self.assertRaisesRegex(Refused, 'target contract lacks'):
            c.run(folder, 'claude', 's1')
        with self.assertRaisesRegex(Refused, 'target contract lacks'):
            cycle_mod.session_authority(self.root, state=self.state)

    def test_not_wired_refuses_before_any_effect(self):
        c = self.cycle(h0=FakeH0(self), adapter=FakeAdapter(wired=False))
        folder = self.ready(c)
        with self.assertRaises(NotWired):
            c.run(folder, 'claude', 's1')
        self.assertIsNone(c.read_lease()['open_effect'])
        rows, _ = c.log_rows()
        self.assertFalse([r for r in rows if r['step'] in ('dispatch', 'run-start', 'prepare')])
        result = c.run(folder, 'claude', 's1', prepare_only=True)
        self.assertFalse(result['dispatched'])
        self.assertIsNone(c.read_lease()['open_effect'])

    def test_registration_binds_session_release(self):
        import s22plus_mainline_m4_v1 as m4
        c, adapter = self.wired()
        folder = self.ready(c)
        adapter.health = self.health('fresh', debug_level='0x4f4c', battery_temp_decic=310)
        c.run(folder, 'claude', 's1')
        delivery = records.pin(folder / 'delivery.json')
        value = m4.registration(delivery)
        self.assertEqual(value['variant'], 'SESSION')
        self.assertTrue(value['owner'].startswith('workspace/private/outputs/s22plus-autonomous-run-h0-'))
        image = json.loads((self.root / value['owner'] / 'session-image.json').read_text())
        version = m4.release(image)
        self.assertTrue(m4.is_session(version) and m4.watchdog_family(version))
        self.assertEqual((version.owner, version.ap, m4.watchdog_minutes(version)), (value['owner'], value['ap'], 10))
        self.assertTrue(m4.watchdog_image(image))
        approval = json.loads((self.root / value['owner'] / 'session-approval.json').read_text())
        self.assertEqual(set(approval), cycle_mod.SESSION_APPROVAL_KEYS)
        self.assertEqual(approval['contract']['sha256'], hashlib.sha256(self.contract.read_bytes()).hexdigest())

    def test_wired_fake_run_then_close(self):
        c, adapter = self.wired()
        folder = self.ready(c)
        adapter.health = self.health('fresh', debug_level='0x4f4c', battery_temp_decic=310)
        result = c.run(folder, 'claude', 's1')
        self.assertTrue(result['dispatched'])
        base = Path(c.read_lease()['open_effect']['base'])
        self.assertTrue((base / 'session-approval.json').exists())
        self.assertEqual(adapter.validated, [True])       # the backend's live check passed at start
        with self.assertRaises(Refused):
            c.run(folder, 'claude', 's1')                 # effect open: no second run
        closed = c.close('claude', 's1')
        self.assertEqual(closed['scientific_status'], 'FAKE')
        self.assertIsNone(c.read_lease()['open_effect'])
        self.assertEqual(c.transfers_today()[0], 1)
        # frozen consumption stays valid; the live check no longer names a run
        cycle_mod.validate_session_approval(self.root, base, live=False, state=self.state)
        with self.assertRaises(Refused):
            cycle_mod.validate_session_approval(self.root, base, state=self.state, now=self.clock.now)

    def test_session_approval_live_checks(self):
        c, adapter = self.wired()
        folder = self.ready(c)
        adapter.health = self.health('fresh', debug_level='0x4f4c', battery_temp_decic=310)
        c.run(folder, 'claude', 's1')
        base = Path(c.read_lease()['open_effect']['base'])
        check = lambda: cycle_mod.validate_session_approval(self.root, base, state=self.state, now=self.clock.now)
        check()
        self.contract.write_text(self.contract.read_text() + 'edit\n')
        with self.assertRaisesRegex(Refused, 'contract changed'):
            check()
        self.clock.now += 31 * 86400
        with self.assertRaises(Refused):
            check()

    def test_fresh_readiness_precondition_refuses_before_effect(self):
        c, adapter = self.wired()
        folder = self.ready(c)
        adapter.health = self.health('fresh', debug_level='0x4f4c', battery_temp_decic=460)
        with self.assertRaisesRegex(Refused, 'BATTERY_TEMP_OUT_OF_RANGE'):
            c.run(folder, 'claude', 's1')
        self.assertIsNone(c.read_lease()['open_effect'])
        self.assertEqual(adapter.started, [])

    def test_unhealthy_close_is_stop_and_effect_stays(self):
        c, adapter = self.wired()
        folder = self.ready(c)
        adapter.health = self.health('fresh', debug_level='0x4f4c', battery_temp_decic=310)
        c.run(folder, 'claude', 's1')
        c.h0.closed_state = 'RECOVERY_REQUIRED'
        with self.assertRaises(Stop):
            c.close('claude', 's1')
        self.assertIsNotNone(c.read_lease()['open_effect'])
        (Path(c.read_lease()['open_effect']['task']).parent / 'closed.json').unlink()
        c.h0.fail_close = True
        with self.assertRaises(Stop):
            c.close('claude', 's1')
        self.assertEqual(c.log_rows()[0][-1]['result'], 'STOP_NO_HEALTHY_CLOSE')

    def test_start_error_keeps_effect_open(self):
        c, adapter = self.wired(state='RAISE')
        folder = self.ready(c)
        adapter.health = self.health('fresh', debug_level='0x4f4c', battery_temp_decic=310)
        with self.assertRaises(RuntimeError):
            c.run(folder, 'claude', 's1')
        self.assertIsNotNone(c.read_lease()['open_effect'])
        self.clock.now += cycle_mod.STALE_SECONDS + 1
        with self.assertRaisesRegex(Refused, 'cycle recover'):
            c.take('codex', 'g1', pid=1)

    def test_status_shape(self):
        c = self.cycle(contract=self.root / 'absent.md')
        c.record_grant(self.line(30, 24))
        c.take('codex', 'g1', pid=1)
        value = c.status()
        self.assertEqual(value['lease']['state'], 'HELD')
        self.assertEqual(value['remaining_runs_today'], 24)
        self.assertEqual(value['session_contract'], 'NOT_ADOPTED')
        self.assertEqual(value['precondition']['reason'], 'NOT_YET_RECORDED')
        self.assertIn('lease=HELD(codex/g1)', value['human'])


class SessionGateTests(CandidateMixin, Base):
    """Items of the rev135 stack review: operator-only grant, W3 gate, lease freshness, recovery order."""
    def test_grant_record_needs_the_operator_terminal(self):
        c = cycle_mod.Cycle(self.root, state=self.state, runbook=self.runbook, contract=self.contract)
        with mock.patch.object(sys, 'stdin', io.StringIO('')):
            with self.assertRaisesRegex(Refused, 'not a TTY'):
                c.record_grant(self.line())
        tty = mock.Mock()
        tty.isatty.return_value = True
        with mock.patch.object(sys, 'stdin', tty), mock.patch.dict(os.environ, {'CYCLE_DRIVER': 'codex'}):
            with self.assertRaisesRegex(Refused, 'driver environment'):
                c.record_grant(self.line())
        self.assertFalse((self.state / 'grant.json').exists())
        value = self.cycle().record_grant(self.line())
        self.assertEqual(value['recorded_via'], '/dev/pts/fixture')
        grant = json.loads((self.state / 'grant.json').read_text())
        del grant['recorded_via']
        (self.state / 'grant.json').chmod(0o600)
        (self.state / 'grant.json').write_text(json.dumps(grant))
        self.assertEqual(self.cycle().grant_state()['reason'], 'GRANT_RECORD_INVALID')

    def test_cli_grant_record_takes_no_line_argument(self):
        with self.assertRaises(SystemExit):
            cycle_mod.main(['--root', str(self.root), '--state', str(self.state), 'grant', 'record', self.line()])

    def w3_fixture(self, **changes):
        import s22plus_mainline_m4_v1 as m4
        owner = 'workspace/private/outputs/s22plus-wdt-attended-h0-fixture-2'
        folder = self.root / owner / 'task-1'
        folder.mkdir(parents=True, exist_ok=True)
        terminal = dict(terminal_state='ANDROID_CLOSED_HEALTHY', research_closed=True,
                        mainline=dict(original_a_return_proved=True, automatic_original_a_dispatched=True,
                                      status=m4.WATCHDOG_W3.status, automatic_download_arrival_observed=True,
                                      watchdog_variant='W3', watchdog_reentry_refused=True))
        terminal.update(changes.pop('terminal', {}))
        for name in ('terminal.json', 'closed.json'):
            (folder / name).unlink(missing_ok=True)
        receipt = records.publish(folder / 'terminal.json', terminal)
        closed = dict(terminal_state='ANDROID_CLOSED_HEALTHY', scientific_status=m4.WATCHDOG_W3.status,
                      original_A_transfers_total=1, original_N_transfers_total=1, current_android_terminal=receipt)
        closed.update(changes)
        closure = records.publish(folder / 'closed.json', closed)
        confirmation = folder.parent / 'operator-hands-off.json'
        confirmation.unlink(missing_ok=True)
        records.publish(confirmation, dict(closed=closure, actual_user_text=cycle_mod.W3_HANDS_OFF))
        return m4.WATCHDOG_W3._replace(owner=owner, previous='1' * 64)

    def test_w3_qualification_gates_session_authority(self):
        import s22plus_mainline_m4_v1 as m4
        self.assertEqual(m4.WATCHDOG_W3.previous, '87f213c50b02a400c7a98de67ed426907173f88e7c9d7c58d2871a343a974811')
        with self.assertRaisesRegex(Refused, 'W3 has not closed'):
            REAL_W3_QUALIFIED(self.root)
        version = self.w3_fixture()
        with mock.patch.object(m4, 'WATCHDOG_W3', version):
            self.assertEqual(REAL_W3_QUALIFIED(self.root)['path'],
                             str(self.root / version.owner / 'task-1/closed.json'))
            confirmation = self.root / version.owner / 'operator-hands-off.json'
            saved = records.read(confirmation)
            confirmation.unlink()
            with self.assertRaises(Refused):
                REAL_W3_QUALIFIED(self.root)
            records.publish(confirmation, dict(saved, actual_user_text='unknown'))
            with self.assertRaises(Refused):
                REAL_W3_QUALIFIED(self.root)
        for changes in (dict(scientific_status='OTHER'), dict(terminal_state='RECOVERY_REQUIRED'),
                        dict(original_A_transfers_total=2),
                        dict(terminal=dict(mainline=dict(original_a_return_proved=True,
                                                         automatic_original_a_dispatched=False)))):
            with self.subTest(changes=changes), mock.patch.object(m4, 'WATCHDOG_W3', self.w3_fixture(**changes)):
                with self.assertRaisesRegex(Refused, 'WATCHDOG_W3 did not close healthy'):
                    REAL_W3_QUALIFIED(self.root)
        with mock.patch.object(cycle_mod, 'w3_qualified', REAL_W3_QUALIFIED):
            self.cycle().record_grant(self.line())
            with self.assertRaisesRegex(Refused, 'W3 has not closed'):
                cycle_mod.session_authority(self.root, state=self.state)

    def wired(self, **kw):
        adapter = FakeAdapter(**kw)
        c = self.cycle(adapter=adapter, h0=FakeH0(self))
        adapter.cycle = c
        c.record_grant(self.line())
        c.take('claude', 's1', pid=1)
        self.health(debug_level='0x4f4c', battery_temp_decic=300)
        folder = self.candidate()
        self.assertEqual(c.qualify(folder)['status'], 'PASS')
        adapter.health = self.health('fresh', debug_level='0x4f4c', battery_temp_decic=310)
        return c, adapter, folder

    def test_lease_stays_fresh_through_a_long_wait(self):
        c, adapter, folder = self.wired()
        before = c.read_lease()['heartbeat_unix']
        c.run(folder, 'claude', 's1')
        lease = c.read_lease()
        self.assertGreater(lease['heartbeat_unix'], before + cycle_mod.STALE_SECONDS)
        self.assertEqual(c.lease_view(lease, self.clock.now), 'HELD')
        self.assertEqual(c.close('claude', 's1')['scientific_status'], 'FAKE')

    def test_recover_checks_live_workers_before_touching_the_lease(self):
        c, adapter, folder = self.wired(state='RUNNING')
        c.run(folder, 'claude', 's1')
        self.clock.now += cycle_mod.STALE_SECONDS + 1
        adapter.busy = [dict(phase='terminal-tool-recovery-v1', state='RUNNING')]
        before = (self.state / 'lease.json').read_bytes()
        with self.assertRaisesRegex(Refused, 'still running'):
            c.recover('codex', 'g1', pid=2)
        self.assertEqual((self.state / 'lease.json').read_bytes(), before)
        c.heartbeat('claude', 's1')
        with self.assertRaisesRegex(Refused, 'still running'):
            c.close('claude', 's1')

    def test_start_error_before_any_grant_is_cleared_by_recover(self):
        c, adapter, folder = self.wired(state='NEVER')
        with self.assertRaises(RuntimeError):
            c.run(folder, 'claude', 's1')
        self.assertIsNotNone(c.read_lease()['open_effect'])
        result = c.recover('claude', 's1', pid=1)
        self.assertTrue(result['cleared'])
        self.assertIsNone(c.read_lease()['open_effect'])
        self.assertEqual(adapter.recovered, [])
        self.assertEqual(c.log_rows()[0][-1]['result'], 'CLEARED_NEVER_GRANTED')

    def test_adapter_any_running_covers_every_phase(self):
        base = self.outputs / 's22plus-autonomous-run-h0-20261208-9'
        for phase in ('terminal-tool-readiness-v1/attempt-00001-x', *cycle_mod.TERMINAL_PHASES):
            (base / phase).mkdir(parents=True)
        adapter = cycle_mod.DeviceAdapter(self.root)
        seen = []

        def state(b, phase='terminal-tool-dispatch-v1'):
            seen.append(phase)
            if phase == 'terminal-tool-health-v1':
                raise ValueError('torn intent')
            return dict(state='RUNNING' if phase == 'terminal-tool-recovery-v1' else 'PROCESS_EXITED')
        with mock.patch.object(adapter, 'dispatch_state', side_effect=state):
            busy = adapter.any_running(base)
        self.assertEqual(seen, ['terminal-tool-readiness-v1/attempt-00001-x', *cycle_mod.TERMINAL_PHASES])
        self.assertEqual({b['phase']: b['state'] for b in busy},
                         {'terminal-tool-recovery-v1': 'RUNNING', 'terminal-tool-health-v1': 'UNREADABLE'})


class InspectTests(unittest.TestCase):
    def test_samsung_marker_and_avb_footer_are_the_only_tail(self):
        import s22plus_autonomous_inspect_v1 as ins
        body = boot_v4(b'K' * 100, b'R' * 10)
        vbmeta = b'AVB0' + bytes(60)
        image = bytearray(body + b'SEANDROIDENFORCE' + bytes(4096 - 16) + vbmeta + bytes(8192))
        footer = struct.pack('!4s2I3Q28s', b'AVBf', 1, 0, len(body) + 16, len(body) + 4096, len(vbmeta), bytes(28))
        image[-64:] = footer
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w', format=tarfile.USTAR_FORMAT) as archive:
            info = tarfile.TarInfo('boot.img.lz4')
            frame = lz4_frame(bytes(image))
            info.size = len(frame)
            archive.addfile(info, io.BytesIO(frame))
        data = stream.getvalue()
        ap = data + hashlib.md5(data).hexdigest().encode() + b'  AP.tar\n'
        self.assertEqual(ins.unpack_boot(ap)['kernel'], b'K' * 100)
        image[len(body) + 5000] = 1
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w', format=tarfile.USTAR_FORMAT) as archive:
            frame = lz4_frame(bytes(image))
            info = tarfile.TarInfo('boot.img.lz4')
            info.size = len(frame)
            archive.addfile(info, io.BytesIO(frame))
        data = stream.getvalue()
        with self.assertRaisesRegex(ins.InspectError, 'outside AVB vbmeta'):
            ins.unpack_boot(data + hashlib.md5(data).hexdigest().encode() + b'  AP.tar\n')


class AdapterTests(Base):
    """The wired adapter drives a fake terminal Controller; no backend or device is reached."""
    class Controller:
        def __init__(self, test, base):
            self.test, self.base, self.calls = test, base, []

        def check_readiness(self, name):
            self.calls.append(('check_readiness', name))
            folder = self.base / 'task-1/ready-1'
            folder.mkdir(parents=True)
            props = records.publish(folder / 'session-properties.json', dict(debug_level='0x4f4c', battery_temp_decic=300))
            ready = records.publish(folder / 'ready.json', dict(session_properties=props))
            records.Journal(self.base / 'task-1/journal').append('readiness-complete', result=ready)
            return dict(dispatched=True)

        def bundle(self, name):
            return dict(base=Path(name))

        def readiness_status(self, bound):
            return dict(state='PROCESS_EXITED')

        def start(self, name):
            self.calls.append(('start', name))
            return dict(dispatched=True)

        def continue_task(self, name, tool):
            self.calls.append((tool, name))
            return dict(dispatched=True)

    def test_readiness_start_and_recovery_route(self):
        base = self.outputs / 's22plus-autonomous-run-h0-20261208-1'
        base.mkdir()
        controller = self.Controller(self, base)
        adapter = cycle_mod.DeviceAdapter(self.root, controller=controller, interval=0)
        self.assertTrue(adapter.wired)
        path = adapter.readiness(base)
        self.assertEqual(path.name, 'session-properties.json')
        self.assertTrue(cycle_mod.Cycle.precondition(path)['ok'])
        adapter.start(base, None)
        with self.assertRaisesRegex(Stop, 'actual attended recovery'):
            adapter.recover(base, {})
        self.assertEqual([c[0] for c in controller.calls], ['check_readiness', 'start'])
        with mock.patch.object(adapter, 'dispatch_state', return_value=dict(state='PROCESS_EXITED')), \
                mock.patch.object(cycle_mod, 'require_ordinary_terminal'):
            self.assertEqual(adapter.recover(base, {}, attended=True)['tool'], 'recover_approved_task')
            op = base / 'task-1/operation-0001'
            op.mkdir(parents=True)
            records.Journal(op / 'journal').append('effect-intent', action='transfer', role='A', step='install-android')
            self.assertEqual(adapter.recover(base, {}, attended=True)['tool'], 'resume_approved_health')
        self.assertEqual([c[0] for c in controller.calls],
                         ['check_readiness', 'start', 'recover_approved_task', 'resume_approved_health'])


class RunnerHookTests(Base):
    """Session hooks in the reviewed runner modules, with fixtures; attended paths are covered by their own suites."""
    def test_m4_hardcoded_releases_unchanged(self):
        import s22plus_mainline_m4_v1 as m4
        for version in m4.WATCHDOG_RELEASES:
            self.assertTrue(m4.watchdog_family(version) and not m4.is_session(version))
            self.assertEqual(m4.watchdog_sources(version), (*m4.WATCHDOG_SOURCES, *m4.WATCHDOG_VARIANT_SOURCES[version]))
            self.assertEqual(m4.watchdog_minutes(version), m4.WATCHDOG_MINUTES[version])
            self.assertEqual(m4.watchdog_variant(version), 'W12' if version == m4.WATCHDOG_W12 else 'W3')
        for version in (m4.WARM, m4.COLD, *m4.LAN_RELEASES, *m4.HTTP_RELEASES):
            self.assertFalse(m4.watchdog_family(version))
            self.assertIsNone(m4.watchdog_minutes(version))
            self.assertIs(m4.release(dict(schema=version.schema)), version)
        with self.assertRaises(Exception):
            m4.release(dict(schema=m4.SESSION_SCHEMA, qualification=dict(path=str(self.root / 'none/delivery.json'))))

    def test_restricted_terminal_refuses_before_registration(self):
        c = self.cycle()
        with mock.patch.object(Path, 'read_text', return_value='NoNewPrivs: 1'), \
                mock.patch.object(c, 'register') as register, mock.patch.object(c.adapter, 'readiness') as ready:
            with self.assertRaisesRegex(Refused, 'ordinary user terminal'):
                c.run(self.root / 'absent', 'codex', 'fixture')
            register.assert_not_called()
            ready.assert_not_called()
        with mock.patch.object(Path, 'read_text', return_value='NoNewPrivs: 0'), \
                mock.patch.object(os, 'getuid', return_value=1000), mock.patch.object(os, 'geteuid', return_value=1000):
            cycle_mod.require_ordinary_terminal()

    def test_session_property_command_and_failed_read(self):
        import shlex
        import s22plus_native_target_io_v3 as target
        boot = '12345678-1234-1234-1234-123456789abc'
        health = dict(boot_id_sha256=hashlib.sha256(boot.encode()).hexdigest())
        raw = ('boot_id=%s\ndebug_level=0x4f4c\nbattery_temp_decic=' % boot).encode()
        for name, temp, code, err in [('ok', b'320', 0, b''), ('empty', b'', 0, b''),
                                      ('reject', b'320', 1, b''), ('diagnostic', b'320', 0, b'denied')]:
            folder = self.root / name
            phone = target.Android(None, {'serial':'fixture'}, None, folder, guard=lambda: None)
            receipt = records.publish(folder / 'health.json', health)
            handle = target.raw.publish_captured_bytes(folder, 'properties', stdout=raw+temp+b'\n',
                                                       stderr=err, returncode=code)
            with mock.patch.object(phone, 'command', return_value=handle) as cmd:
                if name == 'ok':
                    value = phone.session_properties()
                    self.assertEqual(value['health'], receipt)
                    self.assertEqual(value['battery_temp_decic'], 320)
                else:
                    with self.assertRaises((ValueError, target.raw.RawCaptureError)):
                        phone.session_properties()
                    self.assertFalse((folder/'session-properties.json').exists())
            args = cmd.call_args.args[0]
            self.assertEqual(args[:3], ['-s','fixture','shell'])
            self.assertEqual(shlex.split(args[3]), ['sh','-c',target.SESSION_PROPERTIES])
            self.assertEqual(target.SESSION_PROPERTIES.count('su -c'), 1)
            self.assertTrue(target.SESSION_PROPERTIES.endswith("su -c 'cat /sys/class/power_supply/battery/temp'"))

    def test_target_session_properties_projection(self):
        import s22plus_native_target_io_v3 as target
        folder = self.root / 'cap'
        folder.mkdir()
        boot = '12345678-1234-1234-1234-123456789abc'
        health = dict(boot_id_sha256=hashlib.sha256(boot.encode()).hexdigest())
        receipt = dict(path='h', size=1, sha256='0' * 64)

        def capture(name, text):
            return records.pin(target.raw.publish_captured_bytes(folder, name, stdout=text.encode()).receipt_path)
        good = capture('a', 'boot_id=%s\ndebug_level=0x4F4C\nbattery_temp_decic=312\n' % boot)
        value = target.session_projection(good, health, receipt)
        self.assertEqual((value['debug_level'], value['battery_temp_decic']), ('0x4f4c', 312))
        self.assertTrue(target.session_precondition(value))
        self.assertFalse(target.session_precondition(dict(value, debug_level='0x4948')))
        self.assertFalse(target.session_precondition(dict(value, battery_temp_decic=451)))
        self.assertFalse(target.session_precondition(dict(value, battery_temp_decic=-1)))
        other = capture('b', 'boot_id=87654321-1234-1234-1234-123456789abc\ndebug_level=0x4f4c\nbattery_temp_decic=300\n')
        with self.assertRaises(ValueError):
            target.session_projection(other, health, receipt)
        with self.assertRaises(ValueError):
            target.session_projection(capture('c', 'boot_id=%s\ndebug_level=\nbattery_temp_decic=300\n' % boot),
                                      health, receipt)
        # The attended seven-read bracket is unchanged: session fields are not part of it.
        self.assertNotIn('debug_level', target.PROPERTY_FIELDS)
        self.assertNotIn('debug_level', target.PROPERTIES)

    def test_native_grant_session_claim(self):
        import s22plus_native_task_v3 as native
        task = dict(N=dict(profile='other'), recovery_mode='automatic')
        grant = dict(session_claim={})
        with self.assertRaisesRegex(ValueError, 'session approval on another task type'):
            native.validate_grant(task, grant, self.root / 'grant.json')

    def test_frozen_claim_requires_exact_record(self):
        path = self.root / 'x' / 'session-approval.json'
        path.parent.mkdir()
        records.publish(path, dict(schema=cycle_mod.SESSION_APPROVAL_SCHEMA))
        with self.assertRaises(ValueError):
            cycle_mod.frozen_session_claim(records.pin(path))


if __name__ == '__main__':
    unittest.main()
