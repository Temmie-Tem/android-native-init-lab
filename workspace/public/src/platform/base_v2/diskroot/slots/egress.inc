/* The session has only loopback. A fixed-target relay, born before
 * namespace setup, gets exactly one listening socket via SCM_RIGHTS.
 * It has neither a disk view nor access to the old mount or PID namespace
 * via an inherited descriptor. The station also checks CONNECT and SNI. */
static pid_t relay_pid;
static void copy_streams(int client,int station)
{
    struct pollfd fds[2]={{client,POLLIN,0},{station,POLLIN,0}};
    unsigned char buf[16384];
    while (poll(fds,2,15000)>0) {
        for(int i=0;i<2;i++) if(fds[i].revents) {
            ssize_t n=read(fds[i].fd,buf,sizeof buf);
            if(n<=0)return;
            for(ssize_t at=0;at<n;){
                ssize_t m=send(fds[1-i].fd,buf+at,n-at,MSG_NOSIGNAL);
                if(m<=0)return;
                at+=m;
            }
        }
    }
}

static int relay_message(int channel,int listener)
{
    char message='L';
    struct iovec iov={&message,1};
    union {struct cmsghdr h; char bytes[CMSG_SPACE(sizeof(int))];} ctl={0};
    struct msghdr m={.msg_iov=&iov,.msg_iovlen=1,.msg_control=ctl.bytes,.msg_controllen=sizeof ctl};
    struct cmsghdr *h=CMSG_FIRSTHDR(&m);
    if (listener>=0) {
        h->cmsg_level=SOL_SOCKET;
        h->cmsg_type=SCM_RIGHTS;
        h->cmsg_len=CMSG_LEN(sizeof(int));
        memcpy(CMSG_DATA(h),&listener,sizeof listener);
        return sendmsg(channel,&m,MSG_NOSIGNAL)==1?0:-1;
    }
    if(recvmsg(channel,&m,MSG_CMSG_CLOEXEC)!=1 || message!='L' || !CMSG_FIRSTHDR(&m) ||
       h->cmsg_type!=SCM_RIGHTS || h->cmsg_level!=SOL_SOCKET ||
       h->cmsg_len!=CMSG_LEN(sizeof(int)))return -1;
    memcpy(&listener,CMSG_DATA(h),sizeof listener);
    return listener;
}

static void relay_loop(int chan)
{
    if(chroot("/s4/empty") || chdir("/") || setgroups(0,NULL) || setgid(42) || setuid(42) ||
       prctl(PR_SET_DUMPABLE,0) || prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0))_exit(84);
    int fd=relay_message(chan,-1);
    if(fd<0 || close(chan))_exit(85);
    struct sockaddr_in addr={.sin_family=AF_INET,.sin_port=htons(3143)};
    if(inet_pton(AF_INET,SLOT_STATION,&addr.sin_addr)!=1)_exit(86);
    unsigned workers=0;
    for(;;){
        int c=accept4(fd,NULL,NULL,SOCK_CLOEXEC);
        if(c<0){if(errno==EINTR)continue;_exit(87);}
        while(workers && waitpid(-1,NULL,WNOHANG)>0)workers--;
        pid_t worker=-1;
        if(child_detail->fetch && workers<4)worker=fork();
        if(!worker){
            alarm(180);
            close(fd);
            int s=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
            if(s>=0 && !connect(s,(void*)&addr,sizeof addr))copy_streams(c,s);
            _exit(0);
        }
        if(worker>0)workers++;
        close(c);
    }
}

static int private_network(void)
{
    int ch[2];
    if(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,ch))return -1;
    relay_pid=fork();
    if(!relay_pid){
        int chan=fcntl(ch[1],F_DUPFD_CLOEXEC,10);
        if(chan<0 || dup3(chan,3,O_CLOEXEC)<0 || close_range(4,~0U,0))_exit(83);
        relay_loop(3);
        _exit(88);
    }
    if(relay_pid<0 || close(ch[1]) || unshare(CLONE_NEWNET))return -1;
    int listener=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    struct ifreq req={.ifr_name="lo"};
    struct sockaddr_in local={.sin_family=AF_INET,.sin_port=htons(3143)};
    if(listener<0 || ioctl(listener,SIOCGIFFLAGS,&req))return -1;
    req.ifr_flags|=IFF_UP;
    if(ioctl(listener,SIOCSIFFLAGS,&req))return -1;
    /* With only the default loopback address glibc AI_ADDRCONFIG
     * rejects even numeric IPv4 proxy destinations. Add a local alias
     * for the pinned peer in this isolated namespace. No veth or route
     * to any external network. Only the relay owns an outer socket. */
    strcpy(req.ifr_name,"lo:apt");
    if(inet_pton(AF_INET,SLOT_STATION,&local.sin_addr)!=1)return -1;
    memcpy(&req.ifr_addr,&local,sizeof local);
    return ioctl(listener,SIOCSIFADDR,&req) || bind(listener,(void*)&local,sizeof local) ||
        listen(listener,8) || relay_message(ch[0],listener) || close(listener) || close(ch[0]);
}
