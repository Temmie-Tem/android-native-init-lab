/* The admitted coordinator still has the station's private mount. No fork
 * (it holds the watchdog), no retry, no change to the guardian's clocks.
 * OK is a supplicant acknowledgement only. An AP may never see the frame. */
static int wifi_leave(void)
{
    int flag=open("/run/restart-leaving",O_CREAT|O_EXCL|O_WRONLY|O_CLOEXEC,0600);
    if (flag<0) return -errno;
    close(flag);
    struct sockaddr_un local={.sun_family=AF_UNIX};
    struct sockaddr_un peer={.sun_family=AF_UNIX,.sun_path="/run/wpa_supplicant/wlan0"};
    int s=socket(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    if (s<0) return -errno;
    int rc;
    if (bind(s,(struct sockaddr *)&local,sizeof local.sun_family) ||
        connect(s,(struct sockaddr *)&peer,sizeof peer) ||
        send(s,"DISCONNECT",10,MSG_NOSIGNAL)<0) rc=-errno;
    else {
        char ack[4];
        struct pollfd p={s,POLLIN,0};
        int n=poll(&p,1,150);
        if (n<0) rc=-errno;
        else if (!n) rc=-ETIMEDOUT;
        else rc=recv(s,ack,sizeof ack,0)==3 && !memcmp(ack,"OK\n",3) ? 0 : -EPROTO;
    }
    close(s);
    return rc;
}
