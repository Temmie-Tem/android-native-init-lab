/* Little-endian fixed SESSION record. Authenticated after disarm, never
 * interpreted as an action or a permit. Frequencies are 100 kHz units. */
struct cpu_row {
    uint16_t elapsed, peak, policy[3][3], chunks[3];
};
struct cpu_trace {
    uint32_t begin;
    uint16_t mode, error, zones, scans, longest_gap, stop_ms, count, workers;
    uint16_t range[3][4], peak[17], busy_ms[8], irq[2][3];
#if CPU_CASE>=5
    struct cpu_row rows[29];
#else
    struct cpu_row rows[27];
#endif
    struct { uint32_t mid_ns; uint16_t freq[3][2]; } after[5];
#if CPU_CASE>=5
    uint16_t http_ticks[78]; /* ceil to 10 us */
#endif
};
_Static_assert(sizeof(struct cpu_trace)==(CPU_CASE>=5?1156:944),"CPU trace layout");
static const unsigned domains[3]={0,4,7};
static int cpu_path(char *s,size_t n,unsigned j,const char *attr)
{
    if(j>=3)return -1;
    int len=snprintf(s,n,"/sys/devices/system/cpu/cpu%u/cpufreq/%s",domains[j],attr);
    return len<=0 || (size_t)len>=n?-1:0;
}
