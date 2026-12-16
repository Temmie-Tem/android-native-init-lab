/* No NICs or disks. The only datagram crosses this guest's renamed loopback. */
#define _GNU_SOURCE
#include <sys/reboot.h>
#include <sys/un.h>
#include <sched.h>
#include "fixture.inc"  /* board route model, stage helpers and real HMAC */

#define CHECK(x) do { if(!(x)){dprintf(2,"VM_ERROR line=%d errno=%d\n",__LINE__,errno);_exit(100);} } while(0)

static uint64_t anchor;
static int branches, calls, recovery, accepted, forks, ticks;
static uint64_t vm_now(void)
{
    /* Start real elapsed time at the first snapshot read. */
    if(branches && !anchor){
        anchor=now_ms();
        return fake_ms;
    }
    return fake_ms+(anchor ? now_ms()-anchor : 0);
}
static int client=-1, peer_fd=-1;
static int vm_poll(struct pollfd *p, int n, int timeout)
{
    CHECK(n==1 && timeout==200 && fake_ms<90000);
    if(is("wrong_peer")){
        /* The generated listener is bound in this trial's private network
         * namespace. Supply a real connection from the guest loopback. */
        struct sockaddr_in addr;
        socklen_t len=sizeof addr;
        CHECK(client==-1 && !getsockname(p->fd,(struct sockaddr *)&addr,&len));
        client=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
        struct ifreq r={.ifr_name="wlan0"};
        CHECK(client>=0 && !ioctl(client,SIOCGIFFLAGS,&r));
        r.ifr_flags|=IFF_UP;
        CHECK(!ioctl(client,SIOCSIFFLAGS,&r));
        addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
        CHECK(!connect(client,(struct sockaddr *)&addr,len));
        CHECK(poll(p,n,timeout)==1 && (p->revents&POLLIN));
        return 1;
    }
    fake_ms+=timeout;
    if(is("dwell_change") && fake_ms==33000)usbc[0x03]=1;
    if(is("configured_no_accept") && fake_ms>=40000)fake_udc=8;
    return 0;
}

static int vm_accept(int fd,struct sockaddr *addr,socklen_t *len,int flags)
{
    peer_fd=accept4(fd,addr,len,flags);
    struct sockaddr_in *peer=(struct sockaddr_in *)addr;
    struct in_addr expected;
    CHECK(is("wrong_peer") && peer_fd>=0 && *len==sizeof(*peer) && peer->sin_family==AF_INET);
    CHECK(inet_pton(AF_INET,GATEWAY,&expected)==1 && peer->sin_addr.s_addr!=expected.s_addr);
    return peer_fd;
}

static int vm_usb(void)
{
    CHECK(recovery==1 && mx.start_ms==32000 && w12_route_authorized);
    calls++;
    if(is("missing_udc")){
        int e;
        char udc[NAME_MAX+1];
        /* Actual board wait, synthetic missing class entry and 10 ms sleeps. */
#define one_entry(path,out) ((void)(out),errno=EIO,ENOENT)
#define nanosleep(t,left) (fake_ms+=(t)->tv_nsec/1000000)
#define now_ms vm_now
#include "udc.inc"
#undef now_ms
#undef nanosleep
#undef one_entry
        _exit(101);
    }
    if(is("usb_error"))return EACCES;
    return 0;
}

#define now_ms vm_now
#define poll vm_poll
#define accept4 vm_accept
#include "accept.inc"
#undef accept4
#undef poll

/* Low-level module fixture. Keep module opens/order, mounts and scripts. */
static int load_module(int fd)
{
    char c;
    static int n;
    CHECK(read(fd,&c,1)==1 && c=='0'+n++);
    return 0;
}
static ssize_t stage_read(int fd,void *buf,size_t n,int flags)
{
    ssize_t r=recv(fd,buf,n,flags);
    if(r==1 && n==1){
        dprintf(2,"STAGE %s %c\n",scenario,*(char*)buf);
        if(*(char*)buf=='r'){
            struct ifreq r={.ifr_name="wlan0"};
            int s=socket(AF_INET,SOCK_DGRAM,0);
            CHECK(s>=0 && !ioctl(s,SIOCGIFFLAGS,&r) && (r.ifr_flags&IFF_UP));
            close(s);
            dprintf(2,"UP\n");
        }
    }
    return r;
}
static int local_pairs;
static int local_pair(int family,int type,int proto,int *fds)
{
    ++local_pairs;
    return socketpair(family,type,proto,fds);
}

/* Wrap only the generated diagnostic, never the VM's PID 1. Delay the
 * namespace wait past its budget without consuming the actual child. */
static pid_t missed;
static pid_t cleanup_wait(pid_t p,int *status,int options)
{
    CHECK(options==WNOHANG);
    if(is("missed_reap") && !missed){
        missed=p;
        CHECK(vm_now()<133750);
        fake_ms+=133750-vm_now();
        return 0;
    }
    CHECK(!missed || p!=missed);
    return waitpid(p,status,options);
}
static int cleanup_kill(pid_t p,int sig)
{
    if((p<0 && is("group_kill_failed")) || (p>0 && is("init_kill_failed"))){
        errno=EPERM;
        return -1;
    }
    return kill(p,sig);
}
static pid_t cleanup_fork(void)
{
    if(is("down_fork_failed")){errno=EAGAIN;return -1;}
    return fork();
}
static int cleanup_ioctl(int fd,unsigned long cmd,struct ifreq *req)
{
    if(is("down_failed") && cmd==SIOCSIFFLAGS){errno=EIO;return -1;}
    if(is("down_readback") && cmd==SIOCSIFFLAGS)return 0;
    return ioctl(fd,cmd,req);
}
#define waitpid cleanup_wait
#define kill cleanup_kill
#define fork cleanup_fork
#define ioctl cleanup_ioctl
#define socketpair local_pair
#define recv stage_read
#include "failure-vm.inc"
#undef ioctl
#undef fork
#undef kill
#undef waitpid
#undef recv
#undef socketpair
#undef now_ms

static int inject_failure(int rc, int error)
{
    CHECK(!branches++ && calls==1 && !accepted && !forks && !bad_writes &&
          recovery==1 && mx.route_writes==route_bus_writes);
    unsigned writes=bus_writes;
    int result=link02_failure(rc,error);
    CHECK(writes==bus_writes && result==rc);
    CHECK(is("late") ? fake_ms==115000 && local_pairs==0 : local_pairs==1);
    dprintf(2,"EDGE %s %d %d %u %llu %d %u\n",scenario,rc,error,route_bus_writes,
            (unsigned long long)diag_completed_ms,ticks,diag_cleanup_faults);
    return result;
}

static int vm_peer(const char *iface)
{
    CHECK(!strcmp(iface,"usb0") && calls==1);
    if(is("late")){fake_ms=115000;return -1;}
    if(is("wrong_peer") || is("no_identity") || is("initial_read_error") || is("dwell_change") ||
       is("write_no_accept") || is("configured_no_accept") || is("hung") || is("short_lease") ||
       is("down_failed") || is("down_fork_failed") || is("down_readback") || is("missed_reap") ||
       is("group_kill_failed") || is("init_kill_failed")){
        int result=accept_peer("wlan0");
        if(is("wrong_peer")){
            CHECK(result==-1 && peer_fd>=0 && fcntl(peer_fd,F_GETFD)==-1 && errno==EBADF);
            close(client);
            dprintf(2,"WRONG_PEER_CLOSED\n");
        }
        return result;
    }
    accepted=1;
    if(is("close"))mx.fd=12345;
    return open("/dev/null",O_RDONLY);
}
static pid_t transport_fork(void)
{
    CHECK(accepted && !branches);
    forks++;
    return is("fork") ? -1 : fork();
}
static int vm_pair(int family,int type,int proto,int *fds)
{
    CHECK(accepted && !branches);
    return is("pair") ? -1 : socketpair(family,type,proto,fds);
}

#define now_ms vm_now
#define link02_failure inject_failure
#define clock_nanosleep(a,b,c,d) ((void)(c),is("sleep"))
#define recovery_platform_ready() (++recovery && !is("recovery"))
#define usb vm_usb
#define accept_peer vm_peer
#define socketpair vm_pair
#define fork transport_fork
#define bridge_start(fd) (is("bridge") ? -1 : 0)
#define obs_start() ((void)0)
#define exercise(fd) 0
#include "session.inc"
#undef exercise
#undef obs_start
#undef bridge_start
#undef fork
#undef socketpair
#undef accept_peer
#undef usb
#undef recovery_platform_ready
#undef clock_nanosleep
#undef link02_failure
#undef now_ms

static int abstract_socket(void)
{
    int fd=socket(AF_UNIX,SOCK_STREAM,0);
    struct sockaddr_un addr={.sun_family=AF_UNIX,.sun_path="\0detached-wpa"};
    CHECK(fd>=0 && !bind(fd,(struct sockaddr *)&addr,sizeof addr));
    return fd;
}

/* Exec fixtures for the absent radio, DHCP server and remote gateway. */
static int tool(int argc,char **argv)
{
    if(!strcmp(argv[0],"transport")){
        char route[832];
        if(recv(4,route,sizeof route,MSG_WAITALL)!=sizeof route || nextbyte(4,'y'))return 1;
        CHECK(send(4,access("/ack",F_OK)?"y\n":"n\n",2,MSG_NOSIGNAL)==2);
        return !access("/tls",F_OK);
    }
    if(argc==3 && !strcmp(argv[1],"--check-lease"))return address_matches(argv[2]);
    if(strstr(argv[0],"wpa_supplicant")){
        CHECK(argc>1 && !strcmp(argv[1],"-B") && fcntl(7,F_GETFD)==-1);
        int sync[2];
        CHECK(pipe(sync)==0);
        pid_t p=fork();
        CHECK(p>=0);
        if(p){
            close(sync[1]);
            return nextbyte(sync[0],'A');
        }
        CHECK(setsid()>0);
        abstract_socket();
        dprintf(2,"DETACHED\n");
        CHECK(write(sync[1],"A",1)==1);
        for(;;)pause();
    }
    if(strstr(argv[0],"wpa_cli")){
        puts("ssid=fixture\nwpa_state=COMPLETED\nkey_mgmt=SAE\nbssid=fixture");
        return 0;
    }
    if(strstr(argv[0],"/iw")){puts("type managed");return 0;}
    CHECK(argc>=2);
    if(!strcmp(argv[1],"udhcpc")){
        if(!access("/hung",F_OK))for(;;)pause();
        setenv("interface","wlan0",1);
        setenv("ip",APT_HOST_IP,1);
        setenv("subnet",MASK,1);
        setenv("router",GATEWAY,1);
        setenv("lease",access("/short_lease",F_OK)?"825":"824",1);
        execl("/run/net/lease","lease","bound",NULL);
        return 98;
    }
    if(!strcmp(argv[1],"ip")){printf("%s dev wlan0\n",GATEWAY);return 0;}
    if(!strcmp(argv[1],"ping")){printf("64 bytes from %s: seq=1\n",GATEWAY);return 0;}
    argv[0]="busybox";
    execv("/box",argv);
    return 99;
}

static int flags(int fd)
{
    struct ifreq r={.ifr_name="wlan0"};
    CHECK(!ioctl(fd,SIOCGIFFLAGS,&r));
    return r.ifr_flags;
}

static void trial(const char *name)
{
    CHECK(!unshare(CLONE_NEWNET));
    int fd=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC,0);
    struct ifreq r={.ifr_name="lo"};
    strcpy(r.ifr_newname,"wlan0");
    CHECK(!ioctl(fd,SIOCSIFNAME,&r));
    struct sockaddr_in dst={.sin_family=AF_INET,.sin_port=htons(48480)};
    CHECK(!bind(fd,(struct sockaddr *)&dst,sizeof dst));

    scenario=name;
    int ready[2];
    CHECK(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,ready));
    int tag=open(name,O_CREAT|O_EXCL|O_WRONLY,0644);
    CHECK(tag>=0);
    close(tag);
    uint64_t before=now_ms();
    pid_t p=fork();
    CHECK(p>=0);
    if(!p){
        close(ready[0]);
        close(fd);
        CHECK(!unshare(CLONE_NEWNS) && !mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL));
        signal(SIGPIPE,SIG_IGN);
        fake_ms=is("early")?31999:is("late_arrival")?105000:is("floor")?60000:32000;
        if(is("initial_read_error"))fail_status_until=32001;
        pmic[0]=is("no_identity")?0:0x15;
        pmic[1]=2;
        usbc[0]=0x1a;
        usbc[1]=0x6e;
        usbc[8]=0x82;
        usbc[10]=0xa1;
        int rc=w12_session();
        CHECK((mx.start_ms!=0)==(calls==1) && (!calls || recovery==1));
        if(is("missed_reap")){
            /* Test-only verification after the unmodified owner returned. */
            siginfo_t info={0};
            CHECK(missed>0 && !waitid(P_PID,missed,&info,WEXITED|WNOWAIT|WNOHANG));
        }else if(branches){
            int status;
            CHECK(waitpid(-1,&status,WNOHANG)==-1 && errno==ECHILD);
        }
        dprintf(2,"PATH %s %d %d %d %d %d %d\n",name,rc,recovery,calls,accepted,forks,branches);
        _exit(rc);
    }
    close(ready[1]);
    struct pollfd watch={ready[0],POLLIN,0};
    char answer;
    CHECK(poll(&watch,1,140000)==1 && (watch.revents&POLLHUP) && recv(ready[0],&answer,1,0)==0);
    close(ready[0]);
    int st;
    CHECK(waitpid(p,&st,0)==p && WIFEXITED(st));
    int still_up=!!(flags(fd)&IFF_UP);
    CHECK(still_up==(is("down_failed") || is("down_readback") || is("down_fork_failed")));
    if(is("missed_reap"))while(waitpid(-1,NULL,WNOHANG)>0){}
    close(abstract_socket());
    unsigned char data[256];
    int n=recv(fd,data,sizeof data,MSG_DONTWAIT);
    CHECK(n==-1 || n==183);
    if(n>0){
        char line[513];
        for(int i=0;i<n;i++)sprintf(line+2*i,"%02x",data[i]);
        dprintf(2,"WIRE %s %s\n",name,line);
        CHECK(recv(fd,data,sizeof data,MSG_DONTWAIT)<0 && errno==EAGAIN);
    }
    dprintf(2,"HUP %s %d %llu\n",name,WEXITSTATUS(st),(unsigned long long)(now_ms()-before));
    close(fd);
    CHECK(!unlink(name));
}

int main(int argc,char **argv)
{
    if(getpid()!=1)return tool(argc,argv);
    CHECK(!mount("devtmpfs","/dev","devtmpfs",MS_NOSUID|MS_NOEXEC,NULL));
    CHECK(!mount("proc","/proc","proc",MS_NOSUID|MS_NOEXEC,NULL));
    int tty=open("/dev/ttyAMA0",O_RDWR|O_NOCTTY);
    for(int i=0;i<3;i++)CHECK(dup2(tty,i)==i);
    CHECK(!chdir("/"));
    char uuid[37];
    CHECK(!fixed_bytes("/proc/sys/kernel/random/boot_id",(unsigned char *)uuid,sizeof uuid));
    dprintf(2,"BOOT %.36s\n",uuid);
    const char *cases[]={"sleep","early","late_arrival","floor","recovery","pair","close","fork",
                         "tls","bridge","ack","success","late","usb_error","missing_udc","wrong_peer",
                         "no_identity","initial_read_error","dwell_change","write_no_accept",
                         "configured_no_accept","group_kill_failed","init_kill_failed","missed_reap",
                         "down_fork_failed","down_failed","down_readback",
                         "short_lease","hung"};
    for(unsigned i=0;i<sizeof cases/sizeof *cases;i++)trial(cases[i]);
    diag_finish(134999);
    CHECK(!diag_cleanup_faults);
    diag_finish(135000);
    CHECK(diag_cleanup_faults==DIAG_OVERRUN);
    dprintf(2,"CUTOFF %u\n",diag_cleanup_faults);
    dprintf(2,"VM_END\n");
    reboot(RB_POWER_OFF);
    return 1;
}
