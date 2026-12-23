/* Only the RAM storage worker owns this socket and changes the initially
 * empty nft set. The isolated broker can receive accepted streams only.
 * No paths, bind addresses, nft text or raw port numbers on this channel. */
static int ingress=-1;
static int policy_id;
static int gate=-1;

static int filter_port(int port)
{
    pid_t p=fork();
    if(!p){
        alarm(1);
        const char *file=port==80?"/s4/open80":port==81?"/s4/open81":"/s4/shut";
        if(close_range(3,~0U,0) || unshare(CLONE_NEWNS) ||
           mount(NULL,"/",NULL,MS_PRIVATE|MS_REC,NULL) ||
           mount(file,"/l1.nft",NULL,MS_BIND,NULL))_exit(125);
        execle("/l1-filter","l1-filter",NULL,(char *const[]){NULL});
        _exit(127);
    }
    int st;
    if(p<0)return errno;
    pid_t got;
    do got=waitpid(p,&st,0);while(got<0 && errno==EINTR);
    return got==p && !st?0:EIO;
}

static int home_address(int sock,struct sockaddr_in *a)
{
    struct ifreq req={.ifr_name="wlan0"};
    if(ioctl(sock,SIOCGIFADDR,&req))return errno;
    memcpy(a,&req.ifr_addr,sizeof *a);
    uint32_t host=ntohl(a->sin_addr.s_addr);
    if(!same_lan(host,SLOT_PEER,SLOT_ROUTER) || host==SLOT_PEER)return EADDRNOTAVAIL;
    if(ioctl(sock,SIOCGIFNETMASK,&req))return errno;
    struct sockaddr_in mask;
    memcpy(&mask,&req.ifr_netmask,sizeof mask);
    return ntohl(mask.sin_addr.s_addr)==(UINT32_MAX<<8)?0:ENETUNREACH;
}

static int close_gate(void)
{
    if(gate<0)return 0;
    int e=filter_port(0);
    close(gate);
    gate=-1;
    return e;
}

static int open_gate(int id)
{
    int port=web_port(id);
    if(!port)return EINVAL;
    int fd=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    if(fd<0)return errno;
    struct sockaddr_in a;
    int e=home_address(fd,&a);
    int one=1;
    if(!e){
        a.sin_port=htons(port);
        if(setsockopt(fd,SOL_SOCKET,SO_BINDTODEVICE,"wlan0",sizeof "wlan0") ||
           setsockopt(fd,SOL_SOCKET,SO_REUSEADDR,&one,sizeof one) ||
           bind(fd,(void*)&a,sizeof a) || listen(fd,4))e=errno;
    }
    if(!e && (e=filter_port(port))!=0)filter_port(0);
    if(e){close(fd);return e;}
    gate=fd;
    return 0;
}

/* Only one request outstanding, issued by namespace PID 1. No repeated
 * bind after a conflict or a lost lease. A fresh operator command is needed. */
static void serve_gate(int channel)
{
    if(child_detail->pending){
        int id=child_detail->want;
        int e=close_gate();
        if(!e && id)e=life->slot_stop?ECANCELED:open_gate(id);
        child_detail->actual=e?-e:id;
        child_detail->pending=0;
        if(e)acm_note("check=lan_gate expected=0 errno",e);
    }
    if(gate<0)return;
    struct sockaddr_in addr,local;
    socklen_t len=sizeof local;
    int e=home_address(gate,&addr);
    if(e || getsockname(gate,(void*)&local,&len) || addr.sin_addr.s_addr!=local.sin_addr.s_addr){
        acm_note("check=lan_lease expected=0 errno",e?e:EADDRNOTAVAIL);
        close_gate();
        child_detail->actual=-(e?e:EADDRNOTAVAIL);
        return;
    }
    len=sizeof addr;
    int c=accept4(gate,(void*)&addr,&len,SOCK_CLOEXEC);
    if(c<0)return;
    uint32_t src=ntohl(addr.sin_addr.s_addr);
    if(same_lan(src,SLOT_PEER,SLOT_ROUTER) && src!=ntohl(local.sin_addr.s_addr))
        (void)relay_message(channel,c);
    close(c);
}
