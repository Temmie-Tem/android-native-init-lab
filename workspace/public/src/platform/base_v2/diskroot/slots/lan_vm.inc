/* ARM VM only. Both ends of the cable are inside the guest. */
#include <linux/rtnetlink.h>
#include <linux/veth.h>
#include <pty.h>
static int home_ns, peer_ns;
static uint32_t guest_ip, test_ip, outside_ip;
static struct rtattr *attribute(struct nlmsghdr *m,int type,const void *value,int n)
{
    struct rtattr *r=(void*)((char*)m+NLMSG_ALIGN(m->nlmsg_len));
    r->rta_type=type;
    r->rta_len=RTA_LENGTH(n);
    if(n)memcpy(RTA_DATA(r),value,n);
    m->nlmsg_len+=RTA_ALIGN(r->rta_len);
    assert(m->nlmsg_len<512);
    return r;
}
static void group_end(struct nlmsghdr *m,struct rtattr *r)
{
    r->rta_len=(char*)m+m->nlmsg_len-(char*)r;
}
static void veth_pair(void)
{
    struct {struct nlmsghdr n; struct ifinfomsg i; char rest[512];} msg={0};
    struct nlmsghdr *m=&msg.n;
    m->nlmsg_len=NLMSG_LENGTH(sizeof msg.i);
    m->nlmsg_type=RTM_NEWLINK;
    m->nlmsg_flags=NLM_F_REQUEST|NLM_F_CREATE|NLM_F_EXCL|NLM_F_ACK;
    attribute(m,IFLA_IFNAME,"wlan0",6);
    struct rtattr *info=attribute(m,IFLA_LINKINFO,NULL,0);
    attribute(m,IFLA_INFO_KIND,"veth",5);
    struct rtattr *data=attribute(m,IFLA_INFO_DATA,NULL,0);
    struct rtattr *peer=attribute(m,VETH_INFO_PEER,&msg.i,sizeof msg.i);
    attribute(m,IFLA_IFNAME,"peer0",6);
    attribute(m,IFLA_NET_NS_FD,&peer_ns,sizeof peer_ns);
    group_end(m,peer);group_end(m,data);group_end(m,info);
    int fd=socket(AF_NETLINK,SOCK_RAW,NETLINK_ROUTE);
    assert(fd>=0 && send(fd,m,m->nlmsg_len,0)==m->nlmsg_len);
    assert(recv(fd,&msg,sizeof msg,0)>0 && m->nlmsg_type==NLMSG_ERROR);
    int err=((struct nlmsgerr*)NLMSG_DATA(m))->error;
    dprintf(2,"VM link errno=%d expected=0\n",err);
    assert(!err && !close(fd));
}
static void configure(const char *name,uint32_t ip)
{
    int fd=socket(AF_INET,SOCK_DGRAM,0);
    struct ifreq r={0};
    strcpy(r.ifr_name,name);
    struct sockaddr_in a={.sin_family=AF_INET,.sin_addr.s_addr=htonl(ip)};
    memcpy(&r.ifr_addr,&a,sizeof a);
    assert(!ioctl(fd,SIOCSIFADDR,&r));
    a.sin_addr.s_addr=htonl(UINT32_MAX<<8);
    memcpy(&r.ifr_netmask,&a,sizeof a);
    assert(!ioctl(fd,SIOCSIFNETMASK,&r) && !ioctl(fd,SIOCGIFFLAGS,&r));
    r.ifr_flags|=IFF_UP;
    assert(!ioctl(fd,SIOCSIFFLAGS,&r) && !close(fd));
}
static void vm_lan(void)
{
    const char *files[]={"/nft_limit.ko","/veth.ko"};
    for(int i=0;i<2;i++){
        int fd=open(files[i],O_RDONLY);
        assert(fd>=0 && !syscall(SYS_finit_module,fd,"",0) && !close(fd));
    }
    pid_t child=fork();
    if(!child){execl("/l1-filter","l1-filter",NULL);_exit(127);}
    int st;
    assert(child>0 && waitpid(child,&st,0)==child && !st);
    home_ns=open("/proc/self/ns/net",O_RDONLY|O_CLOEXEC);
    assert(home_ns>=0 && !unshare(CLONE_NEWNET));
    peer_ns=open("/proc/self/ns/net",O_RDONLY|O_CLOEXEC);
    assert(peer_ns>=0 && !setns(home_ns,CLONE_NEWNET));
    veth_pair();
    guest_ip=(SLOT_PEER&~255U)+2;
    while(guest_ip==SLOT_PEER || guest_ip==SLOT_ROUTER)guest_ip++;
    test_ip=guest_ip+1;
    while(test_ip==SLOT_PEER || test_ip==SLOT_ROUTER)test_ip++;
    outside_ip=test_ip^256;
    configure("wlan0",guest_ip);
    configure("wlan0:x",guest_ip^256);
    assert(!setns(peer_ns,CLONE_NEWNET));
    configure("peer0",test_ip);
    configure("peer0:x",outside_ip);
    configure("peer0:g",SLOT_ROUTER);
    assert(!setns(home_ns,CLONE_NEWNET));
}
static int vm_http(uint32_t from,int port,int expected)
{
    assert(!setns(peer_ns,CLONE_NEWNET));
    int s=socket(AF_INET,SOCK_STREAM|SOCK_NONBLOCK,0);
    struct sockaddr_in a={.sin_family=AF_INET,.sin_addr.s_addr=htonl(from)};
    assert(s>=0 && !bind(s,(void*)&a,sizeof a));
    a.sin_port=htons(port);
    a.sin_addr.s_addr=htonl(guest_ip);
    assert(connect(s,(void*)&a,sizeof a)<0 && errno==EINPROGRESS);
    assert(!setns(home_ns,CLONE_NEWNET));
    struct pollfd p={s,POLLOUT,0};
    int n=poll(&p,1,expected?4000:500);
    dprintf(2,"VM HTTP port=%d peer=%s ready=%d expected=%d\n",port,
            from==test_ip?"home":from==outside_ip?"other":"router",n,expected);
    assert(n==!!expected);
    if(expected==2){
        dprintf(s,"GET / HTTP/1.0\r\n");
        usleep(450000);
        return s;
    }
    if(expected){
        int e=-1;
        socklen_t len=sizeof e;
        assert(!getsockopt(s,SOL_SOCKET,SO_ERROR,&e,&len) && !e);
        dprintf(s,"GET /index.lighttpd.html HTTP/1.0\r\nHost: localhost\r\n\r\n");
        p.events=POLLIN;
        char buf[8192]={0};
        size_t pos=0;
        while(pos<sizeof buf-1 && poll(&p,1,3000)>0){
            ssize_t size=read(s,buf+pos,sizeof buf-pos-1);
            if(size<=0)break;
            pos+=size;
        }
        dprintf(2,"VM HTTP bytes=%zu status=%.16s\n",pos,buf);
        assert(strstr(buf," 200 OK") && strstr(buf,"lighttpd") && pos>=3388);
    }
    close(s);
    return 0;
}
static void vm_ctl(int expected,char *op,char *name,char *port)
{
    int m,s,st;
    assert(!openpty(&m,&s,NULL,NULL,NULL));
    pid_t p=fork();
    if(!p){
        assert(!setsid() || getpid()==getsid(0));
        assert(dup2(s,0)==0 && dup2(s,1)==1 && dup2(s,2)==2 && !close_range(3,~0U,0));
        assert(!setgroups(0,NULL) && !setgid(1000) && !setuid(1000));
        execl("/slot-enter","slot-enter",op,name,port,NULL);
        _exit(126);
    }
    close(s);
    char b[512];
    ssize_t n;
    while((n=read(m,b,sizeof b))>0)assert(write(2,b,n)==n);
    close(m);
    assert(waitpid(p,&st,0)==p && WIFEXITED(st) && WEXITSTATUS(st)==expected);
}
static void vm_publish(void)
{
#ifdef SERVER6
    vm_ctl(0,"apt-status",NULL,NULL);
#endif
    vm_ctl(0,"ports",NULL,NULL);
    if(!access("/restore",F_OK)){
        vm_http(test_ip,80,1);
        vm_ctl(0,"unpublish",NULL,NULL);
        vm_http(test_ip,80,0);
        return;
    }
    if(!access("/stop",F_OK)){
        vm_http(test_ip,80,1);
        return;
    }
    vm_http(test_ip,80,0);
    if(!access("/disabled",F_OK))return;
    if(!access("/nginx",F_OK)){
        vm_ctl(0,"publish","nginx","80");
        vm_http(test_ip,80,1);
        dprintf(2,"VM NGINX PASS\n");
        return;
    }
    vm_ctl(2,"publish","lighttpd","2222");
    vm_ctl(2,"publish","nginx","18080");
    vm_ctl(2,"publish","cron","80");
    int fd=socket(AF_INET,SOCK_STREAM,0);
    struct sockaddr_in a={.sin_family=AF_INET,.sin_port=htons(81)};
    assert(fd>=0 && !bind(fd,(void*)&a,sizeof a) && !listen(fd,1));
    vm_ctl(1,"publish","lighttpd","81");
    vm_http(test_ip,81,0);
    close(fd);
    vm_ctl(0,"publish","lighttpd","81");
    vm_http(test_ip,81,1);
    vm_ctl(1,"publish","nginx","80");
    vm_ctl(0,"unpublish",NULL,NULL);
    vm_http(test_ip,81,0);
    vm_ctl(0,"publish","lighttpd","80");
    vm_http(outside_ip,80,0);
    vm_http(SLOT_ROUTER,80,0);
    vm_http(test_ip,80,1);
    dprintf(2,"VM LAN PASS\n");
}
/* Once the filter set is flushed, LAN FINs may be dropped as well.
 * Inspect local TCP and independent process teardown, not remote timing. */
static int local_http_sockets(void)
{
    FILE *f=fopen("/proc/net/tcp","r");
    assert(f);
    char line[512];
    int open=0;
    while(fgets(line,sizeof line,f)){
        unsigned port,state_code;
        if(sscanf(line," %*d: %*x:%x %*x:%*x %x",&port,&state_code)==2 &&
            port==80 && (state_code==1 || state_code==10))open++;
    }
    assert(!ferror(f) && !fclose(f));
    dprintf(1,"VM HTTP local listening or established=%d\n",open);
    return open;
}
