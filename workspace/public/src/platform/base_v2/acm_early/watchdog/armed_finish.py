"""Opt-in changes after the existing early-owner overlay. No second owner."""

STUDY = "BV2-ARMED-FINISH-30M"


def render(folder, edit):
    # Use the same one-shot route witness and HMAC. The discriminator and
    # both timestamps are covered. No long-lived change to the STA1 service.
    edit(folder/"route.inc",
         ("after confirmed disable and close", "while still armed"),
         ("shutdown_note(unsigned kicks)", "shutdown_note(unsigned kicks, uint64_t now, uint64_t last)"),
         ("unsigned char packet[108]", "unsigned char packet[116]"),
         ('"BV2CLOSE"', '"BV2ARMED"'),
         ("apt_w64(packet+64,now_ms());", "apt_w64(packet+64,now);"),
         ("    apt_mac(packet,76,packet+76);", """    apt_w64(packet+76,last);
    apt_mac(packet,84,packet+84);"""))
    live = folder/"board_live.inc"
    edit(live,
         ("static int finish_watchdog(int fd, int result, const struct meter *m)",
          "static _Noreturn void finish_watchdog(unsigned kicks, int result, const struct meter *m)"),
         ("""    /* Only a complete healthy observation can disarm. DISABLECARD
     * clears WDOG_ACTIVE on success, so release cannot add a ping. */
    int options=WDIOS_DISABLECARD;
    if (ioctl(fd,WDIOC_SETOPTIONS,&options) || !read_state(-1,DISABLED,0,0,0))
        stop_armed(65);
    life->armed=0;
    return close(fd) ? 66 : 0;""",
          """    /* STATUS only. No keepalive, disable, write, close or process exit.
     * An active last close would itself ping. Let the guardian observe
     * stopped exactly as on an armed error, even if this datagram is lost. */
    char raw[168], tail;
    unsigned long ret, flags, age, extra;
    uint64_t last=life->last_ping;
    if (parameter(REG_PARAM "status",raw,sizeof raw) ||
        sscanf(raw,"%lu %lu %lu %lu%c",&ret,&flags,&age,&extra,&tail)!=4 ||
        ret || (flags!=1 && flags!=0x80000001UL) || age>=15000 ||
        !guardian_alive() || !within_limits(m,&now) || !in_window(last,now))
        stop_armed(65);
    shutdown_note(kicks,now,last);
    stop_armed(0);"""),
         (r'''    int rc=finish_watchdog(fd,result,&m);
    dprintf(2,"SOAK stopped reason=%d disarm=%d kicks=%u\n",result,rc,pings);
    if(!rc && !result)shutdown_note(pings);
    return rc?rc:result;''', '    finish_watchdog(pings,result,&m);'))


def faults(folder, edit):
    """Only the public VM gets selectors or an injected reset."""
    edit(folder/"board_live.inc", ("    shutdown_note(kicks,now,last);", r'''    vm_fds("finish",getpid());
    vm_counts("finish");
    dprintf(2,"VM finishing ms=%lu last=%lu kicks=%u\n",now,last,kicks);
    if (!strcmp(vm_mode,"reset")) {
        reboot(RB_AUTOBOOT);
        for (;;) pause();
    }
    shutdown_note(kicks,now,last);'''))
    edit(folder/"board_guard.inc", ("        if (life->stopped || t>=limit", r'''        if (life->stopped && !strcmp(vm_mode,"frozen")) {
            vm_counts("frozen");
            for (;;) pause();
        }
        if (life->stopped || t>=limit'''))
    edit(folder/"observe.inc", ("    reboot(RB_POWER_OFF);", '''    if (!strcmp(vm_mode,"blocked")) {
        vm_counts("blocked");
        for (;;) pause();
    }
    reboot(RB_POWER_OFF);'''))
