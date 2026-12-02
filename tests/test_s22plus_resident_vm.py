"""Host-only checks of the resident-mode QEMU evidence validator. No guest is booted."""
import errno
import gzip
from pathlib import Path
import sys
import tempfile
import unittest
import unittest.mock

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT/'workspace/public/src/mainline/s22plus_root_handoff_h0'
sys.path.insert(0, str(HANDOFF))
import resident_vm as rv  # noqa: E402
import resident_control as rc  # noqa: E402

GOOD = rv.MODEL_FIRST_BLOCK
WRONG = 'ab' * 32
BOOT = '8a5fb30d-6182-4dd6-bbaa-474794db03cd'
TRUTH = dict(dev=65024, root=2, init=3063)


def caps(phase, run=(13, 24), service=(32, 63), logs=(16, 31)):
    return [f'capacity phase={phase} pool=run unit=4096 blocks=16 free={run[0]} inodes=32 ifree={run[1]}',
            f'capacity phase={phase} pool=service unit=4096 blocks=32 free={service[0]} inodes=64 ifree={service[1]}',
            f'capacity phase={phase} pool=logs unit=4096 blocks=16 free={logs[0]} inodes=32 ifree={logs[1]}']


def log_lines(full):
    lines = ['child role=network-peer pid=60 status=0']
    for cap in rv.RING_CAPACITIES:
        if full:
            lines.append(f'log_pressure cap={cap} errno=28 pages={15 - cap // 4}')
            lines.append(f'capacity phase=ring{cap}-ready pool=logs unit=4096 blocks=16 free=0 inodes=32 ifree=28')
        else:
            lines.append(f'capacity phase=ring{cap}-ready pool=logs unit=4096 blocks=16 free={15 - cap // 4} '
                         f'inodes=32 ifree=29')
        sessions = {'start': [('usb-start', '198.18.10.1', 1), ('lan-start', '198.18.11.10', 1)],
                    'disconnect': [('lan-stale', '198.18.11.10', 0), ('usb-disconnect', '198.18.10.1', 1)],
                    'rebind': [('lan-rebind', '198.18.11.17', 1), ('usb-rebind', '198.18.10.1', 1)]}
        records = lost = 0
        for k, phase in enumerate(('start', 'disconnect', 'rebind'), 1):
            drop = 64 if full and phase == 'disconnect' else 0
            records += rv.CYCLE - drop
            lost += drop
            for name, ip, connected in sessions[phase]:
                if connected:
                    lines.append('child role=session pid=70 status=0')
                lines.append(f'session cap={cap} phase={name} address={ip} connected={connected}')
            lines += [f'child role=producer pid=71 status={drop << 8}', 'child role=logger pid=72 status=0']
            over = records - cap
            lines.append(f'ring cap={cap} phase={phase} records={records} overwritten={over} producer_dropped={lost} '
                         f'dropped={over + lost} spill_refused={k if full else 0} payload={cap * 1024}')
        free, ifree = (0, 28) if full else (15 - cap // 4, 29)
        lines.append(f'capacity phase=ring{cap}-peak pool=logs unit=4096 blocks=16 free={free} inodes=32 ifree={ifree}')
        if cap == rv.RING_CAPACITIES[-1]:
            lines += caps('peak', service=(31, 61), logs=(free, ifree))
        lines.append(f'capacity phase=ring{cap}-released pool=logs unit=4096 blocks=16 free=16 inodes=32 ifree=31')
    return lines


def transcript(case):
    lines = [f'boot id={BOOT} case={case} ram_dev=3', 'module errno=0', 'disk_baseline writes=0',
             'identity dev=65024 ro=1 logical=4096 bytes=205576470528',
             f'digest sha256={WRONG if case == "wrong-media" else GOOD}']
    if case == 'wrong-media':
        return lines + ['refusal stage=digest errno=74 ext4_mounts=0', 'terminal stage=digest errno=74 clean=0 pid=1']
    if case in ('held-claim', 'claim-released'):
        lines.append('claim pid=52 fd=4 second_exclusive_errno=16')
        if case == 'held-claim':
            return lines + ['mount_attempt', 'claim_held_through stage=mount errno=16',
                            'child role=claim pid=52 status=0', 'refusal stage=mount errno=16 ext4_mounts=0',
                            'terminal stage=mount errno=16 clean=0 pid=1']
        lines.append('child role=claim pid=52 status=0')
    lines += ['mount_attempt', 'mount phase=mounted dev=65024 root=2 init=3063 id=29 exec_id=29',
              'child role=tree pid=53 status=0', 'child role=exec-view pid=54 status=0',
              'mount phase=prepared dev=65024 root=2 init=3063 id=29 exec_id=34', 'transition ext4_mounts=6 writes=0',
              'mount phase=installed dev=65024 root=2 init=3063 id=29 exec_id=34',
              'join dev=65024 root=2 init=3063 flags=15', 'views roots=1 binds=5 flags=15 mounts=15 tmpfs=7',
              'pid1_fd fd=10 target=/run/initctl',
              'audit users=3 kernel=50 kernel_ram_root=0 old_holders=0 not_installed=0 unexpected=0 sockets=0 '
              'ram_maps=0',
              'service pid=55 parent=1', *caps('startup')]
    if case in rv.RUN_CASES:
        if case == 'run-bytes':
            lines += ['child role=filler pid=56 status=0', 'exhaustion kind=bytes errno=28 objects=32',
                      *caps('refused', service=(0, 62)), 'child role=listener pid=58 status=7168',
                      *caps('after', service=(0, 60)),
                      'work stage=run-bytes errno=28 ready=0 bound=0 failed_step=state-write']
        else:
            lines += ['child role=filler pid=56 status=0', 'exhaustion kind=inodes errno=28 objects=63',
                      *caps('refused', service=(32, 0)), 'child role=listener pid=58 status=7168',
                      *caps('after', service=(32, 0)), 'work stage=run-inodes errno=28 ready=0 bound=0 failed_step=mkdir']
    else:
        lines += caps('ready', service=(31, 61))
        if case in rv.LOG_CASES:
            lines += log_lines(case == 'log-full')
        else:
            lines += caps('peak', service=(31, 61))
        lines.append('work stage=service errno=0 ready=1 bound=1 failed_step=none')
        lines.append('child role=listener pid=57 status=0')
    stage, code, clean = rv.CASES[case]
    lines += ['service_reaped pid=55 stopped=1 by=installed-init', *caps('shutdown'), 'shutdown_state usable=1 writes=0',
              'shutdown_actor pid=1 ram_dev=30 installed_dev=65024 installed_maps=0 reaped=2 killed=0',
              'disk_writes count=0 baseline=0', 'child_mounts removed=13 ext4_views=1']
    if case == 'teardown-busy':
        return lines + ['teardown_holder pid=59 fd=0 cwd=/old/usr dev=65024', 'holder pid=59 ref=cwd',
                        'holder pid=59 ref=fd0', 'unmount errno=16 holders_before=2',
                        'busy holders=2 identified=2 still_mounted=1 lazy_detach=0',
                        'child role=teardown-holder pid=59 status=0', 'terminal stage=teardown errno=16 clean=0 pid=1']
    if case == 'teardown-clean':
        lines += ['teardown_holder pid=59 fd=0 cwd=/old/usr dev=65024', 'child role=teardown-holder pid=59 status=0']
    return lines + ['unmount errno=0 holders_before=0', 'release ext4_mounts=0 exclusive_reopen_errno=0',
                    f'terminal stage={stage} errno={code} clean={int(clean)} pid=1']


def raw(lines):
    return ''.join(f'RV {line}\n' for line in lines).encode()


def check(case, lines=None, frozen=GOOD, truth=TRUTH):
    actual = WRONG if case == 'wrong-media' else GOOD
    return rv.validate(rv.evidence(raw(lines if lines is not None else transcript(case))), case, frozen, actual,
                       truth)


def edit(case, old, new):
    lines = transcript(case)
    matches = [i for i, line in enumerate(lines) if line.startswith(old)]
    assert matches, old
    if new is None:
        del lines[matches[0]]
    else:
        lines[matches[0]] = new
    return lines


class ResidentEvidenceTest(unittest.TestCase):
    def test_every_case_has_an_accepting_transcript(self):
        for case in rv.CASES:
            with self.subTest(case=case):
                check(case)

    def test_case_table_matches_the_design_refusal_stages(self):
        self.assertEqual(rv.CASES['held-claim'], ('mount', errno.EBUSY, False))
        self.assertEqual(rv.CASES['wrong-media'], ('digest', errno.EBADMSG, False))
        self.assertEqual(rv.CASES['teardown-busy'], ('teardown', errno.EBUSY, False))
        self.assertEqual(rv.CASES['run-bytes'][:2], ('run-bytes', errno.ENOSPC))
        self.assertEqual(rv.CASES['run-inodes'][:2], ('run-inodes', errno.ENOSPC))
        self.assertEqual(rv.BUDGET, {'run': (65536, 32), 'service': (131072, 64), 'logs': (65536, 32)})
        self.assertLessEqual(max(rv.RING_CAPACITIES) * rv.RECORD, 32768)

    def test_parser_bounds_and_shape(self):
        with self.assertRaisesRegex(ValueError, 'oversize'):
            rv.evidence(b'x' * (rv.CAPTURE_LIMIT + 1))
        with self.assertRaisesRegex(ValueError, 'malformed'):
            rv.evidence(b'RV boot id\n')
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            rv.evidence(b'RV boot id=1 id=2\n')
        rows = rv.evidence(b'noise\nRV mount_attempt\nqemu: warning\nRV module errno=0\n')
        self.assertEqual([rows['mount_attempt'][0]['order'], rows['module'][0]['order']], [0, 1])

    def test_refusal_at_another_stage_or_errno_fails(self):
        for case, old, new in [
                ('held-claim', 'refusal', 'refusal stage=claim errno=16 ext4_mounts=0'),
                ('held-claim', 'terminal', 'terminal stage=mount errno=5 clean=0 pid=1'),
                ('held-claim', 'refusal', 'refusal stage=mount errno=16 ext4_mounts=1'),
                ('wrong-media', 'terminal', 'terminal stage=mount errno=74 clean=0 pid=1'),
                ('run-bytes', 'terminal', 'terminal stage=run-bytes errno=28 clean=0 pid=1'),
                ('teardown-busy', 'terminal', 'terminal stage=teardown errno=16 clean=1 pid=1')]:
            with self.subTest(case=case, new=new), self.assertRaises(ValueError):
                check(case, edit(case, old, new))

    def test_failed_module_then_mount_ebusy_is_impossible(self):
        with self.assertRaisesRegex(ValueError, 'media prerequisites'):
            check('held-claim', edit('held-claim', 'module', 'module errno=2'))

    def test_held_claim_must_be_acknowledged_and_held_through_the_mount(self):
        lines = transcript('held-claim')
        # Released (child reaped) before the mount attempt is the positive control, not this case.
        claim_child = lines.pop(lines.index('child role=claim pid=52 status=0'))
        lines.insert(lines.index('mount_attempt'), claim_child)
        with self.assertRaises(ValueError):
            check('held-claim', lines)
        with self.assertRaises(ValueError):
            check('held-claim', edit('held-claim', 'claim pid', 'claim pid=52 fd=4 second_exclusive_errno=0'))
        with self.assertRaises(ValueError):
            check('held-claim', transcript('held-claim')[:-1] + ['service pid=55 parent=1',
                                                                  'terminal stage=mount errno=16 clean=0 pid=1'])

    def test_wrong_media_needs_a_frozen_good_digest_and_no_mount(self):
        with self.assertRaisesRegex(ValueError, 'frozen'):
            check('wrong-media', frozen=WRONG)
        with self.assertRaises(ValueError):
            rv.validate(rv.evidence(raw(transcript('wrong-media'))), 'wrong-media', GOOD, GOOD, TRUTH)
        lines = transcript('wrong-media')
        lines.insert(4, 'mount_attempt')
        with self.assertRaises(ValueError):
            check('wrong-media', lines)

    def test_positive_handoff_invariants(self):
        for old, new in [('transition', 'transition ext4_mounts=7 writes=0'),
                         ('audit', 'audit users=3 kernel=50 kernel_ram_root=0 old_holders=0 not_installed=0 '
                                   'unexpected=1 sockets=0 ram_maps=0'),
                         ('audit', 'audit users=3 kernel=50 kernel_ram_root=0 old_holders=1 not_installed=0 '
                                   'unexpected=0 sockets=0 ram_maps=0'),
                         ('audit', 'audit users=3 kernel=50 kernel_ram_root=1 old_holders=0 not_installed=0 '
                                   'unexpected=0 sockets=0 ram_maps=0'),
                         ('transition', 'transition ext4_mounts=6 writes=1'),
                         ('disk_baseline', 'disk_baseline writes=3'),
                         ('disk_writes', 'disk_writes count=0 baseline=2'),
                         ('service pid', 'service pid=55 parent=2'),
                         ('pid1_fd', 'pid1_fd fd=3 target=/handoff-part'),
                         ('disk_writes', 'disk_writes count=1 baseline=0'),
                         ('shutdown_actor', 'shutdown_actor pid=1 ram_dev=30 installed_dev=65024 installed_maps=2 '
                                            'reaped=2 killed=0'),
                         ('mount phase=installed', 'mount phase=installed dev=65024 root=2 init=9 id=29 exec_id=34'),
                         ('unmount', 'unmount errno=16 holders_before=0'),
                         ('release', 'release ext4_mounts=0 exclusive_reopen_errno=16'),
                         ('service_reaped', 'service_reaped pid=99 stopped=1 by=installed-init')]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                check('normal', edit('normal', old, new))
        with self.assertRaisesRegex(ValueError, 'invariant'):
            check('normal', transcript('normal') + ['unexpected stage=audit-old-root errno=0 pid=55'])

    def test_capacity_outside_budget_or_exhausted_shutdown_pool_fails(self):
        with self.assertRaises(ValueError):
            check('normal', edit('normal', 'capacity phase=startup pool=run',
                                 'capacity phase=startup pool=run unit=4096 blocks=64 free=13 inodes=32 ifree=24'))
        with self.assertRaises(ValueError):
            check('normal', edit('normal', 'capacity phase=shutdown pool=run',
                                 'capacity phase=shutdown pool=run unit=4096 blocks=16 free=0 inodes=32 ifree=24'))

    def test_busy_teardown_requires_the_identified_holder(self):
        with self.assertRaises(ValueError):
            check('teardown-busy', edit('teardown-busy', 'holder pid=59 ref=fd0', None))
        with self.assertRaises(ValueError):
            check('teardown-busy', edit('teardown-busy', 'busy', 'busy holders=2 identified=0 still_mounted=1 '
                                                                 'lazy_detach=0'))
        lines = transcript('teardown-busy')
        lines.insert(-1, 'release ext4_mounts=0 exclusive_reopen_errno=0')
        with self.assertRaises(ValueError):
            check('teardown-busy', lines)
        lines = transcript('teardown-clean')
        holder = lines.pop(lines.index('child role=teardown-holder pid=59 status=0'))
        lines.insert(lines.index('release ext4_mounts=0 exclusive_reopen_errno=0'), holder)
        with self.assertRaises(ValueError):
            check('teardown-clean', lines)

    def test_run_exhaustion_must_hit_the_named_resource(self):
        with self.assertRaises(ValueError):
            check('run-bytes', edit('run-bytes', 'capacity phase=refused pool=service',
                                    'capacity phase=refused pool=service unit=4096 blocks=32 free=1 inodes=64 ifree=62'))
        with self.assertRaises(ValueError):
            check('run-inodes', edit('run-inodes', 'capacity phase=refused pool=service',
                                     'capacity phase=refused pool=service unit=4096 blocks=32 free=32 inodes=64 '
                                     'ifree=1'))
        with self.assertRaises(ValueError):
            check('run-inodes', edit('run-inodes', 'work', 'work stage=run-inodes errno=28 ready=1 bound=1 '
                                                         'failed_step=mkdir'))
        with self.assertRaises(ValueError):
            check('run-bytes', edit('run-bytes', 'child role=listener', 'child role=listener pid=58 status=0'))

    def test_log_ring_must_stay_bounded_and_count_drops(self):
        for case in rv.LOG_CASES:
            lines = transcript(case)
            peak = next(i for i, l in enumerate(lines) if l.startswith('capacity phase=ring16-peak'))
            lines[peak] = lines[peak].rsplit('ifree=', 1)[0] + 'ifree=20'  # inodes grew under load
            with self.subTest(case=case), self.assertRaises(ValueError):
                check(case, lines)
        lines = transcript('log-growth')
        ring = next(i for i, l in enumerate(lines) if l.startswith('ring cap=8 phase=rebind'))
        lines[ring] = ('ring cap=8 phase=rebind records=256 overwritten=248 producer_dropped=0 dropped=248 '
                       'rotation_refused=0 payload=8192')
        with self.assertRaises(ValueError):
            check('log-growth', lines)
        with self.assertRaises(ValueError):
            check('log-full', [l for l in transcript('log-full') if not l.startswith('log_pressure cap=32')])


class ResidentIdentityTest(unittest.TestCase):
    def test_identity_must_match_the_host_read_image(self):
        for truth in (dict(TRUTH, init=3064), dict(TRUTH, root=11), dict(TRUTH, dev=65025)):
            with self.subTest(truth=truth), self.assertRaises(ValueError):
                check('normal', truth=truth)
        with self.assertRaises(ValueError):
            check('held-claim', truth=dict(TRUTH, dev=65025))

    def test_host_truth_parses_debugfs(self):
        outputs = iter(['Inode: 2   Type: directory    Mode:  0755\n', 'Inode: 3063   Type: regular    Mode:  0755\n'])
        with unittest.mock.patch.object(rv.subprocess, 'run') as run:
            run.side_effect = lambda *a, **k: unittest.mock.Mock(stdout=next(outputs))
            self.assertEqual(rv.host_truth(Path('/disk')), dict(dev=rv.VIRTIO_BLK_DEV, root=2, init=3063,
                                                                source='debugfs /usr/sbin/debugfs'))
        outputs = iter(['Inode: 2   Type: directory\n', 'Inode: 3063   Type: symlink\n'])
        with unittest.mock.patch.object(rv.subprocess, 'run') as run, self.assertRaises(ValueError):
            run.side_effect = lambda *a, **k: unittest.mock.Mock(stdout=next(outputs))
            rv.host_truth(Path('/disk'))

    def test_disk_digest_covers_every_allocated_extent(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'disk'
            with path.open('wb') as f:
                f.truncate(64 << 20)
                f.seek(48 << 20)
                f.write(b'x' * 4096)
            first = rv.disk_digest(path)
            self.assertEqual(first['apparent_bytes'], 64 << 20)
            with path.open('r+b') as f:
                f.seek((48 << 20) + 100)
                f.write(b'y')
            self.assertNotEqual(rv.disk_digest(path)['sha256'], first['sha256'])


class SignedControlVerifyTest(unittest.TestCase):
    """verify() rederives each control from its authenticated records; main's result.json is not read."""
    REFUSED = 'G0Q_ROOT_REFUSED row=8935 elapsed_ms=6859 expired=0\n'

    def run_dir(self, folder, *, load=0, read=0, error=0, proof=0, ident=(0, 0, 0, 0), serial='', forge=False):
        import hashlib
        import hmac
        import struct
        from post_wire import DOMAIN, FORMAT
        key = bytes(range(32))
        identity = hashlib.sha256(b'S22PLUS-H0-VIRTIO-ONLY' + key).digest()
        def tag(kind, body):
            return hmac.digest(key, DOMAIN + identity + bytes([kind]) + body, 'sha256')
        body = b'G030WIT1' + identity + bytes(88) + struct.pack('<Q', 61000)
        witness = body + tag(17, body)
        header = rc.wire.HEADER.size
        module = b'G0QDEV01' + witness[8:header] + struct.pack('<III', load, read, 0)
        module += bytes(rc.wire.result_size(22) - 32 - len(module))
        module += rc.wire.tag(key, identity, 20, module)
        body = b'G0QP1R01' + witness[8:136] + FORMAT.pack(70000, error, proof, *ident)
        post = body + (bytes(32) if forge else tag(30, body))
        for name, data in (('key.bin', key), ('late.bin', witness), ('module.bin', module), ('post.bin', post)):
            (folder/name).write_bytes(data)
        (folder/'serial.log').write_text(serial)
        return folder

    def test_each_control_proves_its_own_outcome(self):
        good = dict(normal=dict(proof=1, ident=(65024, 2, 3063, 15)),
                    **{'wrong-board': dict(load=19, error=19),
                       'foreign-marker': dict(error=125, serial=self.REFUSED)})
        bad = [('normal', dict(proof=1, ident=(65024, 2, 3063, 15), forge=True)),
               ('foreign-marker', dict(error=125)),
               ('foreign-marker', dict(error=74, serial=self.REFUSED)),
               ('foreign-marker', dict(error=125, read=5, serial=self.REFUSED)),
               ('wrong-board', dict(load=19, error=16)),
               ('wrong-board', dict(load=0, error=19)),
               ('normal', dict(error=125, serial=self.REFUSED))]
        with tempfile.TemporaryDirectory() as temporary:
            for case, kw in good.items():
                folder = Path(temporary)/case
                folder.mkdir()
                self.assertEqual(rc.verify(self.run_dir(folder, **kw), case)['stage'], rv.CONTROL_EXPECT[case][0])
            for i, (case, kw) in enumerate(bad):
                folder = Path(temporary)/f'bad{i}'
                folder.mkdir()
                with self.subTest(case=case, kw=kw), self.assertRaises(ValueError):
                    rc.verify(self.run_dir(folder, **kw), case)

    def test_producer_writes_only_below_resident_out(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, 'resident-qemu-out'):
                rc.produce(Path(temporary), Path(temporary)/'out', 'normal')
            with self.assertRaisesRegex(ValueError, 'unknown'):
                rc.produce(Path(temporary), rv.RESIDENT_OUT/'never-created', 'changed-tree')


class ResidentHarnessTest(unittest.TestCase):
    def test_archive_is_newc_with_trailer(self):
        data = gzip.decompress(rv.archive([('init', 0o100500, b'abc', 0, 0), ('dev/ttyAMA0', 0o20600, b'', 204, 64)]))
        self.assertTrue(data.startswith(b'070701'))
        self.assertIn(b'TRAILER!!!\0', data)
        self.assertEqual(data.count(b'070701'), 3)
        header = data[data.index(b'dev/ttyAMA0') - 110:]
        self.assertEqual(int(header[6+9*8:6+10*8], 16), 204)
        self.assertEqual(int(header[6+10*8:6+11*8], 16), 64)

    def test_case_header_names_every_case(self):
        header = rv.case_header('run-bytes')
        self.assertIn('#define RESIDENT_CASE RUN_BYTES', header)
        for case in rv.CASES:
            self.assertIn(case.upper().replace('-', '_'), header)

    def test_outputs_stay_private_and_separate(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, 'worktree-private'):
                rv.qualify(rv.MODEL, Path(temporary)/'x', 'normal')
            with self.assertRaisesRegex(ValueError, 'private paths'):
                rv.build_components(Path(temporary)/'components')
        with self.assertRaisesRegex(ValueError, 'unknown'):
            rv.qualify(rv.MODEL, rv.RESIDENT_OUT/'never-created', 'normal-but-not')
        self.assertEqual(rv.RESIDENT_OUT, ROOT/'workspace/private/resident-qemu-out')
        self.assertNotEqual(rv.RESIDENT_OUT, ROOT/'workspace/private/smp-out')

    def test_resident_links_stay_inside_qemu(self):
        args = rv.resident_links()
        self.assertEqual(args.count('-netdev'), 4)
        self.assertTrue(all(a.startswith('hubport,') for a in args[1::4]))
        self.assertFalse(any(word in ' '.join(args) for word in ('tap', 'user', 'socket', 'bridge')))


if __name__ == '__main__':
    unittest.main()
