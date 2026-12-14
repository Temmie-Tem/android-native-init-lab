/* H0 draft for the existing 180 s profile. The first read remains synchronous
 * before CPU admission. The helper has no control, release or watchdog FDs.
 * The number and limits of actual meter reads remain unchanged. */
_Static_assert(SUSTAIN_SECONDS == 180, "short rehearsal only");
#define METER_SLOTS (1 + SUSTAIN_SECONDS/60)
static struct long_meter history[11];
static unsigned power_fault,health_checks;
static int sampler_fd=-1;
static pid_t sampler_pid=-1;

struct sample_order {
    uint64_t ping, earliest, latest;
    unsigned slot;
};
struct sample_reply {
    struct sample_order order;
    struct idle_sample value;
};
static struct sample_order pending;

static void sampler_main(int fd,pid_t parent)
{
    if (prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent ||
        dup2(fd,3)!=3 || close_range(4,UINT_MAX,0) || close_range(0,2,0)) _exit(40);
    for(unsigned slot=1;slot<METER_SLOTS;slot++){
        struct sample_reply r={0};
        struct sample_order *q=&r.order;
        ssize_t received=recv(3,q,sizeof(*q),MSG_TRUNC);
        if(!received)_exit(0);
        if(received!=sizeof(*q) || q->slot!=slot ||
           !q->ping || q->earliest<q->ping || q->latest<q->earliest ||
           q->latest>=q->ping+2000) _exit(41);
        struct timespec due={q->earliest/1000,(q->earliest%1000)*1000000};
        int rc;
        do rc=clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&due,NULL);while(rc==EINTR);
#ifdef BACKUP_VM
        /* The test fixture withholds the second sensor response during a
         * full service poll interval. This block is absent from the board. */
        if(slot==1) usleep(1100000);
#endif
        r.value.ms=now_ms();
        if(rc || r.value.ms<q->earliest || r.value.ms>q->latest) _exit(42);
        readings=slot;
        r.value.power_error=meter_read(&r.value);
        if(send(3,&r,sizeof r,MSG_NOSIGNAL|MSG_DONTWAIT)!=sizeof r ||
           r.value.power_error) _exit(43);
    }
    _exit(0);
}

static int sampler_start(void)
{
    int fds[2];
    pid_t parent=getpid();
    if(sampler_fd>=0 || socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,fds))return -1;
    sampler_pid=fork();
    if(!sampler_pid)sampler_main(fds[1],parent);
    close(fds[1]);
    if(sampler_pid<0){close(fds[0]);return -1;}
    sampler_fd=fds[0];
    return 0;
}

static int sampler_end(void)
{
    if(sampler_fd>=0){close(sampler_fd);sampler_fd=-1;}
    if(sampler_pid<=0)return -1;
    /* Only a reaped child proves quiescence. A stuck kernel read must
     * not consume the original owner's remaining watchdog interval. */
    int status=0;
    uint64_t start=now_ms();
    for(unsigned attempt=0;attempt<100;attempt++){
        pid_t rc=waitpid(sampler_pid,&status,WNOHANG);
        if(rc==sampler_pid){
            sampler_pid=-1;
            return WIFEXITED(status) && WEXITSTATUS(status)==0 ? 0 : -1;
        }
        if(rc<0 || now_ms()-start>=200)break;
        if(!attempt && (power_fault || pending.ping))
            (void)kill(sampler_pid,SIGKILL);
        usleep(2000);
    }
    return -1;
}

static int meter_fail(unsigned reason)
{
    power_fault=reason;
    return -1;
}

static int sampler_collect(void)
{
    if(power_fault)return -1;
    if(!pending.ping)return 0;
    struct sample_reply r;
    ssize_t n=recv(sampler_fd,&r,sizeof r,MSG_TRUNC|MSG_DONTWAIT);
    uint64_t now=now_ms();
    if(now<pending.ping || now-pending.ping>=4000)return meter_fail(4);
    if(n<0 && (errno==EAGAIN || errno==EWOULDBLOCK))return 0;
    if(n!=sizeof r || !readings || readings>=METER_SLOTS ||
       pending.slot!=readings || r.order.slot!=pending.slot ||
       r.order.ping!=pending.ping || r.order.earliest!=pending.earliest ||
       r.order.latest!=pending.latest)return meter_fail(5);
    struct idle_sample *s=&r.value;
    const struct long_meter *prior=&history[readings-1];
    if(s->power_error || s->deci<=0 || s->deci>=380 ||
       s->ms<pending.earliest || s->begin<s->ms || s->begin>pending.latest ||
       s->begin<prior->begin+55000 || s->begin>prior->begin+65000 ||
       s->end<s->begin || s->end>now || s->end-s->ms>3000 ||
       now<prior->end || now-prior->end>=65000)return meter_fail(6);
    history[readings++]=(struct long_meter){s->begin,s->end,s->processed,s->deci};
#ifdef BACKUP_VM
    dprintf(2,"METER_RETURN slot=%u latency=%llu checks=%u\n",pending.slot,
            (unsigned long long)(now-pending.ping),health_checks);
#endif
    pending=(struct sample_order){0};
    return 0;
}

static int long_power(unsigned step,uint64_t ping)
{
    if(power_fault || pending.ping || experiment.error)return meter_fail(1);
    if(!experiment.first || step<=experiment.first || readings==METER_SLOTS)return 0;
    if(!readings){
        struct idle_sample *s=&experiment.samples[0];
        if(step!=experiment.first+1 || experiment.count!=1 || s->power_error ||
           s->deci<=0 || s->deci>=350 || now_ms()-ping>=2000)return meter_fail(2);
        history[readings++]=(struct long_meter){s->begin,s->end,s->processed,s->deci};
        return 0;
    }
    uint64_t now=now_ms(), target=history[0].begin+60000ULL*readings;
    if(now+3500<target)return 0;
    uint64_t earliest=history[readings-1].begin+55000;
    if(earliest<ping)earliest=ping;
    uint64_t latest=ping+1999;
    if(latest>target+3000)latest=target+3000;
    if(now<ping || now>latest || earliest>latest ||
       now-history[readings-1].end>=65000)return meter_fail(3);
    pending=(struct sample_order){ping,earliest,latest,readings};
    if(send(sampler_fd,&pending,sizeof pending,MSG_DONTWAIT|MSG_NOSIGNAL)!=sizeof pending)
        return meter_fail(7);
#ifdef BACKUP_VM
    dprintf(2,"METER_ORDER slot=%u checks=%u\n",readings,health_checks);
#endif
    return 0;
}

static int cpu_command(char tag)
{
    if(tag!='H' || !readings || experiment.error || sampler_collect() ||
       health_checks>=SUSTAIN_SECONDS)return 0;
    uint64_t now=now_ms();
    const struct long_meter *last=&history[readings-1];
    if(now<last->end || now-last->end>=65000)return 0;
    health_checks++;
    return 1;
}
