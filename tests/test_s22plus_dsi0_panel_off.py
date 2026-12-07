"""Host decoding and collection of the one-shot S22+ DSI0 panel-off result (H0, no device)."""
from contextlib import ExitStack
from pathlib import Path
import sys
import unittest
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / 'workspace/public/src'
sys.path[:0] = [str(SRC), str(SRC / 'scripts/revalidation'), str(SRC / 'scripts/host_tools')]
from mainline.s22plus_root_handoff_h0 import panel_off, panel_supply, pc_service_hold as hold, apt_wire as wire
import s22plus_approved_terminal_tasks_v1 as backend
import s22plus_mainline_m4_v1 as m4
import s22plus_mainline_session_v1 as session
import s22plus_mainline_task_v1 as task

RESIDENT = SRC / 'mainline/s22plus_root_handoff_h0/resident'
X = 'xxxxxxxx'


N_ADMISSION = len(panel_off.ADMISSION)  # 62
N_WORDS = len(panel_off.WORDS)  # 89
IDX = {k: i for i, k in enumerate(panel_off.WORDS)}


def words(read=N_ADMISSION, flags=0x0001ff9f, final=True, extra=()):
    """All admission words read (or the first `read`), optional final words, the flags word."""
    w = ['00000001'] * read + [X] * (N_WORDS - read)
    if final:
        for k in panel_off.FINAL:
            w[IDX[k]] = '00000001'
        w[IDX['final_int_ctrl']] = w[IDX['dsi_int_ctrl']] = '02000000'
    for k, v in extra:
        w[IDX[k]] = v
    w[IDX['flags']] = f'{flags:08x}'
    return w


def frame(outcome='DONE', stage=12, rc=0, started=4, completed=4, w=None):
    w = words() if w is None else w
    return ('PANELOFF2 %s %d %d %d %d %s\n' % (outcome, stage, rc, started, completed, ' '.join(w))).encode()


def refused(read=N_ADMISSION, flags=0x12):
    return words(read, flags, final=False)


class DecodeTest(unittest.TestCase):
    def test_pending_only_in_first_slot(self):
        self.assertEqual(panel_off.decode(b'PENDING\n', 0), dict(status='PENDING'))
        with self.assertRaises(ValueError):
            panel_off.decode(b'PENDING\n', 1)
        with self.assertRaises(ValueError):
            panel_off.decode(frame(), 2)

    def test_loader_errors(self):
        self.assertEqual(panel_off.decode(b'LOAD-ERROR -19\n', 1), dict(status='UNAVAILABLE', source='LOAD-ERROR', rc=-19))
        self.assertEqual(panel_off.decode(b'READ-ERROR -71\n', 1)['source'], 'READ-ERROR')
        with self.assertRaises(ValueError):
            panel_off.decode(b'LOAD-ERROR 0\n', 1)

    def test_line_fits_the_handset_buffer_and_ssh_bound(self):
        longest = frame('SKIP_DRIVER_BOUND', 12, -4095, 4, 4, refused())
        self.assertLess(len(longest), 1023)  # g0q_dsi0_panel_off_handset.inc char line[1024]

    def test_completed_sequence(self):
        got = panel_off.decode(frame(), 1)
        self.assertEqual((got['status'], got['packets_completed']), ('OFF_SEQUENCE_COMPLETED', 4))
        self.assertEqual(len(got['words']), 89)
        self.assertEqual(got['words']['flags'], 0x1ff9f)

    def test_completed_needs_restore_four_packets_full_reads_and_restored_enables(self):
        bad_restore = words(extra=(('final_int_ctrl', '00000000'),))
        for bad in (frame(w=words(flags=0x1ff97)), frame(completed=3), frame(stage=11), frame(rc=-5),
                    frame(w=words(extra=(('dsi_clk_ctrl', X),))), frame(w=words(extra=(('intf1_tear_line_2', X),))),
                    frame(w=words(extra=(('fifo_status_cleared', X),))), frame(w=bad_restore)):
            with self.assertRaises(ValueError, msg=bad):
                panel_off.decode(bad, 1)

    def test_post_gate_refusals_record_the_full_read_set(self):
        for outcome in ('SKIP_VERSION', 'SKIP_ROUTE', 'SKIP_AUTOREFRESH', 'SKIP_SCANOUT', 'SKIP_DSI_CLOCK'):
            got = panel_off.decode(frame(outcome, 9, -16, 0, 0, refused()), 1)
            self.assertEqual(got['status'], 'SKIPPED')
            self.assertIsNotNone(got['words']['dsi_ctrl'])
            with self.assertRaises(ValueError, msg=outcome):  # DSI words missing
                panel_off.decode(frame(outcome, 9, -16, 0, 0, refused(IDX['dsi_ctrl'])), 1)
        for bad in (frame('SKIP_ROUTE', 9, -16, 1, 0, refused()), frame('SKIP_ROUTE', 9, -16, 0, 0, refused(flags=0x13))):
            with self.assertRaises(ValueError):
                panel_off.decode(bad, 1)

    def test_pre_gate_and_clock_refusals(self):
        self.assertEqual(panel_off.decode(frame('SKIP_REGION', 5, -16, 0, 0, refused(0, 0x4)), 1)['outcome'], 'SKIP_REGION')
        self.assertEqual(panel_off.decode(frame('SKIP_NODE', 1, -22, 0, 0, words(0, 0, False)[:-1] + [X]), 1)['outcome'],
                         'SKIP_NODE')
        self.assertEqual(panel_off.decode(frame('SKIP_CLOCK', 8, -5, 0, 0, refused(len(panel_off.GATE), 0x34)), 1)['outcome'],
                         'SKIP_CLOCK')
        with self.assertRaises(ValueError):
            panel_off.decode(frame('SKIP_REGION', 5, -16, 0, 0, refused(1, 0x4)), 1)
        with self.assertRaises(ValueError):  # a DPU word under a first-gate SKIP_CLOCK
            panel_off.decode(frame('SKIP_CLOCK', 8, -5, 0, 0, refused(len(panel_off.GATE) + 10, 0x34)), 1)
        # Clocks lost during the stability pause: first read set, no second INTF sample.
        paused = refused(N_ADMISSION - 2, 0x74)
        self.assertEqual(panel_off.decode(frame('SKIP_CLOCK', 8, -5, 0, 0, paused), 1)['outcome'], 'SKIP_CLOCK')
        with self.assertRaises(ValueError):
            panel_off.decode(frame('SKIP_CLOCK', 8, -5, 0, 0, refused(N_ADMISSION - 2, 0x34)), 1)

    def test_abort_records_prefix_and_never_restores(self):
        w = words(flags=0x3315, final=False)
        got = panel_off.decode(frame('ABORT_ERROR', 10, -5, 2, 1, w), 1)
        self.assertEqual((got['status'], got['packets_started'], got['packets_completed']), ('ABORTED', 2, 1))
        self.assertEqual(panel_off.decode(frame('ABORT_FINAL', 11, -5, 4, 4, words(flags=0xff11, final=False)), 1)['status'],
                         'ABORTED')
        # A restore that was written but did not read back is still an abort.
        self.assertEqual(panel_off.decode(frame('ABORT_FINAL', 11, -5, 4, 4, words(flags=0xff19)), 1)['status'], 'ABORTED')
        for bad in (frame('ABORT_ERROR', 10, -5, 2, 2, w), frame('ABORT_TIMEOUT', 10, -110, 0, 0, w),
                    frame('ABORT_ERROR', 10, -5, 2, 1, words(flags=0x331d, final=False)),
                    frame('ABORT_STATE', 10, -16, 2, 1, words(N_ADMISSION - 1, 0x3315, False))):
            with self.assertRaises(ValueError):
                panel_off.decode(bad, 1)

    def test_malformed(self):
        for bad in (frame()[:-1], frame().replace(b'DONE', b'MAYBE'), frame() + b'x',
                    frame().replace(b'PANELOFF2', b'PANELOFF1'), frame().replace(b' 00000001', b' 0000000G', 1)):
            with self.assertRaises(ValueError):
                panel_off.decode(bad, 1)

    def test_word_table_matches_module(self):
        header = (RESIDENT / 'g0q_dsi0_panel_off.h').read_text()
        body = header[header.index('enum g0q_word {'):header.index('G0Q_WORDS\n};')]
        self.assertIn('W_ICC_RC, W_FLAGS,', body)
        self.assertIn('W_FRAME2, W_TEAR2,', body)
        self.assertIn('#define G0Q_ADMISSION_WORDS (W_TEAR2 + 1)', header)
        self.assertEqual(len(panel_off.WORDS), 89)
        for name in panel_off.SKIPS + panel_off.ABORTS:
            self.assertIn('"%s"' % name, header)
        names = header[header.index('g0q_outcome_name[G0Q_OUTCOMES] = {'):]
        names = names[:names.index('};')]
        self.assertEqual(names.count('"') // 2, 2 + len(panel_off.SKIPS) + len(panel_off.ABORTS))

    def test_supply_decoder_unchanged(self):
        self.assertEqual(panel_supply.decode(b'PENDING\n', 0), dict(status='PENDING'))


class CollectTest(unittest.TestCase):
    """pc_service_hold.collect offline (rederive) path with recorded artifacts replaced by stubs."""

    def run_collect(self, display_raw, **flags):
        import tempfile
        tmp = Path(tempfile.mkdtemp())
        cal = tmp / 'calibration'
        cal.write_text(''.join(f'{i} {i % 400 + 1}\n' for i in range(13769)))
        tree, app, inode, boot = bytes(32), bytes(range(32)), 7, b'B' * 16
        stamps = [70000, 131000]
        recorded = {}
        saved = (hold.verify, hold.read, hold.verify_response, hold.ssh_read, hold.wire.released)
        hold.verify = lambda receipt: cal
        hold.verify_response = lambda raw, expected: dict(http_status=200, body_bytes=65)

        def read(path):
            name = path.name
            if name == 'http-get-intent.json':
                return dict(boot=boot.hex(), lease='st', sha256=app.hex())
            if name == 'http-response.json':
                return dict(complete=True, raw='00')
            return dict(at=recorded[name])
        hold.read = read

        def receive(name, verb):
            if verb == wire.RELEASE:
                return dict(station='st'), b'', boot, b'n', b''
            slot = int(name.split('-')[1])
            return dict(station='st', at=0), b'', boot, b'n', wire.WEB.pack(stamps[slot], tree, app, 33, 33, inode)

        def ssh_read(path, plan, keys, station, nonce, boot_, body, until, guard, power_decoder):
            slot = int(path.name.split('-')[1])
            stamp = stamps[slot]
            processed = 100
            line = f'POWER {slot} {stamp - 2000} {stamp - 1000} {processed} {processed % 400 + 1} 200 51200 100\n'.encode()
            return 'hostkey', [10**9, 62 * 10**9][slot], power_decoder(line + display_raw[slot])
        hold.ssh_read = ssh_read
        hold.wire.released = lambda *a, **k: None

        def reply(name, row, pkt, ans):
            recorded[name + '-send-intent.json'] = 10**12
        try:
            return hold.collect(tmp, receive, reply, None, 10**13, {}, dict(power_calibration={}, init_inode=inode,
                                installed_ssh={}), boot, 'st', 60000, tree, b'', app, b'', b'', minutes=3, **flags)
        finally:
            hold.verify, hold.read, hold.verify_response, hold.ssh_read, hold.wire.released = saved

    def test_completed_sequence_is_the_status(self):
        out = self.run_collect([b'PENDING\n', frame()], panel_off=True)
        self.assertEqual(out['status'], panel_off.STATUS)
        self.assertEqual(len(out['samples']), 2)
        self.assertEqual(out['samples'][0]['power']['display_off'], dict(status='PENDING'))
        self.assertEqual(out['samples'][1]['power']['display_off']['outcome'], 'DONE')

    def test_refusal_keeps_service_evidence_but_no_proof(self):
        out = self.run_collect([b'PENDING\n', frame('SKIP_AUTOREFRESH', 9, -16, 0, 0, refused())], panel_off=True)
        self.assertEqual(out['status'], 'NO_PROOF')
        self.assertEqual(out['samples'][1]['power']['display_off']['status'], 'SKIPPED')
        self.assertEqual(out['samples'][1]['http']['http_status'], 200)

    def test_malformed_result_fails_closed(self):
        with self.assertRaises(ValueError):
            self.run_collect([b'PENDING\n', b'PANELOFF2 DONE\n'], panel_off=True)

    def test_supply_path_unchanged_and_exclusive(self):
        supply = b'SUPPLY1 6 0 6' + b' 00000001' * 6 + b'\n'
        out = self.run_collect([b'PENDING\n', supply], supply=True)
        self.assertEqual(out['status'], panel_supply.STATUS)
        self.assertNotIn('display_off', out['samples'][1]['power'])
        with self.assertRaises(ValueError):
            self.run_collect([b'PENDING\n', frame()], supply=True, panel_off=True)


class CoordinatorSourceTest(unittest.TestCase):
    def test_one_attempt_after_first_accepted_sample(self):
        inc = (RESIDENT / 'g0q_dsi0_panel_off_handset.inc').read_text()
        self.assertIn('/sys/module/g0q_dsi0_panel_off/parameters/result', inc)
        self.assertEqual(inc.count('SYS_finit_module'), 1)
        self.assertIn('char line[1024]', inc)

    def test_module_never_writes_reset_phy_or_clock_registers(self):
        core = (RESIDENT / 'g0q_dsi0_panel_off.h').read_text()
        writable = core[core.index('static bool g0q_off_writable'):core.index('static void g0q_wr')]
        self.assertNotIn('SOFT_RESET', writable)
        self.assertNotIn('ERR_INT_MASK0', writable)
        for name in ('DSI_INT_CTRL', 'DSI_TPG_CTRL', 'DSI_TPG_DMA_INIT', 'DSI_DMA_CTRL', 'DSI_DMA_LEN',
                     'DSI_SW_TRIGGER', 'DSI_TPG_FIFO_RESET', 'DSI_FIFO_STATUS'):
            self.assertIn(name, writable)
        self.assertEqual(writable.count('case '), 8)
        self.assertIn('return v == G0Q_FIFO_OVERFLOW;', writable)
        self.assertIn('(BIT(10) | BIT(18) | BIT(22) | BIT(26) | BIT(30)) /* 0x44440400 */', core)
        self.assertIn('#define G0Q_DMA_CTRL_CLEAR (BIT(31) | BIT(30) | BIT(29) | BIT(26) | BIT(24))', core)
        self.assertIn('#define G0Q_DSI_CLKS_ON 0x23fu', core)
        module = (RESIDENT / 'g0q_dsi0_panel_off.c').read_text()
        for absent in ('pm_runtime_put', 'icc_put', 'module_exit', 'devm_ioremap', 'clk_prepare', 'clk_enable',
                       'clk_set_rate', 'regmap_write', 'regmap_update_bits', 'reset_control_assert'):
            self.assertNotIn(absent, module)
        self.assertIn('release_mem_region(G0Q_DISPCC, G0Q_DISPCC_SIZE)', module)

    def test_overlay_icc_and_clock_handles_match_mainline(self):
        dts = (RESIDENT / 'g0q_dsi0_panel_off.dts').read_text()
        self.assertIn('interconnects = <&gem_noc 2 3 &config_noc 14 3>;', dts)
        self.assertIn('QCOM_ICC_TAG_ACTIVE_ONLY', dts)
        self.assertNotIn('always tag', dts)
        self.assertIn('clocks = <&gcc 28>;', dts)
        self.assertIn('samsung,observed-gcc = <&gcc>;', dts)


class ReleaseRegistrationTest(unittest.TestCase):
    def setUp(self):
        self.root = SRC.parents[2]
        self.image = dict(schema='s22plus-mainline-dsi0-panel-off-v1', profile=task.profile.PROFILE,
                          runtime_sources={})

    def test_registered_as_three_minute_m4_successor(self):
        release = m4.release(self.image)
        self.assertIs(release, m4.PC_PANEL_OFF)
        self.assertTrue(task.profile.m4_image(self.image))
        self.assertIn(release, m4.COLD_SERVICES)
        self.assertEqual(m4.PC_MINUTES[release], 3)
        self.assertEqual(release.status, panel_off.STATUS)
        self.assertEqual(release.previous_owner, m4.PC_SUPPLY.owner)
        self.assertIn(str(Path(release.review).relative_to('workspace/public/src')), backend.BACKEND_RUNTIME_IMPORTS)

    def test_source_paths_include_panel_off_and_shared_observers(self):
        paths = task.source_paths(self.root, image=self.image)
        for name in ('g0q_dsi0_panel_off.c', 'g0q_dsi0_panel_off.h', 'g0q_dsi0_panel_off.dts',
                     'g0q_dsi0_panel_off_handset.inc', 'g0q_oled_handoff.h'):
            with self.subTest(source=name):
                self.assertIn(RESIDENT / name, paths)
        for name in ('panel_off.py', 'panel_supply.py', 'pc_day_observation.py', 'pc_service_hold.py',
                     'local_service_reboot.py', 'apt_inspect/dependencies.py'):
            with self.subTest(source=name):
                self.assertIn(RESIDENT.parent / name, paths)
        supply_paths = task.source_paths(self.root, image=dict(self.image, schema=m4.PC_SUPPLY.schema))
        self.assertIn(RESIDENT.parent / 'panel_supply.py', supply_paths)
        self.assertNotIn(RESIDENT.parent / 'panel_off.py', supply_paths)

    def test_live_validation_requires_both_panel_off_adoption_references(self):
        profile = task.profile
        lane = task.target.lane
        adb = Path('/usr/bin/adb').resolve()
        rollback = dict(path='workspace/private/fixture', sha256='b' * 64, size=1)
        fixed = dict(transport=dict(odin={}), rollback=dict(ap=rollback),
                     start_health=dict(boot_sha256='a' * 64, supporting_partition_sha256={}))
        value = dict(schema=profile.TASK_SCHEMA, target=dict(serial='fixture', topology=lane.SOURCE_TOPOLOGY),
                     lane={}, N=self.image, E=None, A=dict(ap=dict(rollback, path=str(self.root / rollback['path'])),
                     partition_sha256=dict(boot='a' * 64)), adb=dict(path=str(adb)), odin={}, host_installation={},
                     review={}, recovery_evidence={}, operations=[profile.OPERATION], seconds=profile.SECONDS,
                     operation_budget=1, recovery_mode='attended', reentry=False, hud=False, usb_reconnect=False,
                     admission=None, prior_terminal=None, runtime_scope={}, mainline_access={})
        installation = dict(uid=task.os.getuid(), topology=lane.CANDIDATE_TOPOLOGY.removeprefix('usb:'))
        for has_heading, has_anchor in ((False, True), (True, False), (True, True)):
            details = (b'### Read-only installed lighttpd service boot\n'
                       b'### S22+ M4 one service file across two boots\n')
            target = Path(profile.POLICY).name.encode() + (
                b'\n#read-only-installed-lighttpd-service-boot\n#s22-m4-one-service-file-across-two-boots\n')
            if has_heading:
                details += b'### Short attended DSI0 panel-off trial\n'
            if has_anchor:
                target += b'#short-attended-dsi0-panel-off-trial\n'
            docs = {self.root / task.tasks.DETAILS: details, self.root / task.tasks.TARGET_CONTRACT: target,
                    self.root / 'AGENTS.md': task.digest(details).encode(),
                    self.root / profile.POLICY: b'Status: **REVIEW_GATED_CAPABILITY**'}
            with self.subTest(heading=has_heading, anchor=has_anchor), ExitStack() as stack:
                for obj, name, result in ((task, 'capability', {}), (task, 'validate_access', None),
                                         (task, 'verify', self.root / 'installation'), (lane, 'validate_binding', None),
                                         (profile, 'image_binding', {}), (profile.codec, 'has_ssh', False)):
                    stack.enter_context(mock.patch.object(obj, name, return_value=result))
                records = {self.root / task.tasks.PROFILE: fixed, self.root / 'installation': installation}
                stack.enter_context(mock.patch.object(task, 'read', side_effect=records.__getitem__))
                stack.enter_context(mock.patch.object(task, 'read_bytes', side_effect=docs.__getitem__))
                if has_heading and has_anchor:
                    self.assertIs(task.validate_task(self.root, value, live=True, require_android=False), value)
                else:
                    with self.assertRaisesRegex(ValueError, 'short attended DSI0 panel-off scope not adopted'):
                        task.validate_task(self.root, value, live=True, require_android=False)

    def test_terminal_exposes_status_and_service_samples(self):
        for status in (panel_off.STATUS, 'NO_PROOF'):
            samples = [{'power': {'display_off': {'status': 'PENDING'}}}]
            proof = dict(status=status, samples=samples, http={'http_status': 200}, write_commands=0, write_blocks=0)
            with self.subTest(status=status), mock.patch.object(session.access, 'rederive', return_value={'proof': proof}), \
                    mock.patch.object(session, 'link_fact', side_effect=lambda adapter, request, result: result):
                result = session.terminal(None, {'N': self.image}, recovered=True)
            self.assertEqual(result['panel_off_status'], status)
            self.assertEqual(result['observed_service_samples'], samples)


if __name__ == '__main__':
    unittest.main()
