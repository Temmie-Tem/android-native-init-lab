/* One RAM observer and one sealed installed-root owner. All local traffic uses
 * the admitted SOCK_SEQPACKET descriptor. Remote records are HMAC chained. */
#ifndef S22PLUS_M3_PROTO
#define S22PLUS_M3_PROTO
#define M3_COUNT 36U
#define M3_SAMPLE_BYTES (16U + 292U)
#define M3_EVENT_BODY 68U
#define M3_ACK_BODY 76U
#define M3_FINISH_BODY 40U
#define M3_FINAL_HEADER 228U
#define M3_FINAL_BODY (M3_FINAL_HEADER + M3_COUNT * M3_SAMPLE_BYTES + 104U)
#define M3_EVENT_KIND 51U
#define M3_ACK_KIND 52U
#define M3_FINISH_KIND 53U
#define M3_FINAL_KIND 54U
enum m3_local { M3_MEASURE='m', M3_BEGIN='b', M3_OFFER='o', M3_PROGRESS='p', M3_END='e' };
enum m3_status { M3_OK, M3_ADMISSION, M3_TIMING, M3_SENSOR, M3_WARM, M3_HOT,
                 M3_WORKER, M3_SSH, M3_PEER, M3_CLEANUP, M3_CAPACITY };

/* Pass only the read end of an anonymous FIFO. Closing the RAM observer's
 * sole writer revokes phase work for both the listener and the load child. */
static int m3_watch_send(int sock,int fd) {
    char token='v'; struct iovec io={&token,1};
    union {struct cmsghdr align;char buf[CMSG_SPACE(sizeof(int))];} c={0};
    struct msghdr msg={.msg_iov=&io,.msg_iovlen=1,.msg_control=c.buf,.msg_controllen=sizeof(c.buf)};
    struct cmsghdr *h=CMSG_FIRSTHDR(&msg);
    h->cmsg_level=SOL_SOCKET;h->cmsg_type=SCM_RIGHTS;h->cmsg_len=CMSG_LEN(sizeof(fd));
    memcpy(CMSG_DATA(h),&fd,sizeof(fd));return sendmsg(sock,&msg,MSG_NOSIGNAL|MSG_DONTWAIT)==1?0:EIO;
}
static int m3_watch_recv(int sock) {
    struct pollfd p={sock,POLLIN,0};if(poll(&p,1,1000)!=1)return -1;
    char token=0;struct iovec io={&token,1};
    union {struct cmsghdr align;char buf[CMSG_SPACE(sizeof(int))];} c={0};
    struct msghdr msg={.msg_iov=&io,.msg_iovlen=1,.msg_control=c.buf,.msg_controllen=sizeof(c.buf)};
    ssize_t n=recvmsg(sock,&msg,MSG_CMSG_CLOEXEC|MSG_DONTWAIT);struct cmsghdr *h=CMSG_FIRSTHDR(&msg);
    if(n!=1||token!='v'||msg.msg_flags&(MSG_CTRUNC|MSG_TRUNC)||!h||h->cmsg_level!=SOL_SOCKET||
       h->cmsg_type!=SCM_RIGHTS||h->cmsg_len!=CMSG_LEN(sizeof(int)))return -1;
    int fd;memcpy(&fd,CMSG_DATA(h),sizeof(fd));struct stat st;
    if(fstat(fd,&st)||!S_ISFIFO(st.st_mode)||((fcntl(fd,F_GETFL)&O_ACCMODE)!=O_RDONLY)) {close(fd);return -1;}
    return fd;
}
#endif
