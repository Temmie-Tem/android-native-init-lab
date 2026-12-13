/* Only after the watchdog is ACTIVE and an installed service has signalled.
 * The selected mode is compiled in. No host parameter or user command. */
static pid_t perf_observer;
static int perf_seen,perf_status;
struct perf_masks { unsigned mode,cs,co,ca,ds,don,da; };
static struct perf_masks perf_snap[3];

static int perf_snapshot(unsigned slot,unsigned expect)
{
    char text[160],extra;
    struct perf_masks *v=&perf_snap[slot];
    return parameter("/sys/kernel/g0q_unused",text,sizeof text) ||
        sscanf(text,"%u %u %u %u %u %u %u%c",&v->mode,&v->cs,&v->co,&v->ca,
               &v->ds,&v->don,&v->da,&extra)!=7 || v->mode!=expect;
}

static int perf_apply(int ctl,uint64_t ping)
{
    if(perf_status || !perf_observer || now_ms()-ping>=2000)return -1;
    perf_status=1;
    if(perf_snapshot(0,0))return 0;
    for(unsigned j=1;j<=PERF_MODE;j++){
        if(now_ms()-ping>=2500)return -1;
        int fd=open("/sys/kernel/g0q_unused",O_WRONLY|O_NOFOLLOW|O_CLOEXEC);
        if(fd<0)return 0;
        ssize_t n=write(fd,j==1?"1\n":"2\n",2);
        if(close(fd) || n!=2)return 0;
    }
    if(perf_snapshot(1,PERF_MODE) || now_ms()-ping>=3000)return -1;
    perf_status=2;
    unsigned char mark=254;
    return send(ctl,&mark,1,MSG_NOSIGNAL|MSG_DONTWAIT)==1?0:-1;
}
