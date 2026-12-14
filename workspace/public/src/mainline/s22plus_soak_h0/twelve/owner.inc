extern int soak_channel;
static int long_ready;
static int select_long_timer(void)
{
    if(long_ready || soak_channel<0 || now_ms()>=120000)return 0;
    char ack;
    struct pollfd p={soak_channel,POLLIN,0};
    int ok=send(soak_channel,"L",1,MSG_NOSIGNAL|MSG_DONTWAIT)==1 &&
        poll(&p,1,1200)==1 && (p.revents&POLLIN) &&
        recv(soak_channel,&ack,1,MSG_DONTWAIT|MSG_TRUNC)==1 && ack=='Y' &&
        now_ms()<120000;
    close(soak_channel);
    soak_channel=-1;
    long_ready=ok;
    return ok;
}

static int continued(int fd,unsigned step)
{
    unsigned char request[5]={1,step>>24,step>>16,step>>8,step}, reply[4];
    struct pollfd p={fd,POLLIN,0};
    return send(fd,request,sizeof request,MSG_NOSIGNAL|MSG_DONTWAIT)==sizeof request &&
        poll(&p,1,6000)==1 && p.revents==POLLIN &&
        recv(fd,reply,sizeof reply,MSG_DONTWAIT)==sizeof reply && !memcmp(request+1,reply,4);
}
