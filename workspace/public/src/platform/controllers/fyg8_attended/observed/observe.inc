/* Private RAM observer, created before watchdog open. No B mount, no
 * device action or service request. All data paths are one way. */
#include <linux/inet_diag.h>
#include <linux/sock_diag.h>
#include <linux/rtnetlink.h>
#include <linux/tcp.h>
#include <stddef.h>
#include <sys/pidfd.h>
#include <sys/resource.h>
_Static_assert(offsetof(struct tcp_info,tcpi_bytes_acked)==120,"TCP_INFO ABI");
_Static_assert(offsetof(struct tcp_info,tcpi_bytes_sent)==200,"TCP_INFO ABI");
extern const char *obs_lan_host(void);
struct obs_copy { int64_t time, peak, sampled, battery; };
static int obs_actor=-1;
static int obs_output=-1, obs_input=-1, obs_cancelled;
static int obs_query(int fd,const struct obs_copy *copy);

/* One exact service, local WLAN address, remote lab host and established or draining sockets
 * only. FIN_WAIT1 shows queued transport activity, not application progress. */
static int obs_flow(uint32_t local,uint32_t peer,int64_t *v)
{
    int fd=socket(AF_NETLINK,SOCK_RAW|SOCK_CLOEXEC|SOCK_NONBLOCK,NETLINK_SOCK_DIAG);
    if(fd<0)return 0;
    struct {struct nlmsghdr h;struct inet_diag_req_v2 q;} req={
        .h={.nlmsg_len=sizeof(req),.nlmsg_type=SOCK_DIAG_BY_FAMILY,
            .nlmsg_flags=NLM_F_REQUEST|NLM_F_DUMP,.nlmsg_seq=1},
        .q={.sdiag_family=AF_INET,.sdiag_protocol=IPPROTO_TCP,
            .idiag_ext=1U<<(INET_DIAG_INFO-1),.idiag_states=(1U<<1)|(1U<<4)}};
    req.q.id.idiag_sport=htons(8080);
    struct sockaddr_nl dest={.nl_family=AF_NETLINK};
    int count=0,done=0;
    if(sendto(fd,&req,sizeof(req),MSG_DONTWAIT,(void*)&dest,sizeof(dest))!=sizeof(req))goto out;
    for(int batch=0;batch<4&&!done;batch++){
        struct pollfd p={fd,POLLIN,0};
        if(poll(&p,1,12)!=1)goto out;
        union { struct nlmsghdr align; char buf[16384]; } b;
        struct sockaddr_nl from={0};
        socklen_t fl=sizeof(from);
        int n=recvfrom(fd,b.buf,sizeof(b.buf),MSG_TRUNC,(void*)&from,&fl);
        if(n<=0||(unsigned)n>sizeof(b.buf)||fl!=sizeof(from)||from.nl_pid)goto out;
        for(struct nlmsghdr *h=(void*)b.buf;NLMSG_OK(h,n);h=NLMSG_NEXT(h,n)){
            if(h->nlmsg_seq!=1 || (h->nlmsg_flags&NLM_F_DUMP_INTR))goto out;
            if(h->nlmsg_type==NLMSG_DONE){
                if(h->nlmsg_len<NLMSG_LENGTH(sizeof(int)) || *(int*)NLMSG_DATA(h))goto out;
                done=1;break;
            }
            if(h->nlmsg_type!=SOCK_DIAG_BY_FAMILY || h->nlmsg_len<NLMSG_LENGTH(sizeof(struct inet_diag_msg)))goto out;
            struct inet_diag_msg *m=NLMSG_DATA(h);
            if(m->idiag_family!=AF_INET||(m->idiag_state!=1&&m->idiag_state!=4)||
               m->idiag_uid!=33||
               m->id.idiag_sport!=htons(8080)||!m->id.idiag_dport||
               m->id.idiag_src[0]!=local||m->id.idiag_dst[0]!=peer)continue;
            if(++count!=1)goto out;
            int len=h->nlmsg_len-NLMSG_LENGTH(sizeof(*m));
            struct rtattr *a=(void*)(m+1);
            for(;RTA_OK(a,len);a=RTA_NEXT(a,len)){
                if(a->rta_type!=INET_DIAG_INFO||RTA_PAYLOAD(a)<208)continue;
                struct tcp_info t={0};
                memcpy(&t,RTA_DATA(a),208);
                if(t.tcpi_state!=m->idiag_state)goto out;
                v[0]=ntohs(m->id.idiag_dport);
                v[1]=m->id.idiag_cookie[0];v[2]=m->id.idiag_cookie[1];
                v[3]=t.tcpi_bytes_sent;v[4]=t.tcpi_bytes_acked;
                v[5]=t.tcpi_unacked;v[6]=t.tcpi_notsent_bytes;
                v[7]=t.tcpi_total_retrans;v[8]=t.tcpi_rto;
                v[10]=t.tcpi_state;v[11]=m->idiag_uid;
            }
        }
    }
out:
    close(fd);
    return done && count==1 && v[0]>0;
}

static int64_t obs_counter(const char *path)
{
    char s[48],tail;
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_NONBLOCK|O_NOFOLLOW);
    if(fd<0)return -1;
    int n=read(fd,s,sizeof(s)-1);
    close(fd);
    long long v;
    if(n<=1||n>=(int)sizeof(s)-1||s[n-1]!='\n')return -1;
    s[n-1]=0;
    return sscanf(s,"%lld%c",&v,&tail)==1 && v>=0?v:-1;
}

static void obs_errors(int *fd,int64_t *errors,int64_t *lost)
{
    for(int i=0;*fd>=0 && i<64;i++){
        char buf[8192];
        ssize_t n=read(*fd,buf,sizeof buf);
        if(n<0&&(errno==EAGAIN || errno==EINTR))break;
        if(n<0&&errno==EPIPE){++*lost;continue;}
        if(n<=0){close(*fd);*fd=-1;*errors=-1;break;}
        /* Only PRI. No strings, identifiers, stack or message bodies leave RAM. */
        unsigned pri=0;
        int j=0;
        while(j<n && j<3 && buf[j]>='0' && buf[j]<='9')pri=10*pri+(buf[j++]-'0');
        if(!j||j>=n||buf[j]!=','){++*lost;continue;}
        if(pri<=3)++*errors;
    }
}

static void obs_collect(int mirror,int reports,pid_t parent)
{
    int a=fcntl(mirror,F_DUPFD_CLOEXEC,16),b=fcntl(reports,F_DUPFD_CLOEXEC,16);
    if(a<0||b<0||dup2(a,3)<0||dup2(b,4)<0||close_range(5,UINT_MAX,0)||
       close_range(0,2,0)||prctl(PR_SET_PDEATHSIG,SIGKILL)||getppid()!=parent)_exit(51);
    struct ifreq i={.ifr_name="wlan0"};
    int fd=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC,0);
    struct in_addr peer;
    if(fd<0||ioctl(fd,SIOCGIFADDR,&i)||inet_pton(AF_INET,obs_lan_host(),&peer)!=1)_exit(52);
    uint32_t local=((struct sockaddr_in*)&i.ifr_addr)->sin_addr.s_addr;
    close(fd);
    int log=open("/dev/kmsg",O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
    if(log>=0 && lseek(log,0,SEEK_END)<0){close(log);log=-1;}
    if(prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)||setgroups(0,NULL)||setgid(65531)||setuid(65531)||
       prctl(PR_SET_PDEATHSIG,SIGKILL)||getppid()!=parent)_exit(53);
    (void)setpriority(PRIO_PROCESS,0,10);
    const char *files[]={"/sys/class/net/wlan0/carrier","/sys/class/net/wlan0/statistics/tx_bytes",
        "/sys/class/net/wlan0/statistics/rx_bytes","/sys/class/net/wlan0/statistics/tx_errors",
        "/sys/class/net/wlan0/statistics/rx_errors","/sys/class/net/wlan0/statistics/tx_dropped"};
    struct obs_copy last={0,-1,0,-1};
    int64_t errors=log<0?-1:0,lost=log<0?-1:0;
    int64_t prev_port=-1,prev_retrans=0,prev_err=errors,prev_link=-1;
    uint64_t next=0,events[4]={0};
    unsigned ne=0,seq=0,drops=0;
    for(unsigned n=0;n<4000 && getppid()==parent && now_ms()<SERVICE_END;n++){
        struct obs_copy t;
        for(int j=0;j<4 && recv(3,&t,sizeof t,MSG_TRUNC|MSG_DONTWAIT)==sizeof(t);j++)last=t;
        int64_t v[28]={0};
        for(int k=0;k<6;k++)v[8+k]=obs_counter(files[k]);
        obs_errors(&log,&errors,&lost);
        v[14]=errors;v[15]=lost;
        if(!last.time || !obs_flow(local,peer.s_addr,v+16))for(int j=16;j<28;j++)v[j]=-1;
        uint64_t now=now_ms();
        int event=errors>prev_err?1:(v[8]!=prev_link&&prev_link>=0)?2:
            (v[16]>0 && v[16]==prev_port && v[23]>prev_retrans)?3:0;
        prev_port=v[16];prev_retrans=v[23];prev_err=errors;prev_link=v[8];
        if(now>=next || (event && now>=events[ne%4]+10000)){
            if(now>=next){event=0;next=now+1000;}else events[ne++%4]=now;
            v[0]=++seq;v[1]=now;v[2]=drops;v[3]=event;
            v[4]=last.time;v[5]=last.peak;v[6]=last.sampled;v[7]=last.battery;
            v[25]=(last.time>0 && now>=(uint64_t)last.time && now-last.time<=2200);
            if(send(4,v,sizeof(v),MSG_NOSIGNAL|MSG_DONTWAIT)!=sizeof(v))drops++;
        }
        usleep(200000);
    }
    _exit(0);
}

static int obs_listener(unsigned port)
{
    int fd=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    struct sockaddr_in a={.sin_family=AF_INET,.sin_port=htons(port)};
    if(fd<0)return -1;
    if(setsockopt(fd,SOL_SOCKET,SO_BINDTODEVICE,"usb0",5)||
       inet_pton(AF_INET,canary_device_ip,&a.sin_addr)!=1||
       bind(fd,(struct sockaddr*)&a,sizeof a)||listen(fd,1)){close(fd);return -1;}
    return fd;
}

static void obs_spawn(int listener,int data,int role,pid_t parent)
{
    pid_t child=fork();
    if(child)return;
    int a=fcntl(listener,F_DUPFD_CLOEXEC,16),b=fcntl(data,F_DUPFD_CLOEXEC,16);
    unsigned uid=role?65533:65532;
    if(a<0||b<0||dup2(a,3)<0||dup2(b,4)<0||close_range(5,UINT_MAX,0)||
       prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)||setgroups(0,NULL)||setgid(uid)||setuid(uid)||
       prctl(PR_SET_PDEATHSIG,SIGKILL)||getppid()!=parent)_exit(54);
    execl("/transport",role?"observe":"cancel",canary_host_ip,NULL);
    _exit(55);
}

static void obs_start(void)
{
    pid_t parent=getpid();
    int ctl[2]={-1,-1},mirror[2]={-1,-1},reports[2]={-1,-1},s=obs_listener(47650),c=obs_listener(47651);
    if(s<0||c<0||socketpair(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0,mirror)||
       socketpair(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0,reports)||
       socketpair(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0,ctl)){
        close(s);close(c);
        for(unsigned j=0;j<2;j++){close(mirror[j]);close(reports[j]);close(ctl[j]);}
        return;
    }
    shutdown(mirror[0],SHUT_RD);shutdown(mirror[1],SHUT_WR);
    shutdown(reports[0],SHUT_RD);shutdown(reports[1],SHUT_WR);
    shutdown(ctl[0],SHUT_RD);shutdown(ctl[1],SHUT_WR);
    if(!fork())obs_collect(mirror[1],reports[0],parent);
    obs_spawn(s,reports[1],1,parent);
    obs_spawn(c,ctl[0],0,parent);
    close(s);close(c);close(ctl[0]);close(reports[0]);close(reports[1]);close(mirror[1]);
    obs_output=mirror[0];obs_input=ctl[1];
}
