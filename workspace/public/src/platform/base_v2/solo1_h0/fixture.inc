/* H0 only. This input stands in for a missing trusted elapsed clock and
 * atomic debit. The UART is untrusted on any real machine. Never package. */
#ifndef STATION_VM
#error "solo1 has no handset continuation witness"
#endif

#define TEST_TOTAL_MS 500000ULL
static int continuation(void)
{
    char line[96], extra;
    unsigned starts;
    long long elapsed;
    uint64_t before=now_ms();
    dprintf(2,"SOLO read synthetic debit\n");
    struct pollfd p={0,POLLIN,0};
    int n=poll(&p,1,2000);
    if (!S4_TEST(n==1,"debit_ready",n,1,now_ms())) return 0;
    ssize_t got=read(0,line,sizeof line-1);
    if (!S4_TEST(got>0,"debit_bytes",got,1,now_ms())) return 0;
    line[got]=0;
    int fields=sscanf(line,"MODEL %u %lld %c",&starts,&elapsed,&extra);
    if (!S4_TEST(fields==2,"debit_fields",fields,2,now_ms()) ||
        !S4_TEST(starts>=2,"debit_min",starts,2,now_ms()) ||
        !S4_TEST(starts<=3,"debit_max",starts,3,now_ms()) ||
        !S4_TEST(elapsed>=(long long)before,"elapsed_min",elapsed,before,now_ms()) ||
        !S4_TEST(elapsed<(long long)TEST_TOTAL_MS,"elapsed_ms",elapsed,TEST_TOTAL_MS,now_ms()))
        return 0;
    /* Count the reply latency against the remaining trial. Never grant a
     * new per-boot duration. A planned bite needs time for the next boot. */
    uint64_t end=before+TEST_TOTAL_MS-(uint64_t)elapsed;
    unsigned reserve=starts==2 ? 200000 : 60000;
    if (!S4_TEST(end>now_ms()+reserve,"remaining_ms",end-now_ms(),reserve,now_ms()))
        return 0;
    life->test_end=end;
    life->test_start=starts;
    trial_log("synthetic_start",starts,3);
    trial_log("elapsed_ms",elapsed,TEST_TOTAL_MS);
    return 1;
}
