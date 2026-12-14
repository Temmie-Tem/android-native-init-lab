/* Isolated ARM64 simulation of the generated guardian control loop. All
 * inputs are synthetic including BOOTTIME, sender credentials and timers.
 * There is no platform driver, reboot action, network, or writable medium. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/timerfd.h>
#include <time.h>
#include <unistd.h>
#include "samples.inc"

enum scenario {
    NORMAL, NO_RELEASE, LAST_MISSING, LATE_OBSERVER, FUTURE_SAMPLE, EARLY_CHANNEL_LOSS,
    NO_B, BAD_PARENT, BAD_COORDINATOR, WRONG_UID, TRUNCATED, LATE_REQUEST,
    SHADOW_FAIL, SHADOW_DRIFT, RETIRE_FAIL, ACK_LOSS, DEADLINE, PLATFORM, TOO_LATE, CASES
};
enum { PARENT=7, HANDOFF=8, OBSERVER=9, EARLY=10, LATE=11 };
static enum scenario mode;
static unsigned acknowledged,armed,released,slot,closed,probes;
static uint64_t tick,alarms[12];
static int invalid;

static uint64_t now_ms(void){return tick;}
static int ready(void){return mode!=PLATFORM;}
static int simulated_clock(clockid_t id,struct timespec *out)
{
    if(id!=CLOCK_BOOTTIME)return -1;
    *out=(struct timespec){(time_t)(tick/1000),(long)(tick%1000)*1000000L};
    return 0;
}
static int make_timer(clockid_t id,int flags)
{
    if(id!=CLOCK_BOOTTIME || flags!=(TFD_CLOEXEC|TFD_NONBLOCK) || armed>1){
        invalid=1;
        return -1;
    }
    if(mode==SHADOW_FAIL && armed)return -1;
    return EARLY+(int)armed++;
}
static int set_timer(int fd,int flags,const struct itimerspec *v,struct itimerspec *old)
{
    if((fd!=EARLY && fd!=LATE) || old || flags!=TFD_TIMER_ABSTIME ||
       v->it_interval.tv_sec || v->it_interval.tv_nsec || v->it_value.tv_nsec ||
       v->it_value.tv_sec!=(fd==EARLY?820:43420) || alarms[fd]){
        invalid=1;
        return -1;
    }
    alarms[fd]=(uint64_t)v->it_value.tv_sec*1000;
    return 0;
}
static int get_timer(int fd,struct itimerspec *v)
{
    if((fd!=EARLY && fd!=LATE) || alarms[fd]<=tick){invalid=1;return -1;}
    uint64_t left=alarms[fd]-tick;
    if(mode==SHADOW_DRIFT && fd==LATE)left++;
    *v=(struct itimerspec){.it_value={(time_t)(left/1000),(long)(left%1000)*1000000L}};
    return 0;
}
static int close_sim(int fd)
{
    if(fd==EARLY){
        if(mode==RETIRE_FAIL)return -1;
        if(!alarms[LATE] || closed)invalid=1;
        closed=1;
    }
    return 0;
}
static ssize_t command(int fd,struct msghdr *msg,int flags)
{
    int parent=fd==PARENT;
    int identify=!parent && tick==33000;
    if((!parent && fd!=HANDOFF) || flags!=MSG_DONTWAIT || msg->msg_iovlen!=1 ||
       msg->msg_iov->iov_len!=(identify?sizeof(pid_t):1)){invalid=1;return -1;}
    struct cmsghdr *c=CMSG_FIRSTHDR(msg);
    if(!c){invalid=1;return -1;}
    c->cmsg_level=SOL_SOCKET;
    c->cmsg_type=SCM_CREDENTIALS;
    c->cmsg_len=CMSG_LEN(sizeof(struct ucred));
    struct ucred peer={.pid=parent || identify?1:27,.uid=0};
    if(identify && mode==BAD_PARENT)peer.pid=3;
    if(!identify && !parent && mode==BAD_COORDINATOR)peer.pid=28;
    if(mode==WRONG_UID && !parent && !identify)peer.uid=1000;
    if(mode==TRUNCATED && !parent && !identify)msg->msg_flags=MSG_CTRUNC;
    memcpy(CMSG_DATA(c),&peer,sizeof(peer));
    if(identify){
        pid_t child=27;
        memcpy(msg->msg_iov->iov_base,&child,sizeof(child));
        return sizeof(child);
    }
    char op=parent?(tick==34000?'B':'D'):'L';
    if(op=='D')released++;
    memcpy(msg->msg_iov->iov_base,&op,1);
    return 1;
}
static ssize_t submit(int fd,const void *buf,size_t n,int flags)
{
    if(n!=1 || flags!=(MSG_NOSIGNAL|MSG_DONTWAIT)){invalid=1;return -1;}
    if(fd==OBSERVER && *(const char *)buf=='T'){probes++;return 1;}
    if(fd==HANDOFF && *(const char *)buf=='Y' && closed && !acknowledged){
        if(mode==ACK_LOSS)return -1;
        acknowledged++;
        return 1;
    }
    invalid=1;
    return -1;
}
static ssize_t sample(int fd,void *buf,size_t n,int flags)
{
    if(fd!=OBSERVER || flags!=(MSG_DONTWAIT|MSG_TRUNC)){invalid=1;return -1;}
    unsigned last=mode==LAST_MISSING?719:720;
    while(slot<last && stamps[slot+1]<=tick)slot++;
    uint64_t value=stamps[slot];
    if(mode==FUTURE_SAMPLE && tick>=43300000)value=tick+1;
    /* Permit the fallback timer to be exercised independently of the
     * final sensor expiry. These cases intentionally assume fresh samples. */
    if(mode==DEADLINE || mode==TOO_LATE)value=tick;
    return snprintf(buf,n,"%" PRIu64 "\n",value);
}
static int signals(struct pollfd *f,nfds_t num,int timeout)
{
    if((num!=2 && num!=3) || timeout!=1000 || tick>=43426000 ||
       f[0].fd!=(closed?LATE:EARLY)){
        invalid=1;return -1;
    }
    if(num==2){
        if(f[1].fd!=OBSERVER){invalid=1;return -1;}
        if(mode==LATE_OBSERVER && tick==43300000){tick+=1000;return 0;}
        f[1].revents=POLLIN;
        return 1;
    }
    tick+=1000;
    if(tick>=alarms[f[0].fd]){
        f[0].revents=POLLIN;
        if(mode==TOO_LATE)tick+=5000;
        return 1;
    }
    if(f[2].fd==HANDOFF && (tick==33000 || tick==(mode==LATE_REQUEST?120000:109000))){
        f[2].revents=tick>33000 && mode==EARLY_CHANNEL_LOSS?POLLHUP:POLLIN;
        return 1;
    }
    if((tick==34000 && mode!=NO_B) || (tick==43350000 && (mode==NORMAL || mode==PLATFORM))){
        f[1].revents=POLLIN;
        return 1;
    }
    return 0;
}

#define clock_gettime simulated_clock
#define timerfd_create make_timer
#define timerfd_gettime get_timer
#define timerfd_settime set_timer
#define close close_sim
#define recvmsg command
#define send submit
#define recv sample
#define poll signals
#define recovery_platform_ready ready
#include "logic.inc"

int main(void)
{
    int vm=getpid()==1;
    int fd=vm?open("/fixture-console",O_WRONLY|O_NOFOLLOW):STDOUT_FILENO;
    if(fd<0)return 1;
    for(mode=NORMAL;mode<CASES;mode++){
        tick=32000;
        acknowledged=armed=released=slot=closed=probes=0;
        invalid=0;
        guard_channel=HANDOFF;
        memset(alarms,0,sizeof alarms);
        int status=simulate();
        dprintf(fd,"S12 %u %" PRIu64 " %u %u %u %u %u %u %d %d\n",
                mode,tick,acknowledged,armed,closed,released,slot,probes,status,invalid);
    }
    dprintf(fd,"N9 end\n");
    if(vm)for(;;)pause();
    return 0;
}
