/* A CPU decision always uses a complete, validated sweep. Never count a
 * cached snapshot twice or retry a failed sensor. Leave the original
 * 750 ms CPU deadline, battery path and independent return owner intact. */
static int thermal(uint32_t *mc, int *skin)
{
    for (unsigned n=1;;n++) {
        uint64_t before=now_ms();
        if (!s4_scan(mc,skin)) return 0;
        unsigned zone=0;
        for (unsigned j=1;j<ZONES;j++)
            if (mc[j]>mc[zone]) zone=j;
        if (mc[zone]<S4_CPU_STOP_MC) return 1;
        if (n==S4_CONFIRM || life->battery>=45000 || life->battery<0 ||
            life->failed || life->stopped) {
#if defined(SERVER6) || defined(SERVER7)
            life->slot_heat=mc[zone];
#endif
            acm_note("hot-zone",zone);
            acm_note("hot-scan-ms",now_ms()-before);
            return 1;
        }
        if (s4_error(usleep(S4_POLL_MS*1000),"cpu_resample")) return 0;
    }
}
