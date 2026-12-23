static int export_listener(const char *iface,const char *address)
{
    struct sockaddr_in addr={.sin_family=AF_INET,.sin_port=htons(47650)};
    int s=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    if(s<0 || setsockopt(s,SOL_SOCKET,SO_BINDTODEVICE,iface,strlen(iface)+1) ||
       inet_pton(AF_INET,address,&addr.sin_addr)!=1 ||
       bind(s,(struct sockaddr *)&addr,sizeof addr) || listen(s,1))return -1;
    return s;
}

static void export_snapshot(pid_t parent,const char *wifi
#ifdef L2_DEFERRED
                            ,const uint8_t first[32],int progress
#endif
                            )
{
    struct ro_result r={0};
#ifdef L2_DEFERRED
    acm_note("l2-memfd",1);
#endif
    snapshot_fd=memfd_create("archive",MFD_CLOEXEC|MFD_ALLOW_SEALING);
    if(snapshot_fd<0)_exit(1);
    r.status=ro_probe(&r);
    uint32_t *c=r.counters;
#ifdef L2_DEFERRED
    acm_note("l2-counts",2);
#endif
    if(!ro_counts(&r))memset(c,255,sizeof r.counters);
    acm_note("export-status",r.status);acm_note("export-release",r.released);
    acm_note("export-writes",c[0]);acm_note("export-scsi",c[1]);acm_note("export-scsi-denied",c[2]);
    acm_note("export-query",c[3]);acm_note("export-query-denied",c[4]);
    if(r.status||!r.released||c[0]||!c[1]||c[2])_exit(2);
    char gate[96],boot[38];
    snprintf(gate,sizeof gate,"[%u,%u,%u,%u,%u]",c[0],c[1],c[2],c[3],c[4]);
    if(ro_text("/proc/sys/kernel/random/boot_id",boot,sizeof boot)||boot[36]!='\n')_exit(3);
    boot[36]=0;
#ifdef L2_DEFERRED
    char receipt[65];
    for(unsigned i=0;i<32;i++)snprintf(receipt+i*2,3,"%02x",first[i]);
    acm_note("l2-listen",1);
    if(write(progress,"S",1)!=1 || close(progress))_exit(8);
#endif
#ifdef RO_VM
    int files[]={snapshot_fd,export_listener("lo",loopback[0]),export_listener("lo",loopback[1])};
    dprintf(1,"snapshot boot %s\n",boot);
#else
    int files[]={snapshot_fd,export_listener("usb0",canary_device_ip),export_listener(APT_NET_IF,wifi)};
#endif
    unsigned count=sizeof files/sizeof *files;
    for(unsigned i=0;i<count;i++)
        if((files[i]=fcntl(files[i],F_DUPFD_CLOEXEC,16))<0)_exit(4);
    for(unsigned i=0;i<count;i++)if(dup2(files[i],3+i)<0)_exit(5);
#ifdef L2_DEFERRED
    acm_note("l2-serve",1);
#endif
    if(close_range(3+count,UINT_MAX,0) || chroot("/export") || chdir("/") ||
       prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)||setgroups(0,NULL)||setgid(65533)||setuid(65533)||
       prctl(PR_SET_PDEATHSIG,SIGKILL)||getppid()!=parent)_exit(6);
    char *argv[]={"serve",boot,gate,
#ifdef L2_DEFERRED
                  receipt,
#endif
                  NULL};
    char *env[]={"GOMAXPROCS=2","GOMEMLIMIT=96MiB",NULL};
    execve("/serve",argv,env);
    _exit(7);
}

#ifdef L2_DEFERRED
#include "deferred.inc"
#elif !defined(RO_VM)
/* No watchdog fd, no new permit and no synchronous work in the meter loop. */
static void export_once(pid_t parent,const char *wifi)
{
    helper(parent);
    while(!life->epoch && !life->failed && now_ms()<150000)usleep(50000);
    if(!life->epoch||!life->permitted||!life->armed||life->failed||life->stopped)_exit(1);
    pid_t owner=getpid(),child=fork();
    if(!child){
        helper(owner);
        export_snapshot(owner,wifi);
    }
    if(child<0)_exit(2);
    while(now_ms()<life->epoch+1450000 && !life->failed && !life->stopped && !life->returning){
        int status;
        if(waitpid(child,&status,WNOHANG)==child){
            acm_note("export-exit",status);
            _exit(0);
        }
        usleep(100000);
    }
    kill(child,SIGKILL);
    _exit(3);
}
#endif
