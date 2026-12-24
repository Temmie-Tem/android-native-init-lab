/* ARM virt only. The sealed initramfs is the first archive, unmodified.
 * The kernel forces /init. Only this entry point is replaced. Never package this adapter. */
#include <limits.h>
#include "sealed_inputs.h"
#include "storage.inc"
#include "sealed_guard.inc"

static _Noreturn void park(int code){fail("park",code,0,__LINE__);}
static void s4_probe_start(uint64_t start){}
static void s4_probe_done(uint64_t start,uint64_t end,uint64_t previous)
{
    static int launched;
    if(!previous)dprintf(2,"BOOT_PROBE ok work=%llu\n",(unsigned long long)(end-start));
    if(!launched && life->epoch){
        launched=1;
        pid_t p=fork();
        OK(p>=0);
        if(!p){
            execl("/usr/bin/python3","python3","-IB","-c",VM_PC,VM_KEY,VM_RENEW,NULL);
            _exit(126);
        }
    }
}
#include "handoff.inc"

static void command(const char *line)
{
    pid_t p=fork();
    if(!p){
        execl("/network/busybox","busybox","sh","-ec",line,NULL);
        _exit(127);
    }
    successful(p);
}
static void isolate(const char *source,const char *target)
{
    mountfs(source,target,NULL,MS_BIND,NULL);
    mountfs(NULL,target,NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NODEV|MS_NOSUID|MS_NOEXEC,NULL);
}

static void vm_links(void)
{
    module("/veth.ko");
    module("/nft_limit.ko");
    module("/nf_nat.ko");module("/nft_chain_nat.ko");
    module("/nft_nat.ko");module("/nft_masq.ko");
    network=handle("/proc/self/ns/net",O_RDONLY);
    EQ(unshare(CLONE_NEWNET),0);
    peer_ns=handle("/proc/self/ns/net",O_RDONLY);
    EQ(setns(network,CLONE_NEWNET),0);
    veth_pair();
    configure("wlan0",HOME_IP);
    command(VM_RAM_LINKS);
    pid_t f=fork();
    OK(f>=0);
    if(!f){execl("/l1-filter","l1-filter",NULL);_exit(126);}
    successful(f);
    EQ(setns(peer_ns,CLONE_NEWNET),0);
    configure("peer0",MIRROR_IP);
    configure("peer0:g",GW_IP);
    command(VM_PEER_LINKS);
    pid_t peer=fork();
    OK(peer>=0);
    if(!peer){
        EQ(chroot("/debian"),0);EQ(chdir("/"),0);
        execl("/usr/bin/python3","python3","-IB","-c",VM_NTP,VM_NTP_ARGS,NULL);
        _exit(126);
    }
    EQ(setns(network,CLONE_NEWNET),0);
}
static int guest_login(void)
{
    pid_t login=fork();
    OK(login>=0);
    if(!login){
        alarm(50);
        EQ(setns(peer_ns,CLONE_NEWNET),0);
        EQ(unshare(CLONE_NEWNS),0);
        mountfs(NULL,"/",NULL,MS_PRIVATE|MS_REC,NULL);
        mountfs("/dev","/debian/dev",NULL,MS_BIND|MS_REC,NULL);
        mountfs("/proc","/debian/proc",NULL,MS_BIND,NULL);
        mountfs("/vm","/debian/run",NULL,MS_BIND,NULL);
        EQ(chroot("/debian"),0);EQ(chdir("/"),0);
        execl("/usr/bin/ssh","ssh","-tt","-p","2222","-F","/dev/null","-oHostKeyAlias=lab",
              "-oStrictHostKeyChecking=yes","-oUserKnownHostsFile=/run/known","-oBatchMode=yes",
              "-oConnectTimeout=3","-i","/run/client","lab@" DISK_NAME,
              "test $(id -u) = 1000 && test $(sudo -n id -u) = 0 && "
              "test $(cat /proc/1/comm) = systemd && sudo -n systemctl is-active --quiet ssh && "
              "sudo -n systemctl is-active --quiet s7-start && echo BOOT_LOGIN && /bin/bash -lc 'test -t 0 && test -t 1'" VM_LOGIN,NULL);
        _exit(127);
    }
    int st;
    return waitpid(login,&st,0)==login && !st;
}

static void witness(void)
{
    life->last_cpu=life->last_ping=life->gauge_end=life->usb=life->lan=ms();
    life->battery=life->peak=30000;
    life->permitted=life->armed=1;
}

static void coordinator(int fd)
{
    while(!life->stopped && ms()<103000 && (!life->health || ms()<60000))usleep(20000);
    if(life->stopped)_exit(97);
    OK(fresh(life->health,ms(),5000));
    EQ(send(fd,"L",1,MSG_NOSIGNAL),1);
    char op;
    EQ(read(fd,&op,1),1);EQ(op,'Y');close(fd);
    dprintf(2,"BOOT_TIME utc=%d\n",life->slot_utc);
    life->epoch=now_ms();
    dprintf(2,"BOOT_PROMOTED epoch=%llu\n",(unsigned long long)life->epoch);
    pid_t p=fork();
    OK(p>=0);
    if(!p)s2_worker(getppid());
    int st,ok=0;
    uint64_t next=0;
    for(;;){
        pid_t r=waitpid(p,&st,WNOHANG);
        if(r==p)break;
        EQ(r,0);
        if(!ok && life->slot_state==1 && ms()>=next && !access(S7_RAM "view/allow",F_OK)){
            ok=guest_login();
            if(ok)dprintf(2,"BOOT_INNER systemd ssh sudo budget\n");
            next=ms()+7000;
        }
        usleep(100000);
    }
    char line[640];
    get(S7_RAM "view/status",line,sizeof line);
    dprintf(2,"BOOT_RELEASE st=%d state=%d %s",st,life->slot_state,line);
    OK(!st && ok && life->slot_state==2 && strstr(line,"last_stop=timer") &&
       !access(S7_RAM "closed",F_OK) && access(S7_RAM "view/allow",F_OK));
    life->done=1;
    _exit(0);
}
static _Noreturn void vm_guard(int fd,int ready)
{
    EQ(unshare(CLONE_NEWNS),0);
    mountfs(NULL,"/",NULL,MS_PRIVATE|MS_REC,NULL);
    struct ram_owner owner={0};
    OK(ram_open(&owner));
    EQ(write(ready,"Y",1),1);close(ready);
    int active=0,watch=-1;
    while(ms()<2020000 && !life->stopped){
        witness();
        if(life->done && (SHORT_BOOT || ms()>=life->epoch+SLOT_SECONDS*1000ULL))break;
        if(active){
            struct pollfd check={watch,POLLIN,0};
            if(!fresh(life->health,ms(),5000) || (!life->done && poll(&check,1,0)))break;
            usleep(50000);
            continue;
        }
        if(ms()>105000)break;
        struct pollfd poller={fd,POLLIN,0};
        if(poll(&poller,1,50)<=0 || life->stopped)continue;
        if(!owner.child){OK(ram_name(&owner,fd));continue;}
        struct ram_witness sample=sample_life();
        OK(fresh(life->health,ms(),5000));
        OK(ram_promote(&owner,fd,&sample));
        EQ(owner.alarms.phase,SWITCHED);
        watch=syscall(SYS_pidfd_open,owner.child,0);OK(watch>=0);
        active=1;
        EQ(send(fd,"Y",1,MSG_NOSIGNAL),1);
        close(fd);
    }
    int clean=request_disk_stop(ms()+5000) && active && life->done && !life->stopped && life->slot_state==2 &&
        fresh(life->health,ms(),5000) && owner.alarms.phase==SWITCHED;
    dprintf(2,"BOOT_END clean=%d promoted=%d stopped=%d elapsed=%llu\n",
            clean,active,life->stopped,(unsigned long long)(ms()-life->epoch));
    reboot(RB_POWER_OFF);
    _exit(1);
}
int main(void)
{
    EQ(getpid(),1);
    umask(022);
    mountfs("devtmpfs","/dev","devtmpfs",0,NULL);
    mountfs("proc","/proc","proc",0,NULL);
    mountfs("sysfs","/sys","sysfs",0,NULL);
    dir("/dev/pts");
    mountfs("devpts","/dev/pts","devpts",0,"ptmxmode=0666,mode=0620");
    EQ(chmod("/dev/ptmx",0666),0);
    int log=handle("/dev/ttyAMA0",O_RDWR);
    for(int i=0;i<3;i++)EQ(dup2(log,i),i);
    EQ(close(log),0);
    dprintf(2,"BOOT_RAM pid1\n");
    char bootid[48];get("/proc/sys/kernel/random/boot_id",bootid,sizeof bootid);dprintf(2,"VM id=%s",bootid);
    life=mmap(NULL,sizeof *life,PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANONYMOUS,-1,0);
    OK(life!=MAP_FAILED);
    /* No radio, peer credential or production disk identity in the test. */
    /* The handoff non-recursively binds /debian. Populate the VM-only
     * enrollment credential in unpacked memory, never on the host. */
    int a=handle("/vm/enroll",O_RDONLY);
    int b=handle("/debian/etc/ssh/enroll",O_WRONLY|O_TRUNC);
    unsigned char seed[32];
    EQ(read(a,seed,32),32);EQ(write(b,seed,32),32);close(a);close(b);
    isolate("/vm/enroll","/wifi.key");
    isolate("/vm/enroll","/slot.key");
    isolate("/vm/host","/s7/host");
    isolate("/vm/public","/operator.seed");
    if (!access("/vm/sample.deb",F_OK)) {
        command("/network/busybox cp /vm/sample.deb /debian/slot/view/model.deb");
        EQ(chmod("/debian/slot/view/model.deb",0444),0);
    }
    vm_links();
    int pair[2],ready[2],one=1;
    EQ(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair),0);
    EQ(setsockopt(pair[0],SOL_SOCKET,SO_PASSCRED,&one,sizeof one),0);
    EQ(pipe2(ready,O_CLOEXEC),0);
    pid_t owner=fork();
    OK(owner>=0);
    if(!owner){close(ready[0]);close(pair[1]);vm_guard(pair[0],ready[1]);}
    close(pair[0]);close(ready[1]);
    char ch;
    EQ(read(ready[0],&ch,1),1);close(ready[0]);
    EQ(pipe2(ready,O_CLOEXEC),0);
    pid_t child=fork();
    OK(child>=0);
    if(!child){
        EQ(unshare(CLONE_NEWNS),0);
        mountfs(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL);
        close(ready[0]);EQ(write(ready[1],&ch,1),1);close(ready[1]);
        coordinator(pair[1]);
        _exit(1);
    }
    close(ready[1]);EQ(read(ready[0],&ch,1),1);close(ready[0]);
    struct ram_ready msg={'R',child};
    EQ(send(pair[1],&msg,sizeof msg,MSG_NOSIGNAL),sizeof msg);
    close(pair[1]);
    enter_debian();
}
