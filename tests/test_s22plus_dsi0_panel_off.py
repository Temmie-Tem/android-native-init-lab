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


N_ADMISSION = len(panel_off.ADMISSION)  # 64: gate, record-only, pre-drain read set, second INTF1 sample
N_WORDS = len(panel_off.WORDS)  # 144
IDX = {k: i for i, k in enumerate(panel_off.WORDS)}
F_DRAINED, F_AR_OFF = panel_off.F_DRAINED, panel_off.F_AR_INHERITED_OFF
F_TE, F_AR = panel_off.F_TE_WRITTEN, panel_off.F_AR_WRITTEN
DONE_FLAGS = 0x0001ff9f | F_DRAINED | F_AR_OFF  # inherited autorefresh off: no INTF1 write
TE0, AR0 = 0x001807d0, 0x80000002  # TE connected (BIT 20); the live autorefresh word


def h(v):
    return f'{v:08x}'


# A post-drain read set that satisfies the post-drain predicates: one INTF1 route on CTL0,
# CTL0 scheduler idle (BIT(0) SET), timing engine off, write pointer parked at vdisplay,
# DSI idle, all lane FIFOs empty.
POST_IDLE = dict(post_ctl0_intf_active=2, post_ctl1_intf_active=0, post_ctl2_intf_active=0,
                 post_ctl3_intf_active=0, post_ctl4_intf_active=0, post_ctl5_intf_active=0,
                 post_ctl0_status=1, post_intf1_status=0, post_intf1_tear_line=2340, post_dsi_status=0,
                 post_dsi_fifo_status=0x11111310, post_dsi_int_ctrl=0x02000000)


def drain_words(mode):
    if mode == 'off':  # nothing to drain, both words inherited and unchanged
        return dict(drain_te_saved=TE0, drain_autorefresh_saved=2, post_intf1_te_vsync_config=TE0,
                    post_intf1_autorefresh=2, window_polls=25)
    return dict(drain_te_saved=TE0, drain_autorefresh_saved=AR0, drain_te_readback=TE0 & ~(1 << 20),
                drain_autorefresh_readback=2, drain_polls=4, drain_elapsed_us=8500, drain_last_tear_line=2340,
                drain_last_frame_count=0x141c, window_polls=25,
                post_intf1_te_vsync_config=TE0 & ~(1 << 20), post_intf1_autorefresh=2)


def words(read=N_ADMISSION, flags=DONE_FLAGS, final=True, post=True, drain='off', extra=()):
    """All pre-drain admission words read (or the first `read`), optionally a consistent drain
    and post-drain read set, the final words, the flags word."""
    w = ['00000001'] * read + [X] * (N_WORDS - read)
    if post:
        for k in panel_off.POST:
            w[IDX[k]] = '00000001'
        for k, v in POST_IDLE.items():
            w[IDX[k]] = h(v)
    if drain:
        for k, v in drain_words(drain).items():
            w[IDX[k]] = h(v)
    if final:
        for k in panel_off.FINAL:
            w[IDX[k]] = '00000001'
        w[IDX['final_int_ctrl']] = '02000000'
    for k, v in extra:
        w[IDX[k]] = v
    w[IDX['flags']] = f'{flags:08x}'
    return w


def frame(outcome='DONE', stage=14, rc=0, started=4, completed=4, w=None):
    w = words() if w is None else w
    return ('PANELOFF3 %s %d %d %d %d %s\n' % (outcome, stage, rc, started, completed, ' '.join(w))).encode()


def refused(read=N_ADMISSION, flags=0x12):
    return words(read, flags, final=False, post=False, drain=None)


def drain_abort(code=3, flags=0x1 | 0x2 | 0x10 | F_TE | F_AR, extra=()):
    """ABORT_DRAIN after both INTF1 writes: pre-drain set, saved words, first failure."""
    w = words(flags=flags, final=False, post=False, drain=None,
              extra=(('drain_te_saved', h(TE0)), ('drain_autorefresh_saved', h(AR0)),
                     ('drain_failure', h(code << 16 | IDX['intf1_tear_line'])), ('drain_failure_value', h(1170)),
                     *extra))
    return w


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
        # PANELOFF3 grew from 89 to 144 words (842 -> 1337 bytes); the handset buffer was raised
        # from 1024 to 1536 and the installed SSH reader caps stdout at 2048 bytes.
        longest = frame('SKIP_DRIVER_BOUND', 14, -4095, 4, 4, refused())
        self.assertEqual(len(longest), panel_off.LINE_MAX)
        self.assertLess(len(longest), panel_off.HANDSET_BUFFER)
        inc = (RESIDENT / 'g0q_dsi0_panel_off_handset.inc').read_text()
        self.assertIn('char line[%d];' % panel_off.HANDSET_BUFFER, inc)
        prefix = len(b'1000\n1000\n') + 37 + 65 + len(b'POWER 1 123000 124000 28115 401 200 51200 100\n')
        self.assertLess(prefix + panel_off.HANDSET_BUFFER, 2048)  # local_service_reboot read_stdout maximum

    def test_completed_sequence(self):
        got = panel_off.decode(frame(), 1)
        self.assertEqual((got['status'], got['packets_completed']), ('OFF_SEQUENCE_COMPLETED', 4))
        self.assertEqual(len(got['words']), 144)
        self.assertEqual(got['words']['flags'], DONE_FLAGS)

    def test_completed_after_drain_writes(self):
        flags = 0x0001ff9f | F_DRAINED | F_TE | F_AR
        got = panel_off.decode(frame(w=words(flags=flags, drain='written')), 1)
        self.assertEqual(got['status'], 'OFF_SEQUENCE_COMPLETED')
        self.assertEqual(got['words']['post_intf1_autorefresh'], 2)
        # TE already disconnected: only the autorefresh word is written.
        te_off = (('drain_te_saved', h(TE0 & ~(1 << 20))),)
        self.assertEqual(panel_off.decode(frame(w=words(flags=flags & ~F_TE, drain='written', extra=te_off)), 1)['outcome'],
                         'DONE')
        for bad in (words(flags=flags & ~F_TE, drain='written'),  # TE bit set but no TE write recorded
                    words(flags=flags, drain='written', extra=(('drain_autorefresh_readback', h(AR0)),)),
                    words(flags=flags, drain='written', extra=(('post_intf1_autorefresh', h(AR0)),)),
                    words(flags=flags, drain='written', extra=(('drain_last_tear_line', h(1170)),)),
                    words(flags=flags | F_AR_OFF, drain='written'),
                    words(flags=flags, drain='written', extra=(('drain_failure', h(3 << 16)),))):
            with self.assertRaises(ValueError):
                panel_off.decode(frame(w=bad), 1)

    def test_completed_needs_restore_four_packets_full_reads_and_restored_enables(self):
        bad_restore = words(extra=(('final_int_ctrl', '00000000'),))
        for bad in (frame(w=words(flags=DONE_FLAGS & ~8)), frame(completed=3), frame(stage=13), frame(rc=-5),
                    frame(w=words(flags=DONE_FLAGS & ~F_DRAINED)),
                    frame(w=words(extra=(('dsi_clk_ctrl', X),))), frame(w=words(extra=(('intf1_tear_line_2', X),))),
                    frame(w=words(extra=(('post_dsi_lane_status', X),))),
                    frame(w=words(extra=(('fifo_status_cleared', X),))), frame(w=bad_restore),
                    frame(w=words(extra=(('post_intf1_tear_line', h(1170)),))),  # pointer inside a frame
                    frame(w=words(extra=(('post_dsi_status', h(5)),))),  # DSI engine busy
                    frame(w=words(extra=(('post_dsi_fifo_status', h(0x1310)),))),  # HS FIFOs not empty
                    frame(w=words(extra=(('post_intf1_te_vsync_config', h(0)),)))):  # inherited word changed
            with self.assertRaises(ValueError, msg=bad):
                panel_off.decode(bad, 1)

    def test_ctl_status_bit0_set_is_idle(self):
        """r3 polarity: routed CTL_STATUS BIT(0) SET = scheduler idle (FYG8 sde_encoder_phys_cmd.c
        784-792, 834-841); CLEAR = busy. r2 gated the opposite and would have skipped every live run."""
        self.assertEqual(panel_off.CTL_STATUS_IDLE, 1)
        self.assertEqual(panel_off.decode(frame(w=words(extra=(('post_ctl0_status', '00000001'),))), 1)['outcome'], 'DONE')
        with self.assertRaises(ValueError):
            panel_off.decode(frame(w=words(extra=(('post_ctl0_status', '00000000'),))), 1)
        # Only the routed CTL counts: unrouted CTLs may read anything.
        self.assertEqual(panel_off.decode(frame(w=words(extra=(('post_ctl3_status', '00000000'),))), 1)['outcome'], 'DONE')
        header = (RESIDENT / 'g0q_dsi0_panel_off.h').read_text()
        self.assertIn('#define G0Q_CTL_IDLE BIT(0)', header)
        self.assertIn('784-792', header)
        self.assertIn('return s[W_CTLS0 + g0q_routed_ctl(&s[W_CTL0])] & G0Q_CTL_IDLE;', header)
        self.assertIn('if (!(v & G0Q_CTL_IDLE))', header)

    def test_drain_abort(self):
        got = panel_off.decode(frame('ABORT_DRAIN', 9, -110, 0, 0, drain_abort()), 1)
        self.assertEqual((got['status'], got['packets_started']), ('ABORTED', 0))
        self.assertEqual(got['drain_failure']['code'], 'TIMEOUT')
        self.assertEqual(panel_off.decode(frame('ABORT_DRAIN', 10, -16, 0, 0, drain_abort(9)), 1)['drain_failure']['code'],
                         'POST')
        # TE readback refused before the autorefresh write.
        self.assertEqual(panel_off.decode(frame('ABORT_DRAIN', 9, -16, 0, 0, drain_abort(1, 0x13 | F_TE)), 1)['outcome'],
                         'ABORT_DRAIN')
        for bad in (frame('ABORT_DRAIN', 9, -110, 1, 0, drain_abort()),  # a packet started
                    frame('ABORT_DRAIN', 9, -110, 0, 0, drain_abort(flags=0x13)),  # no INTF1 write recorded
                    frame('ABORT_DRAIN', 9, -110, 0, 0, drain_abort(flags=0x1b | F_TE | F_AR)),  # restored
                    frame('ABORT_DRAIN', 9, -110, 0, 0, drain_abort(1)),  # TE refusal yet autorefresh written
                    frame('ABORT_DRAIN', 11, -110, 0, 0, drain_abort()),  # admitted stage
                    frame('ABORT_DRAIN', 9, -110, 0, 0, drain_abort(13)),  # unknown failure code
                    frame('ABORT_DRAIN', 9, -110, 0, 0, drain_abort(extra=(('drain_autorefresh_saved', h(2)),))),
                    frame('ABORT_DRAIN', 9, -110, 0, 0, drain_abort(extra=(('dsi_ctrl', X),)))):
            with self.assertRaises(ValueError, msg=bad):
                panel_off.decode(bad, 1)

    def test_drain_abort_keeps_custody_and_pairs_rc_with_cause(self):
        held, released, stopped = 2, 4, 32
        base = 0x1 | held | 0x10 | F_TE | F_AR
        self.assertEqual(panel_off.decode(frame('ABORT_DRAIN', 9, -5, 0, 0, drain_abort(4, base | stopped)), 1)['drain_failure']['code'],
                         'GATE')
        for bad in (frame('ABORT_DRAIN', 9, -110, 0, 0, drain_abort(flags=base & ~held)),  # custody dropped
                    frame('ABORT_DRAIN', 9, -110, 0, 0, drain_abort(flags=base | released)),
                    frame('ABORT_DRAIN', 9, -16, 0, 0, drain_abort(3)),  # TIMEOUT without -ETIMEDOUT
                    frame('ABORT_DRAIN', 10, -110, 0, 0, drain_abort(9)),  # -ETIMEDOUT without TIMEOUT
                    frame('ABORT_DRAIN', 9, -5, 0, 0, drain_abort(4)),  # GATE without MMIO_STOPPED
                    frame('ABORT_DRAIN', 9, -16, 0, 0, drain_abort(4, base | stopped)),  # GATE without -EIO
                    frame('ABORT_DRAIN', 9, -110, 0, 0, drain_abort(extra=(('drain_autorefresh_saved', h(0x80010002)),)))):
            with self.assertRaises(ValueError, msg=bad):
                panel_off.decode(bad, 1)

    def test_sequencer_link_refusal_after_claim(self):
        """g0q_off_run(): a pre-TX refusal of g0q_oled_off_once() after the claim wrote INTF1 is
        ABORT_DRAIN/LINK (custody kept, no restore); without a write it is SKIP_LINK."""
        enolink = h(-67 & 0xffffffff)
        drained = 0x1 | 0x2 | 0x10 | F_TE | F_AR | F_DRAINED
        w = words(flags=drained, final=False, drain='written',
                  extra=(('drain_failure', h(13 << 16)), ('drain_failure_value', enolink)))
        got = panel_off.decode(frame('ABORT_DRAIN', 11, -67, 0, 0, w), 1)
        self.assertEqual((got['outcome'], got['drain_failure']['code']), ('ABORT_DRAIN', 'LINK'))
        skip = words(flags=0x4 | 0x10 | F_DRAINED | F_AR_OFF, final=False)
        self.assertEqual(panel_off.decode(frame('SKIP_LINK', 11, -67, 0, 0, skip), 1)['status'], 'SKIPPED')
        for bad in (frame('ABORT_DRAIN', 9, -67, 0, 0, w), frame('ABORT_DRAIN', 11, -110, 0, 0, w),
                    frame('ABORT_DRAIN', 11, -16, 0, 0, w),  # value does not match rc
                    frame('ABORT_DRAIN', 11, -67, 0, 0, words(flags=drained | 4, final=False, drain='written',
                          extra=(('drain_failure', h(13 << 16)), ('drain_failure_value', enolink)))),
                    frame('SKIP_LINK', 11, -67, 0, 0, words(flags=0x5 | 0x10 | F_DRAINED | F_AR_OFF, final=False)),
                    frame('SKIP_LINK', 11, -67, 0, 0, words(flags=0x4 | 0x10 | F_DRAINED | F_AR_OFF, final=False, post=False)),
                    frame('SKIP_LINK', 11, -67, 0, 0, words(flags=0x2 | 0x10 | F_DRAINED | F_AR_OFF, final=False)),
                    frame('SKIP_LINK', 9, -67, 0, 0, skip)):
            with self.assertRaises(ValueError, msg=bad):
                panel_off.decode(bad, 1)
        header = (RESIDENT / 'g0q_dsi0_panel_off.h').read_text()
        run = header[header.index('ret = g0q_oled_off_once(&ctx->attempt, &link);'):header.index('out:\n\tctx->env->finish(ctx);')]
        self.assertIn('g0q_drain_fail(ctx, G0Q_DF_LINK, 0, (u32)ret, 0);', run)
        self.assertIn('g0q_end(ctx, G0Q_ABORT_DRAIN, ret);', run)
        self.assertLess(run.index('G0Q_ABORT_DRAIN'), run.index('G0Q_SKIP_LINK'))

    def test_incomplete_and_unknown_words_are_rejected(self):
        self.assertFalse(panel_off.line_idle(0xffffffff))
        self.assertTrue(panel_off.line_idle(2340) and panel_off.line_idle(0) and not panel_off.line_idle(1170))
        for bad in (words(extra=(('post_intf1_tear_line', 'ffffffff'),)),
                    words(extra=(('intf1_autorefresh', h(0x80010002)),)),
                    words(extra=(('drain_autorefresh_saved', h(0x00010002)), ('post_intf1_autorefresh', h(0x00010002))))):
            with self.assertRaises(ValueError):
                panel_off.decode(frame(w=bad), 1)

    def test_packet_aborts_require_an_idle_post_drain_set(self):
        d = F_DRAINED | F_AR_OFF
        self.assertEqual(panel_off.decode(frame('ABORT_ERROR', 12, -5, 2, 1, words(flags=0x3315 | d, final=False)), 1)['status'],
                         'ABORTED')
        for k, v in (('post_ctl0_status', '00000000'), ('post_dsi_status', h(5)), ('post_intf1_tear_line', h(1170)),
                     ('post_dsi_fifo_status', h(0x1310))):
            with self.assertRaises(ValueError, msg=k):
                panel_off.decode(frame('ABORT_ERROR', 12, -5, 2, 1, words(flags=0x3315 | d, final=False, extra=((k, v),))), 1)

    def test_r2_format_is_rejected(self):
        line = ('PANELOFF2 SKIP_AUTOREFRESH 8 -16 0 0 ' + ' '.join(['00000001'] * 89) + '\n').encode()
        with self.assertRaises(ValueError):
            panel_off.decode(line, 1)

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
        # r3: the VSYNC branch is gated, so a first-gate refusal may record it.
        vsync = refused(len(panel_off.GATE), 0x34)
        vsync[IDX['cc_vsync']] = '80000000'
        self.assertEqual(panel_off.decode(frame('SKIP_CLOCK', 8, -5, 0, 0, vsync), 1)['outcome'], 'SKIP_CLOCK')
        # Clocks lost in the stability window of an inherited-off run: full pre-drain set, gate failure code.
        window = words(flags=0x34 | F_AR_OFF, final=False, post=False, drain=None,
                       extra=(('drain_failure', h(4 << 16)), ('drain_failure_value', h(0))))
        self.assertEqual(panel_off.decode(frame('SKIP_CLOCK', 8, -5, 0, 0, window), 1)['outcome'], 'SKIP_CLOCK')
        # Clocks lost during the stability pause: first read set, no second INTF sample.
        paused = refused(N_ADMISSION - 2, 0x74)
        self.assertEqual(panel_off.decode(frame('SKIP_CLOCK', 8, -5, 0, 0, paused), 1)['outcome'], 'SKIP_CLOCK')
        with self.assertRaises(ValueError):
            panel_off.decode(frame('SKIP_CLOCK', 8, -5, 0, 0, refused(N_ADMISSION - 2, 0x34)), 1)

    def test_abort_records_prefix_and_never_restores(self):
        d = F_DRAINED | F_AR_OFF
        w = words(flags=0x3315 | d, final=False)
        got = panel_off.decode(frame('ABORT_ERROR', 12, -5, 2, 1, w), 1)
        self.assertEqual((got['status'], got['packets_started'], got['packets_completed']), ('ABORTED', 2, 1))
        self.assertEqual(panel_off.decode(frame('ABORT_FINAL', 13, -5, 4, 4, words(flags=0xff11 | d, final=False)), 1)['status'],
                         'ABORTED')
        # A restore that was written but did not read back is still an abort.
        self.assertEqual(panel_off.decode(frame('ABORT_FINAL', 13, -5, 4, 4, words(flags=0xff19 | d)), 1)['status'], 'ABORTED')
        for bad in (frame('ABORT_ERROR', 12, -5, 2, 2, w), frame('ABORT_TIMEOUT', 12, -110, 0, 0, w),
                    frame('ABORT_ERROR', 12, -5, 2, 1, words(flags=0x331d | d, final=False)),
                    frame('ABORT_ERROR', 12, -5, 2, 1, words(flags=0x3315, final=False)),  # never drained
                    frame('ABORT_ERROR', 12, -5, 2, 1, words(flags=0x3315 | d, final=False, post=False)),
                    frame('ABORT_STATE', 12, -16, 2, 1, words(N_ADMISSION - 1, 0x3315 | d, False))):
            with self.assertRaises(ValueError):
                panel_off.decode(bad, 1)

    def test_malformed(self):
        for bad in (frame()[:-1], frame().replace(b'DONE', b'MAYBE'), frame() + b'x',
                    frame().replace(b'PANELOFF3', b'PANELOFF2'), frame().replace(b' 00000001', b' 0000000G', 1),
                    frame(stage=15)):
            with self.assertRaises(ValueError):
                panel_off.decode(bad, 1)

    def test_word_table_matches_module(self):
        header = (RESIDENT / 'g0q_dsi0_panel_off.h').read_text()
        body = header[header.index('enum g0q_word {'):header.index('G0Q_WORDS\n};')]
        self.assertIn('W_ICC_RC, W_FLAGS,', body)
        self.assertIn('W_FRAME2, W_TEAR2,', body)
        self.assertIn('W_TE, W_AUTOREFRESH, W_INTF_STATUS, W_FRAME, W_TEAR,', body)
        self.assertIn('W_DMA_LEN, W_STREAM_TOTAL, W_ACK,', body)
        self.assertIn('W_DRAIN_LINE, W_DRAIN_FRAME, W_WINDOW_POLLS, W_DRAIN_FAIL, W_DRAIN_FAIL_VAL,', body)
        self.assertIn('W_POST, W_POST_LAST = W_POST + W_PLL_STATUS - W_HW_VERSION,', body)
        self.assertIn('#define G0Q_ADMISSION_WORDS (W_TEAR2 + 1)', header)
        self.assertIn('"PANELOFF3 %s %u %d %u %u"', header)
        self.assertEqual(len(panel_off.WORDS), 144)
        self.assertEqual(len(panel_off.SNAPSHOT), 42)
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

    def test_unknown_decoder_selector_fails_closed(self):
        with self.assertRaisesRegex(ValueError, 'unknown panel-off decoder'):
            self.run_collect([b'PENDING\n', frame()], panel_off='v2')

    def test_retained_r2_decoder_reads_only_the_r2_format(self):
        from mainline.s22plus_root_handoff_h0 import panel_off_v1
        self.assertEqual(panel_off_v1.STATUS, panel_off.STATUS)
        self.assertEqual(panel_off_v1.FIELD, panel_off.FIELD)
        with self.assertRaises(ValueError):
            panel_off_v1.decode(frame(), 1)


class CoordinatorSourceTest(unittest.TestCase):
    def test_one_attempt_after_first_accepted_sample(self):
        inc = (RESIDENT / 'g0q_dsi0_panel_off_handset.inc').read_text()
        self.assertIn('/sys/module/g0q_dsi0_panel_off/parameters/result', inc)
        self.assertEqual(inc.count('SYS_finit_module'), 1)
        self.assertIn('char line[1536]', inc)

    def test_module_never_writes_reset_phy_or_clock_registers(self):
        core = (RESIDENT / 'g0q_dsi0_panel_off.h').read_text()
        writable = core[core.index('static bool g0q_off_writable'):core.index('static void g0q_wr')]
        self.assertNotIn('SOFT_RESET', writable)
        self.assertNotIn('ERR_INT_MASK0', writable)
        for name in ('DSI_INT_CTRL', 'DSI_TPG_CTRL', 'DSI_TPG_DMA_INIT', 'DSI_DMA_CTRL', 'DSI_DMA_LEN',
                     'DSI_SW_TRIGGER', 'DSI_TPG_FIFO_RESET', 'DSI_FIFO_STATUS'):
            self.assertIn(name, writable)
        # r3: exactly two INTF1 words added, each only as the saved word with one bit cleared.
        self.assertEqual(writable.count('case '), 10)
        self.assertIn('case G0Q_INTF1_TE_VSYNC:', writable)
        self.assertIn('v == (ctx->saved_te & ~G0Q_TE_EXTERNAL)', writable)
        self.assertIn('case G0Q_INTF1_AUTOREFRESH:', writable)
        self.assertIn('v == (ctx->saved_ar & ~G0Q_AR_ENABLE)', writable)
        self.assertIn('#define G0Q_INTF1_TE_VSYNC (G0Q_INTF1 + 0x288u)', core)
        self.assertIn('#define G0Q_INTF1_AUTOREFRESH (G0Q_INTF1 + 0x2b4u)', core)
        self.assertIn('#define G0Q_TE_EXTERNAL BIT(20)', core)
        self.assertIn('#define G0Q_AR_ENABLE BIT(31)', core)
        # Never restored or re-enabled; no debug-bus sequence 2, no tear write-count write.
        self.assertNotIn('| G0Q_AR_ENABLE', core)
        self.assertNotIn('| G0Q_TE_EXTERNAL', core)
        self.assertEqual(core.count('g0q_wr(ctx, G0Q_INTF1_'), 2)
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

    def test_drain_registered_as_successor_of_the_closed_r2_run(self):
        release = m4.release(dict(self.image, schema='s22plus-mainline-dsi0-panel-off-drain-v1'))
        self.assertIs(release, m4.PC_PANEL_OFF_DRAIN)
        self.assertIsNot(release, m4.PC_PANEL_OFF)
        self.assertIn(release, m4.COLD_SERVICES)
        self.assertEqual(m4.PC_MINUTES[release], 3)
        self.assertEqual(release.status, panel_off.STATUS)
        self.assertEqual(release.previous_owner, m4.PC_PANEL_OFF.owner)
        self.assertEqual(release.previous, '56945fc84380198513ea48038e143c373899abf9b055a4dc6be8539c04ae8437')
        self.assertEqual(release.scope, 'S22PLUS_FYG8_SHORT_DSI0_PANEL_OFF_DRAIN')
        self.assertNotEqual(release.owner, m4.PC_PANEL_OFF.owner)
        self.assertEqual(m4.PANEL_OFF_DECODER, {m4.PC_PANEL_OFF: 'v1', m4.PC_PANEL_OFF_DRAIN: True})
        self.assertIn(str(Path(release.review).relative_to('workspace/public/src')), backend.BACKEND_RUNTIME_IMPORTS)
        self.assertIn('mainline/s22plus_root_handoff_h0/panel_off_v1.py', backend.BACKEND_RUNTIME_IMPORTS)

    def test_drain_source_paths_add_the_retained_r2_decoder(self):
        drain = task.source_paths(self.root, image=dict(self.image, schema=m4.PC_PANEL_OFF_DRAIN.schema))
        historical = task.source_paths(self.root, image=self.image)
        self.assertIn(RESIDENT.parent / 'panel_off_v1.py', drain)
        self.assertNotIn(RESIDENT.parent / 'panel_off_v1.py', historical)
        self.assertEqual(set(drain) - set(historical), {RESIDENT.parent / 'panel_off_v1.py'})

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
        for schema, has_heading, has_anchor in ((s, h, a) for s in (self.image['schema'], m4.PC_PANEL_OFF_DRAIN.schema)
                                                for h, a in ((False, True), (True, False), (True, True))):
            value['N'] = dict(self.image, schema=schema)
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
            with self.subTest(schema=schema, heading=has_heading, anchor=has_anchor), ExitStack() as stack:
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
        for schema, status in ((s, t) for s in (self.image['schema'], m4.PC_PANEL_OFF_DRAIN.schema)
                               for t in (panel_off.STATUS, 'NO_PROOF')):
            samples = [{'power': {'display_off': {'status': 'PENDING'}}}]
            proof = dict(status=status, samples=samples, http={'http_status': 200}, write_commands=0, write_blocks=0)
            with self.subTest(schema=schema, status=status), \
                    mock.patch.object(session.access, 'rederive', return_value={'proof': proof}), \
                    mock.patch.object(session, 'link_fact', side_effect=lambda adapter, request, result: result):
                result = session.terminal(None, {'N': dict(self.image, schema=schema)}, recovered=True)
            self.assertEqual(result['panel_off_status'], status)
            self.assertEqual(result['observed_service_samples'], samples)


if __name__ == '__main__':
    unittest.main()
