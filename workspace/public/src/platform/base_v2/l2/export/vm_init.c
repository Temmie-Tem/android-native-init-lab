/* Compiled with the reader's virtual board adapter. */
#include "observe.inc"
static char loopback[2][INET_ADDRSTRLEN];
#ifdef L2_DEFERRED
#include <sys/random.h>
static struct {
    _Atomic uint64_t epoch;
    int permitted, armed, stopped, failed, returning, done;
} *life;

static void helper(pid_t parent)
{
    assert(!prctl(PR_SET_PDEATHSIG,SIGKILL) && getppid()==parent && !close_range(3,UINT_MAX,0));
}
#endif
#include "serve.inc"

/* Route two guest loopback listeners through a single virtio port. Break
 * the primary only at a TLS record boundary, then relay the other route. */
static void setup(void)
{
    struct ifreq req={.ifr_name="lo"};
    int s=socket(AF_INET,SOCK_STREAM,0);
    assert(s>=0 && !ioctl(s,SIOCGIFFLAGS,&req));
    req.ifr_flags|=IFF_UP;
    assert(!ioctl(s,SIOCSIFFLAGS,&req) && !close(s));
    for(int i=0;i<2;i++){
        struct in_addr a={htonl(INADDR_LOOPBACK+i)};
        assert(inet_ntop(AF_INET,&a,loopback[i],sizeof loopback[i]));
    }
}
static void sendall(int to,char *data,size_t len)
{
    while(len){
        ssize_t n=write(to,data,len);
        assert(n>0);
        len-=n;
        data+=n;
    }
}
static void relay(int port,int attempt)
{
    /* Never let an ephemeral source select the server port and connect
     * to itself while the archive is being made. A failed connect leaves
     * the socket state unspecified, so use a fresh one for each attempt. */
    struct sockaddr_in src={.sin_family=AF_INET,.sin_port=htons(12640+attempt),
        .sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    struct sockaddr_in addr={.sin_family=AF_INET,.sin_port=htons(47650),
        .sin_addr.s_addr=htonl(INADDR_LOOPBACK+(attempt==2))};
    int s;
    for(;;){
        s=socket(AF_INET,SOCK_STREAM,0);
        assert(s>=0 && !bind(s,(struct sockaddr *)&src,sizeof src));
        if(!connect(s,(struct sockaddr *)&addr,sizeof addr))break;
        assert(errno==ECONNREFUSED && !close(s));
        usleep(50000);
    }
    struct pollfd p[]={{port,POLLIN,0},{s,POLLIN,0}};
    dprintf(1,"relay %d connected\n",attempt);
    unsigned total=0;
    for(;;){
        char buf[32768];
        if(poll(p,2,30000)<=0)reboot(RB_POWER_OFF);
        if(p[0].revents){
            ssize_t n=read(port,buf,sizeof buf);
            assert(n>0);
            sendall(s,buf,n);
        }
        if(p[1].revents){
            ssize_t n=recv(s,buf,5,MSG_WAITALL);
            if(n<=0)break;
            assert(n==5);
            unsigned len=(unsigned char)buf[3]*256+(unsigned char)buf[4];
            assert(len<=sizeof buf-5 && recv(s,buf+5,len,MSG_WAITALL)==len);
            sendall(port,buf,len+5);
            total+=len+5;
            if(attempt==1 && total>(6<<20)){
                sendall(port,(char[5]){0},5);
                break;
            }
        }
    }
    dprintf(1,"relay %d ended after %u bytes\n",attempt,total);
    if(!attempt)sendall(port,(char[5]){0},5);
    close(s);
}

int main(void)
{
    assert(getpid()==1 && !mount("devtmpfs","/dev","devtmpfs",0,NULL) &&
           !mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL) &&
           !mount("tmpfs","/run","tmpfs",MS_NOSUID|MS_NODEV,"size=12m,nr_inodes=256,mode=0755"));
    int tty=open("/dev/ttyAMA0",O_RDWR);
    assert(tty>=0 && dup2(tty,1)==1 && dup2(tty,2)==2);
#ifdef L2_DEFERRED
    life=mmap(NULL,sizeof *life,PROT_READ|PROT_WRITE,MAP_ANONYMOUS|MAP_SHARED,-1,0);
    assert(life!=MAP_FAILED);
    life->permitted=life->armed=1;
    setup();
    int rc=0,status=-1;
    pid_t p=fork();
    if(!p)export_once(1,NULL);
    assert(p>0);
    usleep(200000);
    assert(access(PARAM "handoff_final_gate",F_OK) && errno==ENOENT);
    dprintf(1,"VM storage absent before epoch\n");
    life->epoch=now_ms();
    int port=open("/dev/vport0p1",O_RDWR);
    if(port>=0)for(int i=0;i<3;i++)relay(port,i);
    assert(waitpid(p,&status,0)==p);
#else
    uint8_t field[32]={0};
    int rc=ro_observe(field),status=-1;
    if(!rc){
        setup();
        pid_t p=fork();
        if(!p)export_snapshot(1,NULL);
        int port=open("/dev/vport0p1",O_RDWR);
        if(port>=0)for(int i=0;i<3;i++)relay(port,i);
        assert(p>0 && waitpid(p,&status,0)==p);
    }
#endif
    struct ro_result r={0};
    assert(ro_counts(&r));
    dprintf(1,"EXPORT end %d %d %u %u %u\n",rc,status,r.counters[0],r.counters[1],r.counters[2]);
    reboot(RB_POWER_OFF);
    return 1;
}
