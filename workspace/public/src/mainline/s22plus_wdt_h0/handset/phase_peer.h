/* Fixed trial request and reply authentication. Caller supplies only derived stage facts. */
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <net/if.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/random.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>
#include "peer_constants.h"

struct apt_peer { uint8_t boot[16], task[32], token[32], initial[32], tree[32]; char phase; };
static void apt_w32(uint8_t *p,uint32_t n){ n=htonl(n); memcpy(p,&n,sizeof(n)); }
static void apt_w64(uint8_t *p,uint64_t n){ n=htobe64(n); memcpy(p,&n,sizeof(n)); }
static uint64_t apt_r64(const uint8_t *p){uint64_t n;memcpy(&n,p,sizeof(n));return be64toh(n);}
static void apt_sha(const void *p,size_t n,uint8_t out[32]){
    struct s22plus_max77705_runtime_sha256 h;
    s22plus_max77705_runtime_sha256_init(&h);s22plus_max77705_runtime_sha256_update(&h,p,n);s22plus_max77705_runtime_sha256_final(&h,out);
}
static void apt_mac(const void *p,size_t n,uint8_t out[32]){
    struct s22plus_max77705_runtime_sha256 h;uint8_t inner[32],pad[64];
    for (size_t i=0;i<64;i++)pad[i]=(i<sizeof(apt_key)?apt_key[i]:0)^0x36;
    s22plus_max77705_runtime_sha256_init(&h);s22plus_max77705_runtime_sha256_update(&h,pad,64);
    s22plus_max77705_runtime_sha256_update(&h,p,n);s22plus_max77705_runtime_sha256_final(&h,inner);
    for (size_t i=0;i<64;i++)pad[i]^=0x36^0x5c;
    s22plus_max77705_runtime_sha256_init(&h);s22plus_max77705_runtime_sha256_update(&h,pad,64);
    s22plus_max77705_runtime_sha256_update(&h,inner,32);s22plus_max77705_runtime_sha256_final(&h,out);
}
static int apt_call_observed(struct apt_peer *p,uint8_t verb,const uint8_t *data,size_t n,uint8_t *reply,size_t expected,unsigned seconds,int *ack_timeout){
    if(ack_timeout)*ack_timeout=0;
    int one_way=(reply==NULL);
    uint8_t frame[1024]={0},answer[1025],ctx[32],mac[32];struct sockaddr_in dest={.sin_family=AF_INET,.sin_port=htons(APT_CONTROL_PORT)};
    if(n>900 || expected>900 || (one_way ? (verb!=5 || n!=46 || data[0]!=4 || expected || seconds) : (!seconds || seconds>75)) || inet_pton(AF_INET,APT_HOST_IP,&dest.sin_addr)!=1)return EINVAL;
    int fd=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC|(one_way?SOCK_NONBLOCK:0),0);if(fd<0)return errno;
    int err=0,one=1;struct timeval wait={.tv_sec=seconds};
    if(setsockopt(fd,SOL_SOCKET,SO_BINDTODEVICE,APT_NET_IF,sizeof(APT_NET_IF)) || setsockopt(fd,SOL_SOCKET,SO_DONTROUTE,&one,sizeof(one)) ||
       (!one_way && setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&wait,sizeof(wait))) || connect(fd,(struct sockaddr *)&dest,sizeof(dest))){err=errno;goto done;}
    memcpy(frame,"S22APTQ1",8);frame[8]=verb;memcpy(frame+9,p->boot,16);
    if(getrandom(frame+25,32,one_way?GRND_NONBLOCK:0)!=32){err=EIO;goto done;}
    memcpy(frame+57,p->task,32);frame[89]=n>>8;frame[90]=n&255;memcpy(frame+91,data,n);apt_mac(frame,91+n,frame+91+n);
    if(send(fd,frame,123+n,MSG_NOSIGNAL)!=(ssize_t)(123+n)){err=EIO;goto done;}
    if(one_way)goto done;
    ssize_t received=recv(fd,answer,sizeof(answer),0);
    if(received<0 && ack_timeout && (errno==EAGAIN || errno==EWOULDBLOCK))*ack_timeout=1;
    if(received!=(ssize_t)(72+expected)){err=received<0?errno:EPROTO;goto done;}
    apt_sha(frame,123+n,ctx);apt_mac(answer,40+expected,mac);unsigned int diff=0;
    for(size_t i=0;i<32;i++)diff|=mac[i]^answer[40+expected+i];
    if(diff || memcmp(answer,"S22APTP1",8) || memcmp(answer+8,ctx,32)){err=EPERM;goto done;}
    memcpy(reply,answer+40,expected);
done:close(fd);return err;
}

static int apt_call(struct apt_peer *p,uint8_t verb,const uint8_t *data,size_t n,uint8_t *reply,size_t expected,unsigned seconds){
    return apt_call_observed(p,verb,data,n,reply,expected,seconds,NULL);
}
