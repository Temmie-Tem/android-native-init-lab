"""Decode the single cached DSI0 panel-off result returned by the pinned installed SSH command.

The module emits one line (g0q_dsi0_panel_off.h, g0q_off_format):
``PANELOFF1 <outcome> <stage> <rc> <started> <completed>`` and 68 raw words, each
eight lowercase hex digits or ``xxxxxxxx`` when that register was never read.
A completed transmission is evidence of four clean DSI DMA completions only;
panel extinction needs its own observation.
"""
import re

STATUS = 'AUTHENTICATED_G0Q_DSI0_OFF_SEQUENCE'
FIELD = 'display_off'
WORDS = (
    'cc_mdss_gdsc', 'cc_mdss_ahb', 'cc_mdss_mdp', 'cc_byte0', 'cc_byte0_intf', 'cc_pclk0', 'cc_esc0',
    'cc_mdp_lut', 'cc_vsync', 'cc_mdp_rcg_cmd', 'cc_mdp_rcg_cfg', 'cc_byte0_rcg_cmd', 'cc_byte0_rcg_cfg',
    'cc_pclk0_rcg_cmd', 'cc_pclk0_rcg_cfg',
    'ctl0_intf_active', 'ctl1_intf_active', 'ctl2_intf_active', 'ctl3_intf_active', 'ctl4_intf_active',
    'ctl5_intf_active', 'intf1_autorefresh', 'intf1_frame_count', 'intf1_tear_line',
    'dsi_hw_version', 'dsi_ctrl', 'dsi_status', 'dsi_fifo_status', 'dsi_dma_ctrl', 'dsi_dma_len',
    'dsi_ack_err', 'dsi_trig_ctrl', 'dsi_lane_status', 'dsi_dln0_phy_err', 'dsi_timeout', 'dsi_dma_sched',
    'dsi_dma_sched2', 'dsi_err_int_mask0', 'dsi_int_ctrl', 'dsi_clk_status', 'dsi_tpg_ctrl',
    'dsi_tpg_fifo_status', 'dsi_cphy', 'dsi_split', 'dsi_version',
    'phy_pll_cntrl', 'pll_status_one',
    *(f'packet{n}_{k}' for n in range(1, 5) for k in ('int_ctrl', 'fifo_status', 'elapsed_us')),
    'final_status', 'final_fifo_status', 'final_int_ctrl',
    'last_ack_err', 'last_dln0_phy_err', 'last_timeout', 'last_clk_status',
    'icc_rc', 'flags',
)
assert len(WORDS) == 68
SKIPS = ('SKIP_NODE', 'SKIP_DRIVER_BOUND', 'SKIP_REGION', 'SKIP_POWER', 'SKIP_ICC', 'SKIP_GCC', 'SKIP_IRQ',
         'SKIP_MAP', 'SKIP_CLOCK', 'SKIP_VERSION', 'SKIP_ROUTE', 'SKIP_AUTOREFRESH', 'SKIP_READ', 'SKIP_MODE',
         'SKIP_BUSY', 'SKIP_ULPS', 'SKIP_PLL', 'SKIP_FIFO', 'SKIP_ERROR', 'SKIP_TRIGGER', 'SKIP_PENDING_IRQ',
         'SKIP_LINK')
ABORTS = ('ABORT_CLOCK', 'ABORT_STATE', 'ABORT_ERROR', 'ABORT_TIMEOUT', 'ABORT_ACK', 'ABORT_FINAL',
          'FAIL_WHITELIST')
# Refusals before the safe-access gate read no display register at all.
PRE_GATE = SKIPS[:8]
F_ANY_WRITE, F_RESTORED = 1, 8
OUTCOME = rb'(DONE|' + b'|'.join(s.encode() for s in SKIPS + ABORTS) + rb')'
FRAME = re.compile(rb'PANELOFF1 ' + OUTCOME + rb' ([1-9]|1[0-2]) (0|-[1-9][0-9]{0,3}) ([0-4]) ([0-4])' +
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
    flags = words['flags']
    read = [k for k in WORDS[:47] if words[k] is not None]
    if rc < -4095 or completed > started or (outcome == 'DONE') != (rc == 0):
        raise ValueError('inconsistent panel-off counters')
    if outcome == 'DONE':
        ok = (started == completed == 4 and stage == 12 and flags is not None and flags & F_RESTORED and
              len(read) == 47)
        status = 'OFF_SEQUENCE_COMPLETED'
    elif outcome in SKIPS:
        ok = started == completed == 0 and not (flags or 0) & F_ANY_WRITE
        if outcome in PRE_GATE:
            ok = ok and not read
        elif outcome == 'SKIP_CLOCK':
            ok = ok and not [k for k in read if not k.startswith('cc_')]
        status = 'SKIPPED'
    else:
        expected = 4 if outcome == 'ABORT_FINAL' else started - 1
        ok = started >= 1 and completed == expected and not (flags or 0) & F_RESTORED
        status = 'ABORTED'
    if not ok:
        raise ValueError('inconsistent panel-off evidence')
    return dict(status=status, outcome=outcome, stage=stage, rc=rc, packets_started=started,
                packets_completed=completed, words=words)
