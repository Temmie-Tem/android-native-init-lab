/* One writer (the RAM sampling loop). A soft stop is latched only for
 * an active trial. Nothing here extends an existing deadline or feed. */
static int heat_close(int peak)
{
    static unsigned warm;
    static uint64_t previous;
    uint64_t t=now_ms();
    if (!life->slot_heat) {
        if (life->slot_state!=1 || peak<S4_CPU_DRAIN_MC) warm=0;
        else if (!warm || t-previous>=S4_POLL_MS) {
            previous=t;
            if (++warm<S4_CONFIRM) return 0;
            life->heat_at=t;
            life->slot_heat=peak;
            acm_note("cpu-drain-mc",peak);
        }
        return 0;
    }
    if (life->slot_state==1 && t-life->heat_at<S4_DRAIN_MS) return 0;
    life->slot_stop=1;
    s4_end("cpu_drain_mc",life->slot_heat,S4_CPU_DRAIN_MC,t);
    return 1;
}
