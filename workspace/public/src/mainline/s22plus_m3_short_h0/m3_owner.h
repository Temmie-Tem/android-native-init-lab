/* Compiled into the sealed installed service. The inherited M2 outer process
 * has already verified admission, dropped its capabilities and confined itself. */
#include "m3_proto.h"
#include <grp.h>
#include <sys/resource.h>

static uint32_t child_us(clockid_t clock)
{
    struct timespec t;
    if (clock_gettime(clock,&t) || t.tv_sec > 3) return UINT32_MAX;
    return (uint32_t)t.tv_sec*1000000U+(uint32_t)(t.tv_nsec/1000);
}

static int load_start(int *ctl, pid_t *worker, clockid_t *clock, const uint64_t credit[2])
{
    int pair[2];
    if (socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair)) return errno;
    /* Publish the original deadline before fork so startup cannot wait for the owner. */
    if (send(pair[0],credit,2*sizeof(*credit),MSG_NOSIGNAL|MSG_DONTWAIT)!=2*sizeof(*credit)) {
        close(pair[0]); close(pair[1]); return EIO;
    }
    pid_t pid=fork();
    if (pid==0) {
        close(pair[0]);
        int watch=fcntl(station_pipe[0],F_DUPFD_CLOEXEC,10);
        if(watch<0 || (pair[1]!=3 && dup2(pair[1],3)<0) || dup2(watch,4)<0) _exit(81);
        if (fcntl(3,F_SETFD,0) || syscall(SYS_close_range,5U,~0U,0)) _exit(81);
        close(0); close(1); close(2);
        if (setgroups(0,NULL) || setresgid(1000,1000,1000) || setresuid(1000,1000,1000) ||
            prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0) || prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()==0) _exit(82);
        struct __user_cap_header_struct header={_LINUX_CAPABILITY_VERSION_3,0};
        struct __user_cap_data_struct clear[2]={{0}};
        if(syscall(SYS_capset,&header,clear))_exit(82);
        char *const args[]={"m3-worker",NULL}, *const env[]={NULL};
        execve("/run/net/m3-worker",args,env);_exit(83);
    }
    close(pair[1]);
    if (pid<0) { close(pair[0]);return ECHILD; }
    *worker=pid;*ctl=pair[0];
    return clock_getcpuclockid(pid,clock);
}

static int exchange_m3(int obs, struct m2_msg *msg, struct m2_msg *reply)
{
    int rc=msg_send(obs,msg);
    if (!rc) rc=msg_recv(obs,reply,now_ms()+1200);
    if (rc || reply->type!=M2_ACK) return M3_PEER;
    return (int)reply->v[0];
}

static int m3_owner(int obs, const struct m2_msg *admit)
{
    struct child usb={.ctl=-1,.status=M2_NOT_STARTED};
    int lfd=-1, status=M3_ADMISSION, listen_dir=0, wait_status=M2_NOT_STARTED;
    int pending=-1, slots=0;
    uint32_t origin=0,last_used=0,reaped_at=0,before_us=0,after_us=0;
    uint64_t credit[2];
    pid_t worker=-1;
    clockid_t cpu;
    struct m2_msg m,reply,records[3]={{0}};
    struct capacity cap={0};
    if (drop_caps(KEEP_LISTENER,KEEP_LISTENER|C(CAP_SETPCAP))) goto done;
    m=make('v');if(msg_send(obs,&m) || (station_pipe[0]=m3_watch_recv(obs))<0) goto done;
    if (sample(&cap) || cap.ffree <16 || cap.bfree <4) {status=M3_CAPACITY;goto done;}
    if (admit->v[A_MODULE_ERRNO] || admit->v[A_USB_ERRNO] || mkdir("/run/sshd",0700)) goto done;
    listen_dir=1;
    if (start_child(&usb,listener_main,vm?"eth0":"usb0",admit->v[A_USB_PEER])) goto done;
    m=make('B');m.v[0]=admit->v[A_USB_LOCAL];
    if (ask(&usb,&m,&reply,now_ms()+2000) || reply.type!='R' || reply.v[0]) goto done;
    status=M3_OK;
    for (unsigned i=0;i<M3_COUNT;i++) {
        while (i && now_ms()<origin+i*1000U) usleep(1000);
        if (pending>=0) {
            struct pollfd pf={usb.ctl,POLLIN,0};
            if (poll(&pf,1,0)>0) {
                struct m2_msg out;
                if(msg_recv(usb.ctl,&out,now_ms()+300) || out.type!='S') {status=M3_SSH;break;}
                records[pending]=out;
                if(out.v[S_OPENED]!=1 || out.v[S_ELIGIBLE]!=1 || (out.v[S_WAIT]!=0 && out.v[S_WAIT]!=(255U<<8)) ||
                   out.v[S_SURVIVORS] || out.v[S_WRONG]) {status=M3_SSH;break;}
                if (pending==1 && worker>0) after_us=child_us(cpu);
                pending=-1;
            }
        }
        if ((i==12 || i==24) && pending>=0) {status=M3_SSH;break;}
        if (i==24) {
            struct pollfd pf={lfd,POLLIN,0};
            uint64_t ticks;
            struct rusage usage;
            if (poll(&pf,1,450)!=1 || recv(lfd,&ticks,sizeof(ticks),0)!=sizeof(ticks) ||
                !ticks || ticks>3000000000ULL) {status=M3_WORKER;break;}
            pid_t result;
            do {
                result=wait4(worker,&wait_status,WNOHANG,&usage);
                if (result==0) usleep(1000);
            } while (result==0 && now_ms()<origin+24500);
            if (result!=worker) {status=M3_WORKER;break;}
            worker=-1;
            last_used=(usage.ru_utime.tv_sec+usage.ru_stime.tv_sec)*1000000U+
                       usage.ru_utime.tv_usec+usage.ru_stime.tv_usec;
            reaped_at=(uint32_t)now_ms();
            if(wait_status || !before_us || after_us<=before_us || last_used<after_us ||
               last_used>3000000) {status=M3_WORKER;break;}
        }
        m=make(M3_MEASURE);m.v[0]=i;m.v[1]=worker>0?child_us(cpu):last_used;
        status=exchange_m3(obs,&m,&reply);
        if (status) break;
        if (!i) origin=reply.v[1];
        if(i>=12 && i<24) {
            credit[0]=(uint64_t)(origin+12000)*1000000;
            credit[1]=(uint64_t)reply.v[2]*1000000;
            if(i==12 ? load_start(&lfd,&worker,&cpu,credit)!=0 :
               send(lfd,credit,sizeof(credit),MSG_NOSIGNAL|MSG_DONTWAIT)!=sizeof(credit)) {status=M3_WORKER;break;}
        }
        if (i==1 || i==13 || i==25) {
            uint32_t phase_end=origin+(slots+1)*12000;
            if (i==13) before_us=child_us(cpu);
            m=make(M3_OFFER);m.v[0]=slots;m.v[1]=reaped_at;m.v[2]=before_us;
            status=exchange_m3(obs,&m,&reply);
            if(status)break;
            m=make('S');m.v[0]=phase_end-1800;m.v[1]=phase_end-1000;m.v[2]=phase_end-200;
            if(msg_send(usb.ctl,&m)) {status=M3_SSH;break;}
            pending=slots++;
        }
    }
    if(!status && (slots!=3 || pending>=0))status=M3_SSH;
done:
    if(station_pipe[1]>=0) {char stop=1;ssize_t ignored=write(station_pipe[1],&stop,1);(void)ignored;}
    if(worker>0) {
        if(kill(worker,SIGKILL) && errno!=ESRCH) status=M3_CLEANUP;
        if(wait_until(worker,&wait_status,now_ms()+1000)) {wait_status=M2_WAIT_UNKNOWN;status=M3_CLEANUP;}
    }
    if(lfd>=0)close(lfd);
    reap(&usb,1000);
    if(listen_dir && rmdir("/run/sshd")) status=M3_CLEANUP;
    m=make(M3_END);m.v[0]=status;m.v[1]=wait_status;m.v[2]=last_used;m.v[3]=reaped_at;
    m.v[4]=before_us;m.v[5]=after_us;m.v[6]=usb.status;m.v[7]=tree(getpid(),0);
    for(unsigned j=0;j<3;j++)memcpy(&m.v[8+7*j],&records[j].v[S_OPENED],28);
    if (msg_send(obs,&m) || msg_recv(obs,&reply,now_ms()+2000)) return 87;
    return 0;
}
