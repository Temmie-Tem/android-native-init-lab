/* RAM only. Created before the mount namespaces split. The three fixed
 * records have independent writers. No open descriptor survives setup.
 * The return owner never waits for a reader, journald or another writer. */
#define S4_WIDTH 192
#ifdef STATION_VM
static uint64_t s4_vm_ns(void)
{
    struct timespec t={0};
    clock_gettime(CLOCK_BOOTTIME,&t);
    return t.tv_sec*1000000000ULL+t.tv_nsec;
}
#endif

static char *s4_page;
static void s4_line(int slot, const char *text)
{
    if (!s4_page) return;
    char *dst=s4_page+slot*S4_WIDTH;
    size_t n=strnlen(text,S4_WIDTH-1);
    __atomic_store_n(dst,' ',__ATOMIC_RELEASE);
    if (n>1) memcpy(dst+1,text+1,n-1);
    memset(dst+n,' ',S4_WIDTH-n-1);
    dst[S4_WIDTH-1]='\n';
    __atomic_store_n(dst,*text,__ATOMIC_RELEASE);
}

static void s4_setup(void)
{
    int saved=errno;
    int fd=open("/debian/server4-health",O_CREAT|O_EXCL|O_RDWR|O_NOFOLLOW|O_CLOEXEC,0444);
    if (fd>=0) {
        if (!ftruncate(fd,3*S4_WIDTH)) {
            void *page=mmap(NULL,3*S4_WIDTH,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
            if (page!=MAP_FAILED) {
                s4_page=page;
                s4_line(0,"S4_RUNNING");
                s4_line(1,"S4_WAITING");
                s4_line(2,"S4_IDLE");
            }
        }
        close(fd);
    }
    errno=saved;
}

static void s4_end(const char *name, int64_t value, int64_t limit, uint64_t at)
{
    int saved=errno;
    if (!atomic_exchange(&life->diag_claim,1)) {
        char line[S4_WIDTH];
        int n=snprintf(line,sizeof line,
            "S4_END name=%s value=%lld limit=%lld uptime_ms=%llu probe_ms=%llu last_ok_ms=%llu",
            name,(long long)value,(long long)limit,(unsigned long long)at,
            (unsigned long long)life->diag_start,(unsigned long long)life->health);
        if (n>0 && n<(int)sizeof line) {
            memcpy(life->diag_end,line,n+1);
            s4_line(0,line);
            /* Same nonblocking kernel log as boot.inc. One write, no retry. */
            int fd=open("/dev/kmsg",O_WRONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
            if (fd>=0) {
                char msg[S4_WIDTH+16];
                int len=snprintf(msg,sizeof msg,"<5>BV2 %s\n",line);
                if (len>0 && len<(int)sizeof msg) {
                    ssize_t sent=write(fd,msg,len);
                    (void)sent;
                }
                close(fd);
            }
#ifdef STATION_VM
            dprintf(2,"%s\n",line);
#endif
        }
    }
    errno=saved;
}

/* Every wrapper returns the unmodified predicate. Capture each compared
 * operand once, including atomics. Leave short circuit evaluation intact. */
#define S4_TEST(test,name,value,limit,at) \
    ((test) || (s4_end((name),(value),(limit),(at)),0))

static int s4_expect(int ok, const char *name)
{
    if (!ok) s4_end(name,0,1,now_ms());
    return ok;
}

static int s4_error(long rc, const char *name)
{
    if (rc) s4_end(name,rc,0,now_ms());
    return rc!=0;
}

static int s4_fresh(const char *name, uint64_t old, uint64_t at, uint64_t max)
{
    int ok=fresh(old,at,max);
    if (!ok) s4_end(name,old ? (int64_t)(at-old) : -1,max,at);
    return ok;
}

static int s4_due(const char *name, uint64_t at, uint64_t base, uint64_t max)
{
    int due=at>=base+max;
    if (due) s4_end(name,at-base,max,at);
    return due;
}

static int s4_reason(const struct sample *s)
{
    if (s->reason==HOT) {
        if (s->battery_mc>=45000) s4_end("battery_mc",s->battery_mc,45000,now_ms());
        else s4_end("cpu_mc",s->cpu_mc,S4_ACTIVE_STOP,now_ms());
    } else if (s->reason) {
        const char *name=s->reason==LEASE ? "lease" : s->reason==KEEPALIVE ? "keepalive" :
                         s->reason==SENSOR ? "sensor" : s->reason==LOST_LINK ? "link" : "meter";
        s4_end(name,s->reason,0,now_ms());
    }
    return s->reason;
}

static void s4_probe_start(uint64_t start)
{
    int saved=errno;
    char line[64];
    life->diag_start=start;
    snprintf(line,sizeof line,"S4_BEGIN start_ms=%llu",(unsigned long long)start);
    s4_line(2,line);
    errno=saved;
}

static void s4_probe_done(uint64_t start, uint64_t end, uint64_t previous)
{
    int saved=errno;
    char line[S4_WIDTH];
    snprintf(line,sizeof line,
             "S4_PROBE start_ms=%llu end_ms=%llu work_ms=%llu cycle_ms=%llu previous_age_ms=%llu",
             (unsigned long long)start,(unsigned long long)end,(unsigned long long)(end-start),
             (unsigned long long)(previous ? start-previous : 0),
             (unsigned long long)(previous ? end-previous : 0));
    s4_line(1,line);
#ifdef STATION_VM
    dprintf(2,"%s\n",line);
#endif
    errno=saved;
}
