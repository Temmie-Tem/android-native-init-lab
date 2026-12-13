/* Runs in the existing service observer, which never holds a watchdog fd.
 * These probes do not mount, write, flush or evict filesystem data. */
static uint64_t perf_ns(void)
{
    struct timespec t;
    must(clock_gettime(CLOCK_MONOTONIC,&t),"performance clock");
    return t.tv_sec*1000000000ULL + t.tv_nsec;
}

static uint64_t perf_cpu(int cpu,uint64_t *digest)
{
    cpu_set_t one;
    CPU_ZERO(&one);CPU_SET(cpu,&one);
    if(sched_setaffinity(0,sizeof one,&one) || sched_getcpu()!=cpu)return 0;
    uint64_t start=perf_ns(),v=0x3141592653589793ULL;
    for(unsigned i=0;i<4194304;i++){
        v^=v<<13; v^=v>>7; v^=v<<17;
    }
    uint64_t elapsed=perf_ns()-start;
    *digest=v;
    return sched_getcpu()==cpu?elapsed:0;
}

static void perf_sample(unsigned n)
{
    struct perf_row *p=&perf.rows[n];
    p->at_ms=uptime_ms();
    cpu_set_t saved;
    if(sched_getaffinity(0,sizeof saved,&saved) || !CPU_ISSET(0,&saved) ||
       !CPU_ISSET(7,&saved))return;
    uint64_t d0=0,d7=0;
    p->little_ns=perf_cpu(0,&d0);
    p->big_ns=perf_cpu(7,&d7);
    if(d0==d7)p->digest=d7;
    const size_t size=16U<<20;
    unsigned char *a=NULL,*b=NULL;
    if(!posix_memalign((void **)&a,4096,size) && !posix_memalign((void **)&b,4096,size)){
        memset(a,0x5a,size);memset(b,0xa5,size);
        asm volatile("" : : "r"(a),"r"(b) : "memory");
        uint64_t start=perf_ns();
        for(int j=0;j<4;j++){
            memcpy(b,a,size);
            asm volatile("" : : "r"(b) : "memory");
        }
        uint64_t elapsed=perf_ns()-start;
        if(b[0]==0x5a && b[size-1]==0x5a && sched_getcpu()==7 && p->big_ns)
            p->copy_ns=elapsed;
        const size_t chunk=128U<<10;
        struct stat st,root;
        int fd=open("/usr/sbin/lighttpd",O_RDONLY|O_NOFOLLOW|O_DIRECT|O_CLOEXEC);
        if(fd<0)p->io_error=errno;
        else{
            if(fstat(fd,&st) || stat("/",&root) || !S_ISREG(st.st_mode) ||
               st.st_dev!=root.st_dev || st.st_size<(off_t)chunk)p->io_error=EINVAL;
            else{
                start=perf_ns();
                for(int j=0;j<16;j++){
                    ssize_t k=pread(fd,b,chunk,0);
                    if(k!=(ssize_t)chunk){p->io_error=k<0?errno:EIO;break;}
                }
                elapsed=perf_ns()-start;
                if(!p->io_error && memcmp(b,"\177ELF",4))p->io_error=EBADMSG;
                if(!p->io_error)p->read_ns=elapsed;
            }
            close(fd);
        }
    }
    free(b);free(a);
    must(sched_setaffinity(0,sizeof saved,&saved),"restore benchmark affinity");
}
