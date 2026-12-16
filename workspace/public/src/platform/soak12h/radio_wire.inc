/* HMAC is the already linked STA1 implementation with a per-boot subkey. */
static unsigned char boot[16];
static int ready;
static void sign_bytes(const void *data,size_t size,unsigned char *mac) { apt_mac(data,size,mac); }
static int unequal(const char *a,const char *b,size_t n)
{
    unsigned d=0;
    for (size_t j=0;j<n;j++) d|=(unsigned char)a[j]^(unsigned char)b[j];
    return d!=0;
}
static void check(int ok,const char *msg)
{
    if (!ok) { dprintf(2,"SOAK wire %s\n",msg); _exit(55); }
}
#include "endpoint.inc"

static void radio_wire(const char *address)
{
    unsigned char id[37], material[20]="SK02", key[32];
    check(!fixed_bytes("/wifi.key",apt_key,32) &&
          !fixed_bytes("/proc/sys/kernel/random/boot_id",id,sizeof id),"identity");
    id[36]=0;
    unsigned j=0;
    for (unsigned n=0;n<36;) {
        if (id[n]=='-') { n++;continue; }
        unsigned x;
        check(j<16 && sscanf((char *)id+n,"%2x",&x)==1,"boot");
        boot[j++]=x;n+=2;
    }
    check(j==16,"boot extent");
    memcpy(material+4,boot,16);
    apt_mac(material,sizeof material,key);
    memcpy(apt_key,key,32);
    struct pollfd polls[2]={{server("usb0",canary_device_ip),POLLIN,0},
                           {server("wlan0",address),POLLIN,0}};
    check(!drop(),"drop");
    dprintf(2,"SOAK wire ready\n");
    while (now_ms()<43349000) {
        int n=poll(polls,2,1000);
        if (n<0 && errno==EINTR) continue;
        check(n>=0,"poll");
        for (int k=0;k<2;k++) if (polls[k].revents&POLLIN) {
            int c=accept4(polls[k].fd,NULL,NULL,SOCK_CLOEXEC);
            if (c<0) continue;
            int op=respond(c,k);
            close(c);
            if (!op) continue;
            if (op=='A') ready=1;
            if (op=='H') life->lan=now_ms();
            if (op=='U') life->usb=now_ms();
            if ((op=='U' || op=='W') && life->head==SOAK_DURATION/30+1)
                life->done=1;
        }
    }
}
