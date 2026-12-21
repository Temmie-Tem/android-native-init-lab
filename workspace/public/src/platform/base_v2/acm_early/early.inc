/* One PID1 attempt per RAM boot. The mailbox writer consumes its one
 * CONTROL1_W before bus I/O. No pending gate may reach peer polling. */
static int early_attempted;
static int early_console(void)
{
    deadline = 120000;
    if (early_attempted || getpid() != 1)
        return 0;
    early_attempted = 1;
    if (!guardian_alive() || !recovery_platform_ready() || usb())
        return 0;
    mx_begin();
    if (mx.adapter_status != MX_ADAPTER_OK || !mx.have_last || !mx.initial_valid ||
        mx.io_errors || mx.ic_changed || mx.ev[0].ctrl1_status != MX_OK)
        return 0;
    /* CONTROL1_R already returned COM_USB. Latch the existing no-write
     * gate before the first UDC tick, even if already enumerating. */
    if (mx.ev[0].ctrl1 == MX_COM_USB) {
        mx.prewrite_ctrl1 = MX_COM_USB;
        mx.gate = MX_GATE_NOT_OPEN;
    } else if (mx.ev[0].ctrl1 != MX_COM_OPEN) {
        return 0;
    }
    while (mx.gate == MX_GATE_PENDING) {
        if (usleep(MX_TICK_MS * 1000) || !guardian_alive() ||
            now_ms() >= deadline - MX_TICK_GUARD_MS)
            return 0;
        mx_tick();
        if (mx.ic_changed && !mx.route_writes)
            return 0;
    }
    /* The fresh pre-write read after the dwell can also see COM_USB. */
    if (mx.gate == MX_GATE_NOT_OPEN) {
        if (mx.prewrite_ctrl1 != MX_COM_USB || mx.route_writes)
            return 0;
    } else if (mx.gate != MX_GATE_WRITTEN || mx.route_writes != 1 ||
               mx.write_status != MX_OK || mx.write_echo != MX_CTRL1_WRITE) {
        return 0;
    }
    /* Give enumeration one command gap, independent of reader presence. */
    if (usleep(MX_EVENT_COMMAND_GAP_MS * 1000) || !guardian_alive() ||
        now_ms() >= deadline - MX_TICK_GUARD_MS)
        return 0;
    mx_tick();
    return 1;
}
