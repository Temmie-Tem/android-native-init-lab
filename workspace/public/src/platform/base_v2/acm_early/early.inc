/* PID 1 only, after the independent return owner is ready. No host ACK.
 * Keep the original 200 ms sampling, 3 s dwell and mx_route final checks.
 * Do not pass a pending gate on to the post-permit peer polling loop. */
static int early_console(void)
{
    deadline = 120000;
    if (getpid() != 1 || !guardian_alive() || !recovery_platform_ready() || usb())
        return 0;
    mx_begin();
    if (mx.adapter_status != MX_ADAPTER_OK || !mx.have_last || !mx.initial_valid ||
        mx.io_errors || mx.ev[0].ctrl1_status != MX_OK)
        return 0;
    while (mx.gate == MX_GATE_PENDING) {
        if (usleep(MX_TICK_MS * 1000) || !guardian_alive() ||
            now_ms() >= deadline - MX_TICK_GUARD_MS)
            return 0;
        mx_tick();
        if (mx.ic_changed && !mx.route_writes)
            return 0;
    }
    if (mx.gate != MX_GATE_WRITTEN || mx.route_writes != 1 ||
        mx.write_status != MX_OK || mx.write_echo != MX_CTRL1_WRITE)
        return 0;
    /* Give enumeration one command gap, independent of reader presence. */
    if (usleep(MX_EVENT_COMMAND_GAP_MS * 1000) || !guardian_alive() ||
        now_ms() >= deadline - MX_TICK_GUARD_MS)
        return 0;
    mx_tick();
    return 1;
}
