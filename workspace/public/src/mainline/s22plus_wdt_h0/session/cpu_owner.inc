/* Per-policy governor selection, never a rate, limit or boost change. */
static unsigned cpu_pending,cpu_calls,cpu_restored,cpu_refused;
static uint64_t cpu_deadline;

#ifdef BACKUP_VM
static unsigned virtual_perf;
#endif
static int cpu_governor(unsigned j,int change,int fast)
{
#ifdef BACKUP_VM
    if(change)virtual_perf=fast?virtual_perf|(1U<<j):virtual_perf&~(1U<<j);
    return !!(virtual_perf&(1U<<j))!=fast;
#else
    char path[112],value[48];
    if(cpu_path(path,sizeof path,j,"scaling_governor"))return -1;
    const char *wanted=fast?"performance":"schedutil";
    if(change){
        int fd=open(path,O_WRONLY|O_CLOEXEC|O_NOFOLLOW);
        if(fd<0)return -1;
        ssize_t n=write(fd,wanted,strlen(wanted));
        if(close(fd) || n!=(ssize_t)strlen(wanted))return -1;
    }
    return parameter(path,value,sizeof value) || strcmp(value,wanted);
#endif
}

static int cpu_restore(void)
{
    if(!cpu_pending)return 0;
    int rc=0;
    for(unsigned j=0;j<3;j++)if(cpu_pending&(1U<<j)){
        if(cpu_governor(j,1,0))rc=-1;
        else cpu_pending&=~(1U<<j);
    }
    if(rc)cpu_refused=1;
    else cpu_restored++;
    return rc;
}

static int cpu_command(char tag)
{
    if(tag=='U'){
        if(CPU_CASE!=1 || cpu_pending!=7)return 0;
        return !cpu_restore();
    }
    if(cpu_refused || cpu_pending || experiment.count!=1 || experiment.error ||
       !experiment.first || experiment.samples[0].power_error ||
       experiment.samples[0].deci<=0 || experiment.samples[0].deci>=350 ||
       now_ms()<experiment.samples[0].end || now_ms()-experiment.samples[0].end>=55000)
        goto refused;
    if(tag=='H' && CPU_CASE>=2)return 1;
    if(tag!='G' || CPU_CASE!=1 || cpu_calls>=5)goto refused;
    for(unsigned j=0;j<3;j++)if(cpu_governor(j,0,0))goto refused;
    cpu_calls++;
    cpu_deadline=now_ms()+1500;
    for(unsigned j=0;j<3;j++){
        cpu_pending|=1U<<j;
        if(cpu_governor(j,1,1) || now_ms()>=cpu_deadline)goto refused;
    }
    return 1;
refused:
    cpu_refused=1;
    cpu_restore();
    return 0;
}

static int cpu_expiry(uint64_t now)
{
    if(cpu_pending && now>=cpu_deadline){
        cpu_refused=1;
        return cpu_restore();
    }
    return 0;
}
