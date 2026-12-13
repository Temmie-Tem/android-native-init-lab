/* Keep the only watchdog descriptor in the RAM child across the PID 1
 * handoff. Release is accepted only from the original PID namespace's
 * UID 0 PID 1, after the read-only B seal. No later service may re-arm. */
#include <sys/un.h>
#include <sched.h>
#define FIRST_LIMIT 140000U
#define RUN_LIMIT 240000U
#define MAX_STEPS 50
static int ready_fd, release_socket;
static const struct sockaddr_un rendezvous = {.sun_family=AF_UNIX,.sun_path="/control/session-release"};

static int request(int *release)
{
    int c=accept4(release_socket,NULL,NULL,SOCK_CLOEXEC);
    struct ucred peer;
    socklen_t len=sizeof(peer);
    struct pollfd p={c,POLLIN,0};
    char tag=0;
    if(c<0 || getsockopt(c,SOL_SOCKET,SO_PEERCRED,&peer,&len) || len!=sizeof(peer) ||
       peer.uid!=0 || poll(&p,1,1000)!=1 || recv(c,&tag,1,MSG_TRUNC)!=1) {
        if(c>=0)close(c);
        return -1;
    }
    if(peer.pid==1 && tag=='B'){
        *release=c;
        return 1;
    }
    /* An incomplete service window ('X') and every other unrecognized
     * message go to cleanup without a completion report. */
    int ok=tag=='?' && send(c,"Y",1,MSG_NOSIGNAL)==1;
    close(c);
    return ok?0:-1;
}

/* W12 emits diagnostic packets. SESSION only sends numbered requests
 * and a final disarm. Preserve the local status checks. */
static int observe(int ctl,int stage,int step,int ok,int error,
                   uint64_t start,uint64_t end,const char *raw)
{
    (void)ctl;
    dprintf(2,"BASE_CHECK stage=%d step=%d ok=%d errno=%d ms=%llu value=%.128s\n",
            stage,step,ok,error,(unsigned long long)end,raw?raw:"");
    return ok && end>=start;
}
/* W12_HELPERS */

static int exercise(int ctl)
{
    struct pollfd p={ctl,POLLIN,0};
    if(poll(&p,1,16000)<=0 || nextbyte(ctl,'A') || !continued(ctl,0) ||
       now_ms()>=FIRST_LIMIT || get_nprocs()!=8)return 1;
    if(load_once("/reg.ko") || !registration(ctl) ||
       !read_state(ctl,BEFORE_DRIVER,0,0,0) || now_ms()>=FIRST_LIMIT ||
       load_once("/driver.ko") || !check_device() ||
       !read_state(ctl,BEFORE_OPEN,0,0,0) || get_nprocs()!=8)return 2;
    uint64_t previous=now_ms();
    if(previous>=FIRST_LIMIT)return 3;
    int f=open("/dev/watchdog0",O_WRONLY|O_CLOEXEC);
    if(f<0)return 3;
    struct watchdog_info info={0};
    int timeout=0,zero=0,release=-1;
    int ok=!ioctl(f,WDIOC_GETSUPPORT,&info) &&
        !strncmp((char *)info.identity,"Gunyah Watchdog",sizeof info.identity) &&
        (info.options&WDIOF_MAGICCLOSE) && !ioctl(f,WDIOC_GETTIMEOUT,&timeout) && timeout==32;
    for(unsigned step=0;ok && step<MAX_STEPS;step++){
        if(step && (now_ms()>=RUN_LIMIT || !in_window(previous,now_ms()) || !continued(ctl,step)))break;
        uint64_t t=now_ms();
        if(t>=RUN_LIMIT || (!step && t>=FIRST_LIMIT) || !in_window(previous,t) || ioctl(f,WDIOC_KEEPALIVE,&zero) ||
           !read_state(ctl,ACTIVE,step,previous,t))break;
        previous=t;
        if(!step && (now_ms()>=FIRST_LIMIT || send(ready_fd,"A",1,MSG_NOSIGNAL)!=1))break;
        /* Service checks cannot authorize pings or reset the ping clock. */
        for(;;){
            uint64_t now=now_ms();
            if(now>=RUN_LIMIT || now<t)goto cleanup;
            if(now-t>=5000)break;
            struct pollfd pollers[2]={{release_socket,POLLIN,0},{ctl,POLLIN,0}};
            int n=poll(pollers,2,(int)(5000-(now-t)));
            if(!n)continue;
            if(n<0 || pollers[1].revents || pollers[0].revents!=POLLIN || request(&release))
                goto cleanup;
        }
    }
cleanup:
    ;
    /* Every return after open passes through this cleanup. A broken
     * permit, expired budget or failed B release never gets DONE. */
    int magic=write(f,"V",1)==1;
    int closed=close(f)==0;
    int disabled=read_state(ctl,DISABLED,0,0,0);
    if(!(magic && closed && disabled))return 4;
    dprintf(2,"BASE_DISARMED release=%d\n",release>=0);
    if(release<0 || !in_window(previous,now_ms()) || now_ms()>=RUN_LIMIT)return 5;
    const unsigned char done=255;
    if(send(ctl,&done,1,MSG_NOSIGNAL)!=1)return 6;
    struct pollfd ack={ctl,POLLIN,0};
    if(poll(&ack,1,5000)<=0 || nextbyte(ctl,'D'))return 7;
    return send(release,"D",1,MSG_NOSIGNAL)==1?0:8;
}
