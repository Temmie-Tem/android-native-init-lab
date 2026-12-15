/* Station-only RAM guest. PID 1 never waits for a network peer to initiate recovery. */
/* Every successful stage byte is unique. On child death there can
 * be at most one old ACK in front of the stop acknowledgement. */
static int acknowledged(char stage)
{
    for(int n=0;n<(stage=='!'?2:1);n++){
        char ack[2];
        if(recv(7,ack,2,MSG_WAITALL)!=2 || ack[1]!='\n')return 0;
        if(ack[0]==stage)return 1;
    }
    return 0;
}
static void mark(char stage)
{
    if(now_ms()>=148000 || send(7,&stage,1,MSG_NOSIGNAL)!=1 ||
       !acknowledged(stage) || now_ms()>=148000)_exit(86);
}
static void usb_tick(void){mx_tick();}
static void station(void);
#ifdef STATION_VM
static int fixture(const char *name)
{
    FILE *f=fopen("/diag","r");
    char line[4096];
    if(!f || !fgets(line,sizeof line,f))_exit(87);
    fclose(f);
    return strstr(line,name)!=NULL;
}
#endif

/* First request only. No switch reply, follow-up, experiment or second attempt. */
static void first_request(void)
{
    struct apt_peer peer={0};
    unsigned char uuid[37],packet[164]={0};
    if(fixed_bytes("/proc/sys/kernel/random/boot_id",uuid,sizeof uuid) ||
       fixed_bytes("/identity/binding",peer.task,32) || fixed_bytes("/wifi.key",apt_key,32))_exit(88);
    if(uuid[36]!='\n')_exit(88);
    uuid[36]=0; /* terminate before sscanf, including the final octet */
    unsigned j=0;
    for(unsigned i=0;i<36;){
        if(i==8||i==13||i==18||i==23){if(uuid[i++]!='-')_exit(88);continue;}
        unsigned x;
        if(j>=16 || sscanf((char*)uuid+i,"%2x",&x)!=1)_exit(88);
        peer.boot[j++]=x;i+=2;
    }
    if(j!=16)_exit(88);
    mark('t');
    struct sockaddr_in dst={.sin_family=AF_INET,.sin_port=htons(APT_CONTROL_PORT)};
    int s=socket(AF_INET,SOCK_DGRAM|SOCK_NONBLOCK|SOCK_CLOEXEC,0),one=1;
    if(s<0 || inet_pton(AF_INET,APT_HOST_IP,&dst.sin_addr)!=1 ||
       setsockopt(s,SOL_SOCKET,SO_BINDTODEVICE,APT_NET_IF,sizeof(APT_NET_IF)) ||
       setsockopt(s,SOL_SOCKET,SO_DONTROUTE,&one,sizeof(one)) ||
       connect(s,(struct sockaddr*)&dst,sizeof(dst)))_exit(89);
    memcpy(packet,"S22APTQ1",8);packet[8]=5;
    memcpy(packet+9,peer.boot,16);
    if(getrandom(packet+25,32,GRND_NONBLOCK)!=32)_exit(89);
    memcpy(packet+57,peer.task,32);
    packet[90]=41;packet[91]=1;
    apt_w64(packet+92,now_ms());
    apt_sha("FYG8-STATION-1",14,packet+100);
    apt_mac(packet,132,packet+132);
    unsigned char report[33]={'s'};
    apt_sha(packet,sizeof(packet),report+1);
#ifdef STATION_VM
    if(fixture("diag=send-error"))_exit(90);
#endif
    if(send(s,packet,sizeof(packet),MSG_NOSIGNAL)!=sizeof(packet))_exit(90);
    close(s);
    if(send(7,report,sizeof report,MSG_NOSIGNAL)!=sizeof report || !acknowledged('s'))_exit(91);
}

static int observe(void)
{
    unsigned char report[832]={0};
    deadline=120000;
#ifdef STATION_VM
    if(system_vm_usb())return 8;
    report[0]=2;report[4]=1;
#else
    struct timespec start={32,0};
    if(clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&start,NULL) ||
       now_ms()<32000 || now_ms()>=60000 || !recovery_platform_ready())return 8;
    mx_begin();
    if(usb())return 9;
#endif
    int c=accept_peer("usb0"),pair[2];
    if(c<0 || socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,pair))return 10;
#ifndef STATION_VM
    if(mx.fd>=0 && close(mx.fd))return 11;
    _Static_assert(sizeof(report)==MX_RECORD_SIZE,"route receipt");
    mx_fill(report);
#endif
    pid_t parent=getpid(),tls=fork();
    if(!tls){
        int a=fcntl(c,F_DUPFD_CLOEXEC,16),b=fcntl(pair[1],F_DUPFD_CLOEXEC,16);
        if(a<0 || b<0 || dup2(a,3)<0 || dup2(b,4)<0 || close_range(5,UINT_MAX,0) ||
           drop() || prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent)_exit(92);
        execl("/transport","transport",NULL);_exit(93);
    }
    close(c);close(pair[1]);
    if(tls<0 || send(pair[0],report,sizeof report,MSG_NOSIGNAL)!=sizeof report ||
       nextbyte(pair[0],'A') || now_ms()>=120000)return 12;
    if(dup2(pair[0],7)<0 || fcntl(7,F_SETFD,0))return 13;
    if(pair[0]!=7)close(pair[0]);
    pid_t work=fork();
    if(!work){
        if(prctl(PR_SET_PDEATHSIG,SIGKILL)||getppid()!=parent)_exit(94);
        mark('+');
        station();
        first_request();
        _exit(0);
    }
    int status;
    if(work<0 || waitpid(work,&status,0)!=work || !WIFEXITED(status) || WEXITSTATUS(status)){
        mark('!');
        return 14;
    }
    return 0;
}
#ifndef STATION_VM
extern int m4_start_return_owner(void);
extern int m4_request_end(const char *,char);
#endif
int main(int argc,char **argv)
{
    if(argc==3 && !strcmp(argv[1],"--check-lease"))return address_matches(argv[2]);
    if(getpid()!=1)return 1;
    if(mount("devtmpfs","/dev","devtmpfs",MS_NOSUID|MS_NOEXEC,NULL) ||
       mount("proc","/proc","proc",MS_NOSUID|MS_NOEXEC,NULL) ||
       mount("sysfs","/sys","sysfs",MS_NOSUID|MS_NOEXEC,NULL))park(1);
#ifdef STATION_VM
    int console=open("/dev/ttyAMA0",O_RDWR|O_NOCTTY|O_CLOEXEC);
#else
    int console=open("/dev/console",O_RDWR|O_NOCTTY|O_CLOEXEC);
#endif
    if(console<0)park(2);
    for(int i=0;i<3;i++)if(dup2(console,i)<0)park(3);
    if(console>2)close(console);
    signal(SIGPIPE,SIG_IGN);
#ifndef STATION_VM
    if(m4_start_return_owner())park(4);
#endif
    pid_t child_pid=fork();
    if(!child_pid)_exit(observe());
    int status=-1;
    uint64_t until=150000;
#ifdef STATION_VM
    if(fixture("diag=hang"))until=13000;
#endif
    while(child_pid>0 && now_ms()<until){
        pid_t p=waitpid(child_pid,&status,WNOHANG);
        if(p==child_pid || (p<0 && errno!=EINTR))break;
        usleep(50000);
    }
#ifdef STATION_VM
    dprintf(2,"STATION_VM_RETURN status=%d\n",status);
    reboot(RB_POWER_OFF);
#else
    (void)m4_request_end("/control",'D');
#endif
    park(5);
}
