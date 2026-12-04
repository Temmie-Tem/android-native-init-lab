#ifndef S22PLUS_LONG_PROTO_H
#define S22PLUS_LONG_PROTO_H
#include "m2_proto.h"
#include <sys/timerfd.h>
#include <sys/poll.h>
#include <stdint.h>
#include "station_watch.h"
#undef M2_ADMIT_MS
#undef M2_DONE_MS
#undef M2_STOP_MS
#undef M2_FINAL_MS
#undef M2_RETURN_MS
#define M2_ADMIT_MS 148000U
#define M2_STOP_MS 775000U
#define M2_DONE_MS 778000U
#define M2_FINAL_MS 780000U
#define M2_RETURN_MS 795000U
#define LW_SLOTS 14U
#define LW_SETS 775U
#define LW_ROW 300U
#define LW_EVENT_BODY 80U
#define LW_ACK_BODY 76U
#define LW_FINAL_HEAD 128U
#define LW_FINAL_BODY (LW_FINAL_HEAD+LW_SLOTS*28U+WIFI_EVENTS_MAX*8U+LW_SETS*LW_ROW+104U)
enum lw_fault {LW_OK, LW_ADMISSION, LW_SENSOR, LW_THERMAL, LW_TIMING, LW_STATION, LW_SSH, LW_PEER, LW_CLEANUP};
enum lw_kind {LW_FD='v',LW_OFFER='o',LW_SLOT='j',LW_EVENTS='e',LW_SEAL='y'};

/* WLAN minute k. A USB control immediately follows WLAN 0, 5 and 10. */
static int lw_minute(unsigned slot){
    static const int minutes[LW_SLOTS]={0,0,1,2,3,4,5,5,6,7,8,9,10,10};
    return slot<LW_SLOTS?minutes[slot]:-1;
}
static int lw_usb(unsigned slot){return slot==1||slot==7||slot==13;}
static uint32_t lw_limit(unsigned slot,uint32_t first,uint32_t last){
    if(slot==0)return 150000;
    return lw_usb(slot)?last+10000:first+60000U*(uint32_t)lw_minute(slot)+8000;
}

/* Private local socket between authenticated RAM observer and sealed owner.
 * Neither side ever reads timerfd; readability is a broadcast expiry. */
static int lw_pass_timer(int sock,int fd){
    char byte='v';struct iovec io={&byte,1};
    union { struct cmsghdr align; unsigned char b[CMSG_SPACE(sizeof(int))]; } c={0};
    struct msghdr msg={.msg_iov=&io,.msg_iovlen=1,.msg_control=c.b,.msg_controllen=sizeof(c.b)};
    struct cmsghdr *h=CMSG_FIRSTHDR(&msg);h->cmsg_level=SOL_SOCKET;h->cmsg_type=SCM_RIGHTS;h->cmsg_len=CMSG_LEN(sizeof(fd));
    memcpy(CMSG_DATA(h),&fd,sizeof(fd));return sendmsg(sock,&msg,MSG_NOSIGNAL|MSG_DONTWAIT)==1?0:EIO;
}
static int lw_get_timer(int sock){
    struct pollfd poller={sock,POLLIN,0};if(poll(&poller,1,1500)!=1)return -1;
    char byte=0;struct iovec io={&byte,1};
    union { struct cmsghdr align; unsigned char b[CMSG_SPACE(sizeof(int))]; } c={0};
    struct msghdr msg={.msg_iov=&io,.msg_iovlen=1,.msg_control=c.b,.msg_controllen=sizeof(c.b)};
    ssize_t n=recvmsg(sock,&msg,MSG_CMSG_CLOEXEC|MSG_DONTWAIT);struct cmsghdr *h=CMSG_FIRSTHDR(&msg);
    if(n!=1||byte!='v'||msg.msg_flags&(MSG_TRUNC|MSG_CTRUNC)||!h||h->cmsg_level!=SOL_SOCKET||
       h->cmsg_type!=SCM_RIGHTS||h->cmsg_len!=CMSG_LEN(sizeof(int)))return -1;
    int fd;memcpy(&fd,CMSG_DATA(h),sizeof(fd));struct itimerspec state;
    if(timerfd_gettime(fd,&state)){close(fd);return -1;}
    return fd;
}
#endif
