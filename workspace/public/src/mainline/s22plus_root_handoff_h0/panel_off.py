"""Decode the single cached DSI0 panel-off result returned by the pinned installed SSH command.

The module emits one line (g0q_dsi0_panel_off.h, g0q_off_format):
``PANELOFF3 <outcome> <stage> <rc> <started> <completed>`` and 144 raw words, each
eight lowercase hex digits or ``xxxxxxxx`` when that register was never read.
PANELOFF3 (r3) adds the INTF1 autorefresh drain: the pre-drain read set, the
drain words, and the post-drain read set the packet rechecks compare against.
A completed transmission is evidence of four clean DSI DMA completions only;
panel extinction needs its own observation.
"""
import re

STATUS = 'AUTHENTICATED_G0Q_DSI0_OFF_SEQUENCE'
FIELD = 'display_off'
GATE = (
    'cc_mdss_gdsc', 'cc_mdss_core_bcr', 'cc_mdss_ahb', 'cc_mdss_mdp', 'cc_byte0', 'cc_byte0_intf',
    'cc_pclk0', 'cc_esc0', 'gcc_disp_ahb', 'gcc_disp_hf_axi', 'gcc_display_bcr', 'gcc_hf_axi_clk_enabled',
)
# r3: the VSYNC branch is part of the safe-access gate ((CBCR & 0x80000001) == 1).
GATE_REQUIRED = (*GATE, 'cc_vsync')
SNAPSHOT = (
    'dsi_hw_version',
    *(f'ctl{n}_intf_active' for n in range(6)), *(f'ctl{n}_status' for n in range(6)),
    'intf1_te_vsync_config', 'intf1_autorefresh', 'intf1_status', 'intf1_frame_count', 'intf1_tear_line',
    'dsi_ctrl', 'dsi_status', 'dsi_fifo_status', 'dsi_dma_ctrl', 'dsi_dma_len', 'dsi_stream0_total',
    'dsi_ack_err', 'dsi_trig_ctrl', 'dsi_lane_status', 'dsi_dln0_phy_err', 'dsi_timeout', 'dsi_dma_sched',
    'dsi_dma_sched2', 'dsi_err_int_mask0', 'dsi_int_ctrl', 'dsi_clk_ctrl', 'dsi_clk_status', 'dsi_tpg_ctrl',
    'dsi_tpg_fifo_status', 'dsi_cphy', 'dsi_split', 'dsi_version',
    'phy_pll_cntrl', 'pll_status_one',
)
DRAIN = ('drain_te_saved', 'drain_autorefresh_saved', 'drain_te_readback', 'drain_autorefresh_readback',
         'drain_polls', 'drain_elapsed_us', 'drain_last_tear_line', 'drain_last_frame_count', 'window_polls',
         'drain_failure', 'drain_failure_value')
POST = tuple('post_' + k for k in SNAPSHOT)
WORDS = (
    *GATE,
    'cc_mdp_lut', 'cc_vsync', 'cc_mdp_rcg_cmd', 'cc_mdp_rcg_cfg', 'cc_byte0_rcg_cmd', 'cc_byte0_rcg_cfg',
    'cc_pclk0_rcg_cmd', 'cc_pclk0_rcg_cfg',
    *SNAPSHOT,
    'intf1_frame_count_2', 'intf1_tear_line_2',
    *DRAIN,
    *POST,
    'tpg_fifo_status_cleared', 'fifo_status_cleared',
    *(f'packet{n}_{k}' for n in range(1, 5) for k in ('int_ctrl', 'fifo_status', 'elapsed_us')),
    'final_status', 'final_fifo_status', 'final_int_ctrl_before_restore', 'final_fifo_status_cleared',
    'final_int_ctrl',
    'last_ack_err', 'last_dln0_phy_err', 'last_timeout', 'last_clk_status',
    'recheck_failed', 'recheck_value',
    'icc_rc', 'flags',
)
assert len(SNAPSHOT) == 42 and len(WORDS) == 144
# Pre-drain admission: gate, record-only branches, the pre-drain read set and its second INTF1 sample.
ADMISSION = WORDS[:WORDS.index('intf1_tear_line_2') + 1]
FINAL = ('tpg_fifo_status_cleared', 'fifo_status_cleared', 'final_status', 'final_fifo_status',
         'final_int_ctrl_before_restore', 'final_fifo_status_cleared', 'final_int_ctrl')
SKIPS = ('SKIP_NODE', 'SKIP_DRIVER_BOUND', 'SKIP_REGION', 'SKIP_POWER', 'SKIP_ICC', 'SKIP_GCC', 'SKIP_IRQ',
         'SKIP_MAP', 'SKIP_CLOCK', 'SKIP_READ', 'SKIP_VERSION', 'SKIP_ROUTE', 'SKIP_AUTOREFRESH',
         'SKIP_SCANOUT', 'SKIP_DSI_CLOCK', 'SKIP_MODE', 'SKIP_BUSY', 'SKIP_ULPS', 'SKIP_PLL', 'SKIP_ERROR',
         'SKIP_FIFO', 'SKIP_TRIGGER', 'SKIP_LINK')
ABORTS = ('ABORT_CLOCK', 'ABORT_STATE', 'ABORT_ERROR', 'ABORT_TIMEOUT', 'ABORT_ACK', 'ABORT_FINAL',
          'ABORT_DRAIN', 'FAIL_WHITELIST')
# Refusals before the safe-access gate read no display or clock register at all.
PRE_GATE = SKIPS[:8]
F_ANY_WRITE, F_REGIONS_HELD, F_REGIONS_RELEASED, F_RESTORED, F_MMIO_STOPPED, F_GATE2_FAILED = 1, 2, 4, 8, 32, 64
F_TE_WRITTEN, F_AR_WRITTEN, F_AR_INHERITED_OFF, F_DRAINED = 1 << 17, 1 << 18, 1 << 19, 1 << 20
ST_DRAINING, ST_DRAINED, ST_ADMITTED, ST_RESTORED = 9, 10, 11, 14
# g0q_drain_failure codes (W_DRAIN_FAIL >> 16).
DRAIN_FAILURES = {1: 'TE_READBACK', 2: 'AR_READBACK', 3: 'TIMEOUT', 4: 'GATE', 5: 'COUNTER', 6: 'READBACK',
                  7: 'ROUTE', 8: 'IDLE', 9: 'POST', 10: 'DRIFT', 11: 'READ', 12: 'AR_CONFIG', 13: 'LINK'}
DF_TIMEOUT, DF_GATE, DF_LINK = 3, 4, 13
TE_EXTERNAL, AR_ENABLE, VDISPLAY = 1 << 20, 1 << 31, 2340
AR_KNOWN = AR_ENABLE | 0xffff  # G0Q_AR_KNOWN: enable and frame count only
EBUSY, EIO, ETIMEDOUT, ENOLINK = 16, 5, 110, 67
# CTL_STATUS BIT(0) polarity (r3): SET = scheduler idle, CLEAR = busy (FYG8
# sde_encoder_phys_cmd.c 784-792, 834-841). r2 read it the other way round.
CTL_STATUS_IDLE = 1
# Odd INT_CTRL bits, the enables of the even W1C status bits (G0Q_INT_ENABLE).
INT_ENABLE = sum(1 << (b + 1) for b in (0, 8, 10, 12, 14, 16, 20, 24, 28, 30))
LANE_FIFOS_EMPTY = 0x11111000
OUTCOME = rb'(DONE|' + b'|'.join(s.encode() for s in SKIPS + ABORTS) + rb')'
FRAME = re.compile(rb'PANELOFF3 ' + OUTCOME + rb' ([1-9]|1[0-4]) (0|-[1-9][0-9]{0,3}) ([0-4]) ([0-4])' +
                   len(WORDS) * rb' ([0-9a-f]{8}|x{8})' + rb'\n')
ERROR = re.compile(rb'(LOAD-ERROR|READ-ERROR) (-[1-9][0-9]{0,3})\n')
# The longest well-formed line, and the handset reader's buffer (g0q_dsi0_panel_off_handset.inc).
LINE_MAX = len(b'PANELOFF3 SKIP_DRIVER_BOUND 14 -4095 4 4\n') + 9 * len(WORDS)
HANDSET_BUFFER = 1536


def routed_ctl(words, prefix=''):
    """Index of the CTL whose INTF_ACTIVE is exactly INTF1 (BIT(1)), or None."""
    hits = [n for n in range(6) if words[f'{prefix}ctl{n}_intf_active'] == 2]
    return hits[0] if len(hits) == 1 else None


def scheduler_idle(words, prefix=''):
    """Routed CTL scheduler idle: CTL_STATUS BIT(0) == CTL_STATUS_IDLE (set)."""
    n = routed_ctl(words, prefix)
    return n is not None and words[f'{prefix}ctl{n}_status'] & 1 == CTL_STATUS_IDLE


def line_idle(tear):
    if tear is None or tear == 0xffffffff:  # an incomplete read is never idle (C: tear != ~0U)
        return False
    line = tear & 0xffff
    return line == 0 or line >= VDISPLAY


def autorefresh_known(words):
    """Pre-drain and saved autorefresh words carry no bit outside enable and frame count."""
    return all(words[k] is not None and not words[k] & ~AR_KNOWN
               for k in ('intf1_autorefresh', 'drain_autorefresh_saved'))


def drain_consistent(words, flags, failure_ok=False):
    """The drain words describe either one inherited-off pass (no INTF1 write) or the
    exact one-bit clears of the saved words, read back, settled and published."""
    te, ar = words['drain_te_saved'], words['drain_autorefresh_saved']
    if te is None or ar is None or (words['drain_failure'] is not None and not failure_ok):
        return False
    if not autorefresh_known(words):
        return False
    post_te, post_ar = words['post_intf1_te_vsync_config'], words['post_intf1_autorefresh']
    if flags & F_AR_INHERITED_OFF:
        return (not flags & (F_TE_WRITTEN | F_AR_WRITTEN) and not ar & AR_ENABLE and
                (post_te, post_ar) == (te, ar) and words['drain_autorefresh_readback'] is None)
    expect_te = te & ~TE_EXTERNAL
    return (flags & F_AR_WRITTEN and bool(flags & F_TE_WRITTEN) == bool(te & TE_EXTERNAL) and
            ar & AR_ENABLE and words['drain_te_readback'] == expect_te == post_te and
            words['drain_autorefresh_readback'] == ar & ~AR_ENABLE == post_ar and
            (words['drain_polls'] or 0) >= 1 and words['drain_last_tear_line'] is not None and
            line_idle(words['drain_last_tear_line']))


def post_idle(words):
    """The post-drain read set satisfies the post-drain scanout/busy/FIFO predicates."""
    return (scheduler_idle(words, 'post_') and not words['post_intf1_status'] & 1 and
            line_idle(words['post_intf1_tear_line']) and not words['post_intf1_autorefresh'] & AR_ENABLE and
            not words['post_dsi_status'] & 0x8000001f and
            words['post_dsi_fifo_status'] & LANE_FIFOS_EMPTY == LANE_FIFOS_EMPTY)


def decode(raw, slot):
    if slot == 0 and raw == b'PENDING\n':
        return dict(status='PENDING')
    if slot != 1:
        raise ValueError('unexpected panel-off slot')
    error = ERROR.fullmatch(raw)
    if error:
        rc = int(error[2])
        if rc < -4095:
            raise ValueError('invalid panel-off reader error')
        return dict(status='UNAVAILABLE', source=error[1].decode(), rc=rc)
    frame = FRAME.fullmatch(raw)
    if not frame:
        raise ValueError('invalid cached panel-off result')
    outcome = frame[1].decode()
    stage, rc, started, completed = (int(x) for x in frame.groups()[1:5])
    words = {k: None if v == b'xxxxxxxx' else int(v, 16) for k, v in zip(WORDS, frame.groups()[5:])}
    flags = words['flags'] or 0
    read = {k for k in ADMISSION if words[k] is not None}
    full = read == set(ADMISSION)
    post_full = all(words[k] is not None for k in POST)
    failure = words['drain_failure']
    code = None if failure is None else failure >> 16
    intf_written = flags & (F_TE_WRITTEN | F_AR_WRITTEN)
    if rc < -4095 or completed > started or (outcome == 'DONE') != (rc == 0):
        raise ValueError('inconsistent panel-off counters')
    if code is not None and code not in DRAIN_FAILURES:
        raise ValueError('unknown drain failure')
    if intf_written and not flags & F_ANY_WRITE:
        raise ValueError('inconsistent panel-off write flags')
    if outcome == 'DONE':
        ok = (started == completed == 4 and stage == ST_RESTORED and flags & F_RESTORED and flags & F_DRAINED and
              full and post_full and all(words[k] is not None for k in FINAL) and
              drain_consistent(words, flags) and post_idle(words) and
              words['final_int_ctrl'] & INT_ENABLE == words['post_dsi_int_ctrl'] & INT_ENABLE)
        status = 'OFF_SEQUENCE_COMPLETED'
    elif outcome in SKIPS:
        ok = started == completed == 0 and not flags & F_ANY_WRITE and not intf_written and not flags & F_DRAINED
        if outcome in PRE_GATE:
            # The overlay or probe may refuse before the attempt sets its flags word.
            ok = ok and not read and (words['flags'] is not None or stage <= 3)
        elif outcome == 'SKIP_CLOCK' and flags & F_GATE2_FAILED:
            # Clocks lost during the pre-drain stability pause: first read set only.
            ok = ok and read == set(ADMISSION[:-2])
        elif outcome == 'SKIP_CLOCK' and code == DF_GATE:
            # Clocks lost in the stability window of an inherited-off run (no write).
            ok = ok and full and flags & F_AR_INHERITED_OFF
        elif outcome == 'SKIP_CLOCK':
            ok = ok and read <= set(GATE_REQUIRED)
        elif outcome == 'SKIP_LINK':
            # The sequencer refused after a write-free claim (autorefresh inherited off):
            # the claim's published post-drain set is complete and passed its predicates.
            ok = (started == completed == 0 and not flags & F_ANY_WRITE and not intf_written and full and
                  stage == ST_ADMITTED and flags & F_DRAINED and flags & F_AR_INHERITED_OFF and post_full and
                  drain_consistent(words, flags) and post_idle(words) and flags & F_REGIONS_RELEASED and
                  not flags & F_REGIONS_HELD)
        else:
            # Every later refusal records the whole pre-drain read set.
            ok = ok and full
        status = 'SKIPPED'
    elif outcome == 'ABORT_DRAIN':
        # Changed-state abort after an INTF1 write: zero packets, no restore, address custody kept.
        ok = (started == completed == 0 and intf_written and full and not flags & (F_RESTORED | F_AR_INHERITED_OFF) and
              flags & F_REGIONS_HELD and not flags & F_REGIONS_RELEASED and
              words['drain_te_saved'] is not None and words['drain_autorefresh_saved'] is not None and
              words['drain_autorefresh_saved'] & AR_ENABLE and autorefresh_known(words) and code is not None and
              (code != 1 or not flags & F_AR_WRITTEN) and
              (rc == -ETIMEDOUT) == (code == DF_TIMEOUT) and
              (rc == -EIO) == (code == DF_GATE) and (code != DF_GATE or flags & F_MMIO_STOPPED))
        if code == DF_LINK:
            # The sequencer refused after the claim drained and admitted: the published
            # post-drain set is complete and passed its predicates.
            ok = (ok and stage == ST_ADMITTED and flags & F_DRAINED and flags & F_AR_WRITTEN and post_full and
                  drain_consistent(words, flags, failure_ok=True) and post_idle(words) and
                  rc in (-EBUSY, -ENOLINK) and words['drain_failure_value'] == rc & 0xffffffff)
        else:
            ok = ok and stage in (ST_DRAINING, ST_DRAINED) and not flags & F_DRAINED and rc in (-EBUSY, -EIO, -ETIMEDOUT)
        status = 'ABORTED'
    else:
        expected = 4 if outcome == 'ABORT_FINAL' else started - 1
        restored_ok = outcome == 'ABORT_FINAL' and words['final_int_ctrl'] is not None
        ok = (started >= 1 and completed == expected and full and post_full and flags & F_DRAINED and
              drain_consistent(words, flags) and post_idle(words) and (not flags & F_RESTORED or restored_ok))
        status = 'ABORTED'
    if not ok:
        raise ValueError('inconsistent panel-off evidence')
    result = dict(status=status, outcome=outcome, stage=stage, rc=rc, packets_started=started,
                  packets_completed=completed, words=words)
    if code is not None:
        result['drain_failure'] = dict(code=DRAIN_FAILURES[code], detail=failure & 0xffff,
                                       value=words['drain_failure_value'])
    return result
