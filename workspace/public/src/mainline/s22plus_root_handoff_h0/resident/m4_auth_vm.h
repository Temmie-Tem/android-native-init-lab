/* Integrated ARM64 virt fixture. No handset device names or controls. */
#include <arpa/inet.h>
#include <endian.h>
#include <net/if.h>
#include <signal.h>
#include <sys/socket.h>
#include <sys/un.h>

static void put32(unsigned char *p, uint32_t n) { n=htobe32(n); memcpy(p,&n,4); }
static void put64(unsigned char *p, uint64_t n) { n=htobe64(n); memcpy(p,&n,8); }
static uint64_t get64(const unsigned char *p) { uint64_t n; memcpy(&n,p,8); return be64toh(n); }
static uint64_t boot_ms(void)
{
    struct timespec t;
    require(!clock_gettime(CLOCK_BOOTTIME,&t),"boottime");
    return t.tv_sec*1000ULL+t.tv_nsec/1000000;
}
static void raw_digest(const void *data, size_t n, unsigned char out[32])
{
    struct s22plus_max77705_runtime_sha256 ctx;
    s22plus_max77705_runtime_sha256_init(&ctx);
    s22plus_max77705_runtime_sha256_update(&ctx,data,n);
    s22plus_max77705_runtime_sha256_final(&ctx,out);
}
static void media_id(int disk,const unsigned char *block,unsigned char out[32])
{
    unsigned char id[28];
    uint64_t size; int logical;
    require(!ioctl(disk,BLKGETSIZE64,&size) && !ioctl(disk,BLKSSZGET,&logical) && logical==4096,"virtio geometry");
    memcpy(id,block+1128,16); put64(id+16,size); put32(id+24,(uint32_t)logical);
    raw_digest(id,sizeof(id),out);
}
static void counters(int fd,uint64_t *writes,uint64_t *blocks)
{
    char buf[512]={0}; unsigned long long w,sectors;
    require(pread(fd,buf,sizeof(buf)-1,0)>0 &&
            sscanf(buf,"%*s%*s%*s%*s%llu%*s%llu",&w,&sectors)==2 && sectors%8==0,"virtio write counters");
    *writes=w; *blocks=sectors/8;
}
static int local_socket(const char *path,int listener)
{
    struct sockaddr_un addr={.sun_family=AF_UNIX};
    require(strlen(path)<sizeof(addr.sun_path),"private socket path");
    strcpy(addr.sun_path,path);
    int fd=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);
    require(fd>=0,"local socket");
    if(listener) require(!bind(fd,(struct sockaddr*)&addr,sizeof(addr)) && !listen(fd,1),"listen private");
    else require(!connect(fd,(struct sockaddr*)&addr,sizeof(addr)),"connect private");
    return fd;
}
static int start_tls(struct state *s)
{
    int net=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    struct ifreq nic={0}; strcpy(nic.ifr_name,"eth0");
    struct sockaddr_in ip={.sin_family=AF_INET,.sin_addr={.s_addr=inet_addr("10.0.2.15")}};
    memcpy(&nic.ifr_addr,&ip,sizeof(ip));
    require(net>=0 && !ioctl(net,SIOCSIFADDR,&nic),"virt network address");
    ip.sin_addr.s_addr=inet_addr("255.255.255.0"); memcpy(&nic.ifr_netmask,&ip,sizeof(ip));
    require(!ioctl(net,SIOCSIFNETMASK,&nic) && !ioctl(net,SIOCGIFFLAGS,&nic),"virt network mask");
    nic.ifr_flags|=IFF_UP; require(!ioctl(net,SIOCSIFFLAGS,&nic),"virt network up");
    ip.sin_addr.s_addr=inet_addr("10.0.2.15"); ip.sin_port=htons(47649);
    require(!bind(net,(struct sockaddr*)&ip,sizeof(ip)) && !listen(net,1),"virt network listen");
    int finish=local_socket("/control/finish",1), pair[2];
    require(!socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,pair),"control pair");
    dprintf(1,"M4 AUTH LISTEN\n");
    struct pollfd p={.fd=net,.events=POLLIN};
    require(poll(&p,1,30000)==1,"VM accept deadline");
    int usb=accept4(net,NULL,NULL,SOCK_CLOEXEC);
    require(usb>=0 && !close(net),"accept");
    pid_t pid=fork(); require(pid>=0,"TLS fork");
    if(!pid) {
        int a=fcntl(usb,F_DUPFD_CLOEXEC,12), b=fcntl(pair[1],F_DUPFD_CLOEXEC,12), c=fcntl(finish,F_DUPFD_CLOEXEC,12);
        require(a>=0 && b>=0 && c>=0 && dup2(a,3)==3 && dup2(b,4)==4 && dup2(c,5)==5 &&
                !close_range(6,~0U,0),"TLS descriptors");
        execl("/m4-control","m4-control",NULL); _exit(127);
    }
    s->tls_pid=pid;
    close(usb);close(finish);close(pair[1]);
    unsigned char route[832]; int fd=open("/vm-route",O_RDONLY|O_CLOEXEC);
    require(fd>=0,"retained VM route");transfer(fd,route,sizeof(route),0);close(fd);
    transfer(pair[0],route,sizeof(route),1);
    return pair[0];
}
static int auth_select(struct state *s,int disk,const unsigned char *block,const char *boot)
{
    int ctl=start_tls(s);
    unsigned char frame[8+64+36+167], digest[32];
    transfer(ctl,frame,sizeof(frame),0);
    const unsigned char *selection=frame+108;
    require(!memcmp(frame,"M4MEDIA1",8) && !memcmp(frame+72,boot,36) &&
            (selection[0]=='A' || selection[0]=='B'),"authenticated boot selection");
    media_id(disk,block,s->identity);
    raw_digest(block,4096,digest);
    require(!memcmp(selection+1,s->identity,32) && !memcmp(selection+33,digest,32),"selected disk");
    s->phase=selection[0]=='A'?'W':'R';memcpy(s->value,selection+65,102);
    require(strlen(s->value)==102,"selected value");
    return ctl;
}
static void auth_ready(int ctl,struct state *s,const unsigned char *block,int disk)
{
    unsigned char ready[84],grant[48]; uint64_t writes,blocks;
    int fd=open("/sys/class/block/vda/stat",O_RDONLY|O_CLOEXEC), ro=-1;
    require(fd>=0 && !ioctl(disk,BLKROGET,&ro) && ro==1,"protected media");
    counters(fd,&writes,&blocks);close(fd);require(!writes && !blocks,"pre-permit writes");
    if(s->phase=='W'){
        int claim=open("/dev/vda",O_RDONLY|O_EXCL|O_CLOEXEC);
        require(claim>=0 && !close(claim),"initial exclusive release");
    }
    struct timespec floor={.tv_sec=60};
    int rc;
    do { rc=clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&floor,NULL); } while(rc==EINTR);
    require(!rc,"VM witness floor");
    memcpy(ready,s->identity,32);raw_digest(block,4096,ready+32);
    put32(ready+64,s->phase=='W'?9080:9081);put32(ready+68,0);put32(ready+72,s->phase=='W'?31:15);
    uint64_t stamp=boot_ms();put64(ready+76,stamp);
    transfer(ctl,"M4READY1",8,1);transfer(ctl,ready,84,1);
    transfer(ctl,grant,s->phase=='W'?48:40,0);
    require(!memcmp(grant,s->phase=='W'?"M4WRITE1":"M4READ01",8),"private permit");
    if(s->phase=='W'){
        s->until=get64(grant+40);
        require(s->until==stamp+60000 && boot_ms()<s->until,"absolute write permit");
    }
    close(ctl);
}
struct service_result { pid_t pid; unsigned char digest[32]; };
static void auth_finish(int fd,const struct state *s,const struct service_result *service,
                        const unsigned char *block,uint64_t released,uint64_t writes,uint64_t blocks)
{
    unsigned char closed[120],action[40];
    unsigned char expected[32]; raw_digest(s->value,strlen(s->value),expected);
    require(!memcmp(expected,service->digest,32) && (s->phase!='W'|| released<s->until),"service/release binding");
    memcpy(closed,s->identity,32);raw_digest(block,4096,closed+32);memcpy(closed+64,service->digest,32);
    put32(closed+96,31);require(writes<=UINT32_MAX,"write count");put32(closed+100,writes);
    put64(closed+104,blocks);put64(closed+112,released);
    transfer(fd,"M4CLOSE1",8,1);transfer(fd,closed,sizeof(closed),1);
    /* The signed closure is durable on the host before its last command. A
     * dropped connection, including a partial acknowledgement, ends this VM. */
    size_t got=0;
    uint64_t end=boot_ms()+10000;
    while (got<sizeof(action)) {
        uint64_t now=boot_ms();
        struct pollfd p={.fd=fd,.events=POLLIN};
        if(now>=end || poll(&p,1,(int)(end-now))!=1 || !(p.revents&POLLIN)) break;
        ssize_t n=read(fd,action+got,sizeof(action)-got);
        if(n<=0) break;
        got+=(size_t)n;
    }
    if(got!=sizeof(action)) {
        dprintf(1,"M4 REFUSED incomplete authenticated end\n");
        reboot(RB_POWER_OFF);
        require(0,"VM safe stop");
    }
    require(!memcmp(action,s->phase=='W'?"M4REBOOT":"M4RETURN",8),"authorized end");
    close(fd);
    int status;
    require(waitpid(s->tls_pid,&status,0)==s->tls_pid && WIFEXITED(status) && !WEXITSTATUS(status),"TLS reaped");
}
