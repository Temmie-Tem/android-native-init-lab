/* LINK_02. Only the two pre-transport failure edges call this block. */
#ifdef BACKUP_VM
#error LINK_02 qualification requires the board admission and route code
#endif

#define DIAG_PORT 48480
#define DIAG_STOP 132500U
#define DIAG_END 134750U
_Static_assert(DIAG_PORT != APT_CONTROL_PORT, "dedicated port");

/* Byte fields and explicit network-order integers. Zero UDC means unsampled. */
struct diag_snapshot {
    uint8_t rc, adapter, have_last, gate, writes, status, echo, udc;
    uint8_t usb_errno[4], when[8], start[8];
};
_Static_assert(sizeof(struct diag_snapshot)==28,"snapshot layout");

static void diag_send(const struct diag_snapshot *snap)
{
    static const char purpose[]="FYG8-LINK02-DIAG-1";
    uint8_t frame[91+32+sizeof(*snap)+32]={0}, uuid[37];
    _Static_assert(sizeof frame==183,"fixed LINK_02 wire size");
    if(fixed_bytes("/proc/sys/kernel/random/boot_id",uuid,sizeof uuid) || uuid[36]!='\n' ||
       fixed_bytes("/identity/binding",frame+57,32) || fixed_bytes("/wifi.key",apt_key,32) ||
       getrandom(frame+25,32,GRND_NONBLOCK)!=32)return;
    memcpy(frame,"S22APTQ1",8);
    frame[8]=5;
    unsigned j=9;
    for(unsigned i=0;i<36;){
        if(i==8 || i==13 || i==18 || i==23){if(uuid[i++]!='-')return;continue;}
        unsigned value;
        if(sscanf((char *)uuid+i,"%2x",&value)!=1)return;
        frame[j++]=value;
        i+=2;
    }
    frame[90]=32+sizeof(*snap);
    apt_sha(purpose,sizeof purpose-1,frame+91);
    memcpy(frame+123,snap,sizeof(*snap));
    apt_mac(frame,sizeof frame-32,frame+sizeof frame-32);
    struct sockaddr_in dst={.sin_family=AF_INET,.sin_port=htons(DIAG_PORT)};
    int fd=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0), one=1;
    if(fd<0)return;
    if(inet_pton(AF_INET,APT_HOST_IP,&dst.sin_addr)==1 &&
       !setsockopt(fd,SOL_SOCKET,SO_BINDTODEVICE,APT_NET_IF,sizeof(APT_NET_IF)) &&
       !setsockopt(fd,SOL_SOCKET,SO_DONTROUTE,&one,sizeof one) && now_ms()<DIAG_STOP)
        (void)sendto(fd,frame,sizeof frame,MSG_DONTWAIT|MSG_NOSIGNAL,
                     (struct sockaddr *)&dst,sizeof dst);
    close(fd);
}

/* Private fd 7 is solely for in-process stage ACKs. No phase_peer call. */
static void diag_mark(char stage)
{
    if(send(7,&stage,1,MSG_NOSIGNAL)!=1 || !acknowledged(stage))_exit(86);
}

/* STATION */

static void diag_ack(int fd)
{
    static const char order[]="0A1B2C3D4E5F6Gwrapdoligh";
    unsigned pos=0;
    for(;;){
        uint64_t now=now_ms();
        if(now>=DIAG_STOP)return;
        struct pollfd p={fd,POLLIN,0};
        int n=poll(&p,1,(int)(DIAG_STOP-now));
        if(n<0 && errno==EINTR)continue;
        if(n!=1 || !(p.revents&POLLIN) || now_ms()>=DIAG_STOP)return;
        char ack[2]={0,'\n'};
        if(recv(fd,ack,1,MSG_DONTWAIT)!=1 || pos>=sizeof(order)-1 ||
           ack[0]!=order[pos++] || send(fd,ack,2,MSG_DONTWAIT|MSG_NOSIGNAL)!=2)return;
    }
}

/* No blocking wait, including on a failed module load or driver ioctl. */
static int diag_reap(pid_t p,uint64_t until)
{
    while(now_ms()<until){
        pid_t r=waitpid(p,NULL,WNOHANG);
        if(r==p)return 1;
        if(r<0 && errno!=EINTR)break;
        poll(NULL,0,5);
    }
    return 0;
}

static void diag_down(void)
{
    /* Keep a stalled driver out of the session owner's exit path. */
    pid_t p=fork();
    if(!p){
        if(close_range(3,UINT_MAX,0))_exit(1);
        int s=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC,0);
        struct ifreq req={0};
        strcpy(req.ifr_name,APT_NET_IF);
        if(s<0 || ioctl(s,SIOCGIFFLAGS,&req))_exit(1);
        req.ifr_flags &= ~IFF_UP;
        _exit(ioctl(s,SIOCSIFFLAGS,&req)!=0);
    }
    if(p>0 && !diag_reap(p,134500)){
        kill(p,SIGKILL);
        (void)diag_reap(p,DIAG_END);
    }
}

static int link02_failure(int rc,int usb_errno)
{
    const uint64_t when=now_ms();
    struct diag_snapshot snap={.rc=rc,.adapter=mx.adapter_status,.have_last=mx.have_last,
        .gate=mx.gate,.writes=mx.route_writes,.status=mx.write_status,.echo=mx.write_echo,.udc=mx.udc};
    apt_w32(snap.usb_errno,usb_errno);
    apt_w64(snap.when,when);
    apt_w64(snap.start,mx.start_ms);
    int local[2];
    if(when>=115000 || socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,local))return rc;

    /* A daemon may setsid() out of the group. Killing this namespace's
     * init also kills and reaps those descendants before waitpid returns.
     * CLONE_VM is clear, so the child uses a copy of the calling stack. */
    pid_t p=syscall(SYS_clone,CLONE_NEWPID|SIGCHLD,NULL,NULL,NULL,0);
    if(!p){
        if(setpgid(0,0) || dup2(local[1],7)<0 || fcntl(7,F_SETFD,0) ||
           close_range(3,6,0) || close_range(8,UINT_MAX,0) || now_ms()>=115000)_exit(90);
        diag_station();
        diag_send(&snap);
        _exit(0);
    }
    close(local[1]);
    if(p>0){
        diag_ack(local[0]);
        /* p cannot be reused until reaped. Also cover failure before setpgid. */
        kill(-p,SIGKILL);
        kill(p,SIGKILL);
        (void)diag_reap(p,133750);
        diag_down();
    }
    close(local[0]);
    return rc;
}
