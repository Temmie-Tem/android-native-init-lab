/* Exercise the production ARM64 producer with modeled endpoints and children. */
#define _GNU_SOURCE
#define CANARY_DOWNLOAD_RAM
#define CANARY_H0_VM
#define G0Q_BASE_V1_VM_GATE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <signal.h>
#include <sys/wait.h>
#include <unistd.h>
#include "protocol.h"
#include "g0q_ufs_gate.h"

#define CANARY_PORT 47649
static uint8_t canary_key[32], canary_id[32], ml030_result_digest[32];
static const char canary_host_ip[]="10.52.50.1", canary_device_ip[]="10.52.50.2";
static const dev_t network_root_dev=1;
static uint64_t deadline=540000;
static int wifi_error, usb_error;
static const char *sample;
static int slots[2];
static int child_end; /* exit code, or -signal, for every modeled listener child */

static uint64_t now_ms(void) { return 71000; }

static int transfer(int fd, void *data, size_t size, int writing)
{
    (void)fd;
    if (!writing) return fread(data,1,size,stdin)==size ? 0 : EPIPE;
    return fwrite(data,1,size,stdout)==size ? 0 : EIO;
}

static int installed_wifi(struct in_addr *ip, struct in_addr *gw, struct in_addr *mask)
{
    inet_pton(AF_INET,"192.168.73.17",ip);
    inet_pton(AF_INET,"192.168.73.1",gw);
    inet_pton(AF_INET,"255.255.255.0",mask);
    return wifi_error;
}

static int installed_net_start(const char *program, const char *peer, char *result, size_t size,
                               int background, uint64_t until, pid_t *pid)
{
    if (strcmp(program,"/run/net/serve") || size<2 || !background || until!=505000 ||
        (peer && strcmp(peer,canary_host_ip))) abort();
    slots[!peer]++;
    if (peer && usb_error>0) return usb_error;  /* refused before fork */
    pid_t child=fork();
    if (child<0) return errno;
    if (!child) {
        if (peer && usb_error==-1) _exit(1);       /* serve fails before announcing R */
        if (peer && usb_error==-2) for (;;) pause(); /* serve never announces R */
        if (child_end<0) kill(getpid(),-child_end);
        _exit(child_end<0 ? 0 : child_end);
    }
    *pid=child;
    /* The production failure paths after fork: EOF without R (EIO), or the readiness timeout. */
    if (peer && usb_error==-1) { result[0]=0; return 0; }
    if (peer && usb_error==-2) { kill(child,SIGKILL); return ETIMEDOUT; }
    strcpy(result,"R");
    return 0;
}

static int fixture_endpoint(const char *ip, struct sockaddr *address, socklen_t *size)
{
    struct sockaddr_in *v4=(struct sockaddr_in *)address;
    if (*size!=sizeof(*v4)) abort();
    v4->sin_family=AF_INET;
    v4->sin_port=htons(CANARY_PORT);
    return inet_pton(AF_INET,ip,&v4->sin_addr)==1 ? 0 : -1;
}

static int fixture_peer(int fd, struct sockaddr *address, socklen_t *size)
{
    (void)fd;
    return fixture_endpoint(canary_host_ip,address,size);
}

static int fixture_local(int fd, struct sockaddr *address, socklen_t *size)
{
    (void)fd;
    return fixture_endpoint(canary_device_ip,address,size);
}

static int fixture_open(const char *path, int flags)
{
    if (strcmp(path,"/vm-final-gate")) abort();
    return open(sample,flags);
}

#define getpeername fixture_peer
#define getsockname fixture_local
#define open fixture_open
#include "base1_result.h"

int main(int argc, char **argv)
{
    if (argc==2 && !strcmp(argv[1],"format")) {
        unsigned int words[G0Q_GATE_SNAPSHOT_WORDS]={37,1,5,1,1,1,0,1};
        words[10]=1<<10; /* refused WRITE(10) */
        words[17]=0x0402; /* refused WRITE ATTRIBUTE */
        char buf[G0Q_GATE_FINAL_BYTES+1];
        return fwrite(buf,1,g0q_gate_final_line(buf,words,0),stdout)==G0Q_GATE_FINAL_BYTES ? 0 : 1;
    }
    if (argc==2 && !strcmp(argv[1],"clean")) {
        long value;
        while (scanf("%ld",&value)==1) printf("%d\n",base1_clean_close((int)value));
        return 0;
    }
    if (argc!=4 && argc!=5) return 1;
    if (argc==5) child_end=atoi(argv[4]);
    wifi_error=atoi(argv[1]);
    usb_error=atoi(argv[2]);
    sample=argv[3];
    uint8_t witness[168];
    if (fread(witness,1,sizeof(witness),stdin)!=sizeof(witness) ||
        fread(ml030_result_digest,1,32,stdin)!=32) return 1;
    memset(canary_key,'k',32);
    memset(canary_id,'i',32);
    int result=installed_base1_result(0,witness);
    if (slots[0]!=1 || slots[1]!=(wifi_error==0)) abort();
    if (result) return result;
    return fwrite(ml030_result_digest,1,32,stdout)==32 ? 0 : 1;
}
