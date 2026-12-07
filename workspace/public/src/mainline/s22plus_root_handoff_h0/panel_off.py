"""Decode the single cached DSI0 panel-off result returned by the pinned installed SSH command.

The module emits one line (g0q_dsi0_panel_off.h, g0q_off_format):
``PANELOFF2 <outcome> <stage> <rc> <started> <completed>`` and 89 raw words, each
eight lowercase hex digits or ``xxxxxxxx`` when that register was never read.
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
WORDS = (
    *GATE,
    'cc_mdp_lut', 'cc_vsync', 'cc_mdp_rcg_cmd', 'cc_mdp_rcg_cfg', 'cc_byte0_rcg_cmd', 'cc_byte0_rcg_cfg',
    'cc_pclk0_rcg_cmd', 'cc_pclk0_rcg_cfg',
    'dsi_hw_version',
    *(f'ctl{n}_intf_active' for n in range(6)), *(f'ctl{n}_status' for n in range(6)),
    'intf1_autorefresh', 'intf1_status', 'intf1_frame_count', 'intf1_tear_line',
    'dsi_ctrl', 'dsi_status', 'dsi_fifo_status', 'dsi_dma_ctrl', 'dsi_dma_len',
    'dsi_ack_err', 'dsi_trig_ctrl', 'dsi_lane_status', 'dsi_dln0_phy_err', 'dsi_timeout', 'dsi_dma_sched',
    'dsi_dma_sched2', 'dsi_err_int_mask0', 'dsi_int_ctrl', 'dsi_clk_ctrl', 'dsi_clk_status', 'dsi_tpg_ctrl',
    'dsi_tpg_fifo_status', 'dsi_cphy', 'dsi_split', 'dsi_version',
    'phy_pll_cntrl', 'pll_status_one',
    'intf1_frame_count_2', 'intf1_tear_line_2',
    'tpg_fifo_status_cleared', 'fifo_status_cleared',
    *(f'packet{n}_{k}' for n in range(1, 5) for k in ('int_ctrl', 'fifo_status', 'elapsed_us')),
    'final_status', 'final_fifo_status', 'final_int_ctrl_before_restore', 'final_fifo_status_cleared',
    'final_int_ctrl',
    'last_ack_err', 'last_dln0_phy_err', 'last_timeout', 'last_clk_status',
    'recheck_failed', 'recheck_value',
    'icc_rc', 'flags',
)
assert len(WORDS) == 89
ADMISSION = WORDS[:WORDS.index('intf1_tear_line_2') + 1]
FINAL = ('tpg_fifo_status_cleared', 'fifo_status_cleared', 'final_status', 'final_fifo_status',
         'final_int_ctrl_before_restore', 'final_fifo_status_cleared', 'final_int_ctrl')
SKIPS = ('SKIP_NODE', 'SKIP_DRIVER_BOUND', 'SKIP_REGION', 'SKIP_POWER', 'SKIP_ICC', 'SKIP_GCC', 'SKIP_IRQ',
         'SKIP_MAP', 'SKIP_CLOCK', 'SKIP_READ', 'SKIP_VERSION', 'SKIP_ROUTE', 'SKIP_AUTOREFRESH',
         'SKIP_SCANOUT', 'SKIP_DSI_CLOCK', 'SKIP_MODE', 'SKIP_BUSY', 'SKIP_ULPS', 'SKIP_PLL', 'SKIP_ERROR',
         'SKIP_FIFO', 'SKIP_TRIGGER', 'SKIP_LINK')
ABORTS = ('ABORT_CLOCK', 'ABORT_STATE', 'ABORT_ERROR', 'ABORT_TIMEOUT', 'ABORT_ACK', 'ABORT_FINAL',
          'FAIL_WHITELIST')
# Refusals before the safe-access gate read no display or clock register at all.
PRE_GATE = SKIPS[:8]
F_ANY_WRITE, F_RESTORED, F_GATE2_FAILED = 1, 8, 64
# Odd INT_CTRL bits, the enables of the even W1C status bits (G0Q_INT_ENABLE).
INT_ENABLE = sum(1 << (b + 1) for b in (0, 8, 10, 12, 14, 16, 20, 24, 28, 30))
OUTCOME = rb'(DONE|' + b'|'.join(s.encode() for s in SKIPS + ABORTS) + rb')'
FRAME = re.compile(rb'PANELOFF2 ' + OUTCOME + rb' ([1-9]|1[0-2]) (0|-[1-9][0-9]{0,3}) ([0-4]) ([0-4])' +
                   len(WORDS) * rb' ([0-9a-f]{8}|x{8})' + rb'\n')
ERROR = re.compile(rb'(LOAD-ERROR|READ-ERROR) (-[1-9][0-9]{0,3})\n')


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
    if rc < -4095 or completed > started or (outcome == 'DONE') != (rc == 0):
        raise ValueError('inconsistent panel-off counters')
    if outcome == 'DONE':
        ok = (started == completed == 4 and stage == 12 and flags & F_RESTORED and full and
              all(words[k] is not None for k in FINAL) and
              words['final_int_ctrl'] & INT_ENABLE == words['dsi_int_ctrl'] & INT_ENABLE)
        status = 'OFF_SEQUENCE_COMPLETED'
    elif outcome in SKIPS:
        ok = started == completed == 0 and not flags & F_ANY_WRITE
        if outcome in PRE_GATE:
            # The overlay or probe may refuse before the attempt sets its flags word.
            ok = ok and not read and (words['flags'] is not None or stage <= 3)
        elif outcome == 'SKIP_CLOCK' and flags & F_GATE2_FAILED:
            # Clocks lost during the stability pause: first read set only.
            ok = ok and read == set(ADMISSION[:-2])
        elif outcome == 'SKIP_CLOCK':
            ok = ok and read <= set(GATE)
        else:
            # Every later refusal records the whole admission read set.
            ok = ok and full
        status = 'SKIPPED'
    else:
        expected = 4 if outcome == 'ABORT_FINAL' else started - 1
        restored_ok = outcome == 'ABORT_FINAL' and words['final_int_ctrl'] is not None
        ok = (started >= 1 and completed == expected and full and
              (not flags & F_RESTORED or restored_ok))
        status = 'ABORTED'
    if not ok:
        raise ValueError('inconsistent panel-off evidence')
    return dict(status=status, outcome=outcome, stage=stage, rc=rc, packets_started=started,
                packets_completed=completed, words=words)
