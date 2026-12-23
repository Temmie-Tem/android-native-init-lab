/* One PID1 attempt per RAM boot. The mailbox writer consumes its one
 * CONTROL1_W before bus I/O. No pending gate may reach peer polling. */
static int early_attempted;
static int early_console(void)
{
    deadline = 120000;
    if (early_attempted || getpid() != 1)
        return 0;
    early_attempted = 1;
    memset(&early_diag, 0, sizeof early_diag);
    early_diag.initial = MX_SKIPPED;
    early_diag.old_veto = 1;
    if (!guardian_alive() || !recovery_platform_ready() || usb())
        return early_stop(PLATFORM_BIND);
    mx_begin();
    if (mx.adapter_status != MX_ADAPTER_OK || !mx.events_total)
        return early_stop(ADAPTER_ID);
    early_diag.initial = mx.ev[0].ctrl1_status;
    if (!mx.have_last || !mx.initial_valid || early_diag.required ||
        mx.ic_changed || early_diag.initial != MX_OK)
        return early_stop(CONTROL_READ);
    /* The old aggregate would have refused here, even on COM_USB. */
    early_diag.old_veto = mx.io_errors != 0;
    if (!early_diag.first)
        early_diag.boot_ms = (uint32_t)mx_now();
    /* CONTROL1_R already returned COM_USB. Latch the existing no-write
     * gate before the first UDC tick, even if already enumerating. */
    if (mx.ev[0].ctrl1 == MX_COM_USB) {
        mx.prewrite_ctrl1 = MX_COM_USB;
        mx.gate = MX_GATE_NOT_OPEN;
    } else if (mx.ev[0].ctrl1 != MX_COM_OPEN) {
        return early_stop(CONTROL_READ);
    }
    while (mx.gate == MX_GATE_PENDING) {
        if (usleep(MX_TICK_MS * 1000) || !guardian_alive() ||
            now_ms() >= deadline - MX_TICK_GUARD_MS)
            return early_stop(GAP_WAIT);
        mx_tick();
        if (mx.ic_changed && !mx.route_writes)
            return early_stop(ATTACH_GATE);
    }
    /* The fresh pre-write read after the dwell can also see COM_USB. */
    if (mx.gate == MX_GATE_NOT_OPEN) {
        if (mx.prewrite_ctrl1 != MX_COM_USB || mx.route_writes)
            return early_stop(ATTACH_GATE);
    } else if (mx.gate != MX_GATE_WRITTEN || mx.route_writes != 1 ||
               mx.write_status != MX_OK || mx.write_echo != MX_CTRL1_WRITE) {
        return early_stop(COMMAND_RESULT);
    }
    /* Give enumeration one command gap, independent of reader presence. */
    if (usleep(MX_EVENT_COMMAND_GAP_MS * 1000) || !guardian_alive() ||
        now_ms() >= deadline - MX_TICK_GUARD_MS)
        return early_stop(GAP_WAIT);
    mx_tick();
    early_diag.decision = mx.route_writes ? WRITE_USB :
        (mx.ev[0].ctrl1 == MX_COM_USB ? SKIP_INITIAL : SKIP_FRESH);
    return 1;
}
