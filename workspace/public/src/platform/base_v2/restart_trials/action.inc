/* Called only on the coordinator's verified feed path. Never write or
 * close the watchdog on an experimental handoff. A failed check goes to
 * the unchanged armed Download path, without retrying the experiment. */
static void trial_after_feed(uint64_t start, const struct meter *m)
{
    uint64_t now=now_ms(), last=life->last_ping;
    if (!trial_route) return;
    if (now<start+75000) return;
    if (s4_due("effect_window_ms",now,start,82000) ||
        !s4_expect(life->slot60,"signed_slot60") ||
        !S4_TEST(life->usb>start,"usb_contact",life->usb,start,now) ||
        !S4_TEST(life->head>=3,"samples",life->head,3,now) ||
        !s4_expect(life->panel_bytes!=0,"panel_bytes") ||
        !s4_expect(guardian_alive(),"guardian") ||
        !within_limits(m,&now) || !s4_fresh("feed_age",last,now,1000))
        stop_armed(91);
    trial_log("verified_feed",last,32000);
#if TRIAL_STALL
    /* No more kicks. Continue sensing, including the gauge helper. */
    life->withheld=last;
    trial_log("withhold",now-last,38000);
#else
    /* Only the single guardian can call reboot. It rechecks at dispatch. */
    life->neutral=last;
    for (;;) pause();
#endif
}
