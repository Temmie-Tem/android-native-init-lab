/* Single writer, bounded history in the shared early/Debian RAM view.
 * Never touch a PMIC, take a lock or wait for a telemetry reader. */
enum { S5_LEN=448, S5_SLOTS=361 };
static char *history;
static void s5_setup(void)
{
    int fd=open("/debian/server5-health",O_CREAT|O_EXCL|O_RDWR|O_NOFOLLOW|O_CLOEXEC,0444);
    if (fd<0) return;
    size_t n=S5_LEN*S5_SLOTS;
    if (!ftruncate(fd,n)) {
        void *p=mmap(NULL,n,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
        if (p!=MAP_FAILED) history=p;
    }
    close(fd);
}

static unsigned long long s5_counter(const char *path)
{
    char buf[40]={0};
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if (fd<0) return 0;
    ssize_t n=read(fd,buf,sizeof buf-1);
    close(fd);
    return n>0 ? strtoull(buf,NULL,10) : 0;
}

static unsigned s5_vote(const char *text, const char *field)
{
    const char *v=strstr(text,field);
    return v ? strtoul(v+strlen(field),NULL,10) : 0;
}

static unsigned s5_free(void)
{
    struct sysinfo i;
    return sysinfo(&i) ? 0 : (uint64_t)i.freeram*i.mem_unit/1024;
}

static unsigned s5_peak;
static void s5_record(const struct sample *r)
{
    static unsigned initial, reconnects, was_up, drops;
    unsigned up=r->link && r->lease_s;
    if (was_up && !up) drops++;
    if (!was_up && up && drops) reconnects++;
    was_up=up;
    if (!history || !(r->seq%2)) return;
    if (!initial) initial=r->available_kib;
    unsigned observed=s5_counter("/run/reconnects");
    unsigned minute=(r->seq-1)/2;
    char line[S5_LEN], vote[1024]={0};
    int fd=open("/sys/devices/server3/bandwidth",O_RDONLY|O_CLOEXEC);
    if (fd>=0) {
        ssize_t got=read(fd,vote,sizeof vote-1);
        if (got<0) vote[0]=0;
        close(fd);
    }
    int n=snprintf(line,sizeof line,
        "S5 minute=%u uptime_s=%u remaining_s=%u probe_max_ms=%u cpu_max_mc=%u battery_mc=%d "
        "soc=%d current_ua=%d llcc_peak=%u ddr_peak=%u wifi=%u drops=%u reconnects=%u "
        "renew=%u lease_s=%u rx=%llu tx=%llu available_kib=%u free_kib=%llu slab_kib=%u growth_warn=%d",
        minute,r->uptime_s,SOAK_DURATION-60*minute,atomic_exchange(&life->probe_max,0),s5_peak,
        r->battery_mc,r->soc,r->current_ua,s5_vote(vote,"llcc_peak="),s5_vote(vote,"ddr_peak="),
        up,drops,observed>reconnects?observed:reconnects,r->renew,r->lease_s,
        s5_counter("/sys/class/net/wlan0/statistics/rx_packets"),
        s5_counter("/sys/class/net/wlan0/statistics/tx_packets"),r->available_kib,
        (unsigned long long)s5_free(),r->slab_kib,
        initial>r->available_kib+131072 || r->available_kib<131072);
    s5_peak=0;
    if (n<1 || n>=S5_LEN) return;
    char *dst=history+(minute%S5_SLOTS)*S5_LEN;
    __atomic_store_n(dst,0,__ATOMIC_RELEASE);
    memcpy(dst+1,line+1,n-1);
    memset(dst+n,' ',S5_LEN-n-1);
    dst[S5_LEN-1]='\n';
    __atomic_store_n(dst,'S',__ATOMIC_RELEASE);
}
