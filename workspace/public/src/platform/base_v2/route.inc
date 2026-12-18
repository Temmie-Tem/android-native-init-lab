/* The NCM route cannot depend on a permit delivered through NCM.
 * Run only the filtered station bootstrap before the host decision.
 * The private peer validates the exact bootstrap order. The existing
 * signed STA1 exchange subsequently attests those completed stages. */
static const char completed[]="0A1B2C3D4E5F6Gwrapdoligh";
static unsigned char challenge[64];

static int witness_socket(void)
{
    struct sockaddr_in dst={.sin_family=AF_INET,.sin_port=htons(APT_CONTROL_PORT)};
    int s=socket(AF_INET,SOCK_DGRAM|SOCK_NONBLOCK|SOCK_CLOEXEC,0), one=1;
    if(s<0 || inet_pton(AF_INET,APT_HOST_IP,&dst.sin_addr)!=1 ||
       setsockopt(s,SOL_SOCKET,SO_BINDTODEVICE,APT_NET_IF,sizeof(APT_NET_IF)) ||
       setsockopt(s,SOL_SOCKET,SO_DONTROUTE,&one,sizeof(one)) ||
       connect(s,(struct sockaddr*)&dst,sizeof(dst))) {
        if(s>=0)close(s);
        return -1;
    }
    return s;
}

static int pre_route(void)
{
    int pair[2], status;
    if(socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,pair))return 0;
    pid_t parent=getpid(), peer=fork();
    if(!peer){
        if(prctl(PR_SET_PDEATHSIG,SIGKILL)||getppid()!=parent)_exit(81);
        close(pair[0]);
        for(const char *p=completed; *p; ++p){
            char ack[2]={*p,'\n'};
            if(nextbyte(pair[1],*p)||send(pair[1],ack,2,MSG_NOSIGNAL)!=2)_exit(82);
        }
        _exit(0);
    }
    close(pair[1]);
    if(peer<0 || dup2(pair[0],7)<0 || fcntl(7,F_SETFD,0))return 0;
    if(pair[0]!=7)close(pair[0]);
    station();
    close(7);
    if(waitpid(peer,&status,0)!=peer || status || now_ms()>=85000)return 0;

    unsigned char id[37],reply[33],expected[32];
    if(fixed_bytes("/proc/sys/kernel/random/boot_id",id,sizeof id) ||
       fixed_bytes("/wifi.key",apt_key,32) || id[36]!='\n')return 0;
    memcpy(challenge,"BV2ROUTE",8);
    memcpy(challenge+8,id,36);
    if(getrandom(challenge+44,12,GRND_NONBLOCK)!=12)return 0;
    apt_w64(challenge+56,now_ms());
    unsigned char packet[96];
    memcpy(packet,challenge,64);
    apt_mac(challenge,64,packet+64);
    memcpy(challenge,"BV2ALLOW",8);
    apt_mac(challenge,64,expected);
    int s=witness_socket();
    struct pollfd p={s,POLLIN,0};
    if(s<0 || send(s,packet,sizeof packet,0)!=sizeof packet ||
       poll(&p,1,8000)!=1 || p.revents!=POLLIN || recv(s,reply,sizeof reply,0)!=32 ||
       memcmp(reply,expected,32) || close(s) || now_ms()>=90000)return 0;
    dprintf(2,"BV21 route accepted\n");
    return 1;
}

/* Single nonblocking report after confirmed disable and close. No ACK,
 * retry or wait on the return path. The guardian does not depend on it. */
static void shutdown_note(unsigned kicks)
{
    unsigned char packet[108];
    memcpy(packet,challenge,64);
    memcpy(packet,"BV2CLOSE",8);
    apt_w64(packet+64,now_ms());
    uint32_t count=htonl(kicks);
    memcpy(packet+72,&count,4);
    apt_mac(packet,76,packet+76);
    int s=witness_socket();
    if(s>=0){
        (void)send(s,packet,sizeof packet,MSG_NOSIGNAL);
        close(s);
    }
}
