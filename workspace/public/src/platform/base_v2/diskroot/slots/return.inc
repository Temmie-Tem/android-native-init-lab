/* slot_state: idle 0, admission or active 1, verified 2, cancelled
 * before admission 3, failure after admission 4. Never renew state 0.
 * No block I/O, signal to PID 1 or watchdog descriptor in this path. */
static int request_disk_stop(uint64_t limit)
{
    life->slot_stop=1;
    int idle=0;
    atomic_compare_exchange_strong(&life->slot_state,&idle,3);
    uint64_t start=now_ms();
    while (life->slot_state==1) {
        uint64_t cpu=life->last_cpu,health=life->health,gauge=life->gauge_end,ping=life->last_ping;
        uint64_t t=now_ms();
#if defined(SERVER6) || defined(SERVER7)
        if (life->slot_heat>=S4_CPU_STOP_MC) break;
#ifdef SERVER7
        if (life->stopped || (life->slot_heat && !fresh(life->heat_at,t,S4_DRAIN_MS))) break;
#endif
#endif
        if (t>=limit || t-start>=5000 || life->failed || !life->armed ||
            life->peak<=0 || life->peak>=S4_STORAGE_STOP || life->battery<0 || life->battery>=45000 ||
            !fresh(cpu,t,750) || !fresh(gauge,t,35000) || !fresh(ping,t,15000) ||
            !fresh(health,t,5000)) break;
        usleep(10000);
    }
    int state=life->slot_state;
    if (state!=2 && state!=3) {
        acm_note("slot-release-state",state);
        acm_note("slot-release-required",2);
        return 0;
    }
    return 1;
}
