/* Console witness of the load. Its own process: it holds no health or
 * watchdog duty and keeps /dev/kmsg out of the unprivileged worker. */
#include <stdarg.h>
static void trace_line(int fd, const char *format, ...)
{
    char line[400];
    va_list ap;
    va_start(ap,format);
    int n=vsnprintf(line,sizeof line,format,ap);
    va_end(ap);
    if (n>0 && (size_t)n<sizeof line) {
        ssize_t sent=write(fd,line,n);
        (void)sent;
#ifdef STATION_VM
        dprintf(2,"%s",line); /* its console carries no kernel log */
#endif
    }
}

/* Host memory only, no firmware access. Absent without the real driver. */
static void driver_state(int fd)
{
    char line[300];
    FILE *f=fopen("/sys/module/brcmfmac/parameters/completion_stats","re");
    if (!f) return;
    for (unsigned n=0; n<12 && fgets(line,sizeof line,f); n++) {
        line[strcspn(line,"\n")]=0;
        trace_line(fd,"<6>BV2 wifi %s\n",line);
    }
    fclose(f);
}

static unsigned long long pcie_interrupts(int *seen)
{
    char line[512];
    unsigned long long sum=0;
    FILE *f=fopen("/proc/interrupts","re");
    *seen=0;
    while (f && fgets(line,sizeof line,f)) {
        char *p=strchr(line,':'), *end;
        if (!p || !strstr(p,"brcmf_pcie_intr")) continue;
        for (p++;;p=end) {
            unsigned long v=strtoul(p,&end,10);
            if (end==p) break;
            sum+=v;
            ++*seen;
        }
    }
    if (f) fclose(f);
    return sum;
}

static _Noreturn void load_trace(void)
{
    int fd=open("/dev/kmsg",O_WRONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
    if (fd<0) _exit(0);
    unsigned stage=UINT_MAX, mbit=0, loss=0, blocks=0;
    uint64_t next=0, fast=0, detail=0;
    while (!life->returning && !life->stopped) {
        uint64_t now=now_ms();
        int changed=stage!=life->load_stage || mbit!=life->load_mbit;
        int lost=!loss && life->wlan_loss;
        if (lost) {
            loss=life->wlan_loss;
            trace_line(fd,"<4>BV2 wifi lost=%u ms=%llu, run and USB continue\n",
                       loss,(unsigned long long)now);
        }
        if (changed || lost) fast=now+10000;
        if (changed || lost || now>=next) {
            unsigned run=0, all=0, done=life->load_blocks;
            int cpus;
            unsigned long long irq=pcie_interrupts(&cpus);
            FILE *f=fopen("/proc/loadavg","re");
            if (f) {
                if (fscanf(f,"%*s %*s %*s %u/%u",&run,&all)!=2) run=all=0;
                fclose(f);
            }
            stage=life->load_stage;
            mbit=life->load_mbit;
            trace_line(fd,"<6>BV2 load ms=%llu step=%u workers=%u mbit=%u run=%u/%u irq=%llu cpus=%d "
                       "blocks=%u new=%u gap=%u peak=%d shed=%u loss=%u\n",
                       (unsigned long long)now,stage,(unsigned)life->workers,mbit,run,all,irq,cpus,
                       done,done-blocks,(unsigned)life->worker_gap,(int)life->peak,
                       (unsigned)life->shed,loss);
            blocks=done;
            next=now+(now<fast?500:5000);
        }
        if (changed || lost || now>=detail) {
            driver_state(fd);
            detail=now+(now<fast?5000:60000);
        }
        usleep(100000);
    }
    _exit(0);
}
