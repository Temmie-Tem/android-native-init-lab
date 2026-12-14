static int idle_publish(int ctl)
{
    perf.trace.meters=readings;
    perf.trace.meter_error=power_fault || experiment.error || !perf_seen || perf_status!=3;
    perf.trace.first=experiment.first;
    perf.trace.health_checks=health_checks;
    if (!long_ready || perf.trace.meter_error || perf.trace.error ||
        health_checks!=SUSTAIN_SECONDS || readings!=METER_SLOTS) return -1;
    memcpy(perf.trace.battery,history,sizeof history);
    /* No publication until DISABLED. Partial output has no terminal marker. */
    const unsigned char *src=(const unsigned char *)&perf.trace;
    uint64_t end=now_ms()+3000;
    size_t offset=0;
    while(offset<sizeof perf.trace) {
        struct pollfd p={ctl,POLLOUT,0};
        if(now_ms()>=end || now_ms()>=RUN_LIMIT || poll(&p,1,250)!=1 || p.revents!=POLLOUT)return -1;
        ssize_t n=send(ctl,src+offset,sizeof perf.trace-offset,MSG_NOSIGNAL|MSG_DONTWAIT);
        if(n<=0)return -1;
        offset+=n;
    }
    return 0;
}
