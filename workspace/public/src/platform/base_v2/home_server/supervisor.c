/* Shared container launcher. Only the VM fixture can be PID 1. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <dirent.h>
#include <fcntl.h>
#include <linux/fs.h>
#include <linux/openat2.h>
#include <sys/resource.h>
#include <linux/watchdog.h>
#include <linux/rtnetlink.h>
#include <linux/veth.h>
#include <linux/capability.h>
#include <net/if.h>
#include <sys/mount.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <sys/mman.h>
#include <sched.h>
#include <grp.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdint.h>
#include <pty.h>
#include <poll.h>
#include <time.h>
#include <unistd.h>
#include "model.h"


#define CG "/sys/fs/cgroup"
/* A fresh subtree per manager. Never put processes back into a killed
 * hierarchy. Keep both outside the RAM guardian's subtree. */
static unsigned generation;
#define JOB(file) (generation?CG "/second" file:CG "/first" file)
#include "layout.h"
#define ROOT S7_CROOT
#define PART "/dev/sda41"
static uint64_t ms(void){
    struct timespec t;clock_gettime(CLOCK_BOOTTIME,&t);
    return (uint64_t)t.tv_sec*1000+t.tv_nsec/1000000;
}
static _Noreturn void fail(const char *name,long long value,long long want,int line){
    dprintf(2,"REFUSE %s line=%d measured=%lld limit=%lld errno=%d\n",name,line,value,want,errno);
#ifndef S7_MANAGER
    if(getpid()==1)reboot(RB_POWER_OFF);
#endif
    _exit(91);
}
#define OK(x) do{if(!(x))fail(#x,0,1,__LINE__);}while(0)
#define EQ(x,y) do{long long a_=(x),b_=(y);if(a_!=b_)fail(#x,a_,b_,__LINE__);}while(0)
#define assert(x) OK(x)
#include "links.inc"
#include "restrict.h"

static int handle(const char *path,int flags){
    int fd=open(path,flags|O_CLOEXEC,0600);
    if(fd<0)fail(path,errno,0,__LINE__);
    return fd;
}
static void put(const char *path,const char *fmt,...){
    char data[512];
    va_list ap;va_start(ap,fmt);
    int n=vsnprintf(data,sizeof data,fmt,ap);va_end(ap);
    OK(n>0 && n<sizeof data);
    int fd=handle(path,O_WRONLY);
    if(write(fd,data,n)!=n)fail(path,errno,0,__LINE__);
    EQ(close(fd),0);
}
static void get(const char *path,char *buf,size_t cap){
    int fd=handle(path,O_RDONLY);
    ssize_t n=read(fd,buf,cap-1);OK(n>=0);buf[n]=0;close(fd);
}
static void module(const char *file){
    int fd=handle(file,O_RDONLY);
    if(syscall(SYS_finit_module,fd,"",0))fail(file,errno,0,__LINE__);
    close(fd);
}
static void dir(const char *path){
    if(mkdir(path,0755) && errno!=EEXIST)fail(path,errno,0,__LINE__);
}
static void mountfs(const char *src,const char *to,const char *fs,unsigned long flags,const char *data){
    if(mount(src,to,fs,flags,data))fail(to,errno,0,__LINE__);
}
static void successful(pid_t p){
    int st;
    OK(p>0);
    EQ(waitpid(p,&st,0),p);EQ(st,0);
}
static void shell(const char *command){
    pid_t pid=fork();
    if(!pid){execl("/bin/sh","sh","-ec",command,NULL);_exit(127);}
    successful(pid);
}

static int network,userns;
#ifndef S7_MANAGER
static void dns(void){
    int s=socket(AF_INET,SOCK_DGRAM,0);
    struct sockaddr_in a={.sin_family=AF_INET,.sin_port=htons(53),.sin_addr.s_addr=htonl(MIRROR_IP)};
    EQ(bind(s,(void*)&a,sizeof a),0);
    for(;;){
        unsigned char msg[512]={0};
        socklen_t len=sizeof a;
        ssize_t n=recvfrom(s,msg,480,0,(void*)&a,&len);
        static const unsigned char label[]="\6mirror\4test";
        size_t size=12+sizeof label+4;
        if(n<(ssize_t)size || memcmp(msg+12,label,sizeof label))continue;
        msg[2]=0x81;msg[3]=0x80;msg[11]=0;
        if(msg[size-3]==1){
            msg[7]=1;
            unsigned char rr[]={192,12,0,1,0,1,0,0,0,60,0,4};
            memcpy(msg+size,rr,sizeof rr);size+=sizeof rr;
            uint32_t ip=htonl(PUBLIC_IP);memcpy(msg+size,&ip,4);size+=4;
            dprintf(2,"VM_DNS A reply\n");
        }
        sendto(s,msg,size,0,(void*)&a,len);
    }
}
static int home_ns;
static char mode[32];
/* Only the emulated PCI watchdog is opened. The phone manager does
 * not even compile this path. Freeze the modelled transaction during
 * expiry so an unusually fast unpack cannot hide an interruption. */
static _Noreturn void model_cut(void)
{
    put(JOB("/cgroup.freeze"),"1");
    module("/test-watchdog");
    int watchdog=handle("/dev/watchdog0",O_WRONLY);
    struct watchdog_info info;
    EQ(ioctl(watchdog,WDIOC_GETSUPPORT,&info),0);
    int seconds=2;
    EQ(ioctl(watchdog,WDIOC_SETTIMEOUT,&seconds),0);
    EQ(ioctl(watchdog,WDIOC_KEEPALIVE,0),0);
    dprintf(2,"VM_EXPIRY armed_s=%d\n",seconds);
    for(;;)pause();
}
static void link_setup(void){
    module("/llc");module("/stp");module("/bridge");module("/veth");
    module("/nft_limit.ko");module("/nf_nat.ko");module("/nft_chain_nat.ko");
    module("/nft_nat.ko");module("/nft_masq.ko");
    shell("/l1-filter");
    network=handle("/proc/self/ns/net",O_RDONLY);
    if(strcmp(mode,"station")){
        EQ(unshare(CLONE_NEWNET),0);
        peer_ns=handle("/proc/self/ns/net",O_RDONLY);
        EQ(setns(network,CLONE_NEWNET),0);
        veth_pair();
        shell("ip link set wlan0 name s7net");
        configure("s7net",RAM_IP);
        EQ(setns(peer_ns,CLONE_NEWNET),0);
        configure("peer0",DISK_IP);
        shell("ip link set lo up; ip route add default via " DISK_ROUTER " dev peer0");
        EQ(setns(network,CLONE_NEWNET),0);
    }
    EQ(unshare(CLONE_NEWNET),0);
    home_ns=handle("/proc/self/ns/net",O_RDONLY);
    EQ(setns(network,CLONE_NEWNET),0);
    int saved=peer_ns;
    peer_ns=home_ns;
    veth_pair();
    peer_ns=saved;
    configure("wlan0",HOME_IP);
    put("/proc/sys/net/ipv4/ip_forward","1");
    EQ(setns(home_ns,CLONE_NEWNET),0);
    shell("brctl addbr br0; brctl addif br0 peer0; ip link set peer0 up; ip link set lo up");
    configure("br0",MIRROR_IP);
    shell("ip addr add " PUBLIC_NAME "/32 dev lo");
    pid_t p=fork();OK(p>=0);
    if(!p)dns();
    if (!access("/peer-setup",F_OK)) {
        pid_t peer=fork();
        OK(peer>=0);
        if(!peer){execl("/bin/sh","sh","/peer-setup",NULL);_exit(120);}
    }
    p=fork();OK(p>=0);
    if(!p && !strcmp(mode,"station")){
        EQ(chdir("/mirror"),0);
        execl("/openssl","openssl","s_server","-quiet","-accept","443","-cert","/tls-cert",
              "-key","/tls-key","-HTTP","-http_server_binmode",NULL);
        _exit(126);
    }
    if(!p){execl("/bin/busybox","busybox","httpd","-f","-h","/mirror",NULL);_exit(126);}
    EQ(setns(network,CLONE_NEWNET),0);
    shell("ip route replace default via " PEER_NAME " dev wlan0");
    /* A real listening RAM endpoint so a connect refusal proves filtering. */
    int rescue=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    struct sockaddr_in listener={.sin_family=AF_INET,.sin_port=htons(2223)};
    EQ(bind(rescue,(void*)&listener,sizeof listener),0);
    EQ(listen(rescue,2),0);
    dprintf(2,"RESCUE_LISTENING\n");
    dprintf(2,"BRIDGE_READY\n");
}
#endif
static void namespaces(void){
    int ready[2];EQ(pipe(ready),0);
    pid_t p=fork();OK(p>=0);
    if(!p){
        close(ready[0]);EQ(unshare(CLONE_NEWUSER),0);
        EQ(write(ready[1],"R",1),1);pause();_exit(1);
    }
    char path[96],b;
    close(ready[1]);EQ(read(ready[0],&b,1),1);close(ready[0]);
    snprintf(path,sizeof path,"/proc/%d/uid_map",p);put(path,"0 %d %d",MAP_BASE,IDS);
    snprintf(path,sizeof path,"/proc/%d/gid_map",p);put(path,"0 %d %d",MAP_BASE,IDS);
    snprintf(path,sizeof path,"/proc/%d/ns/user",p);
    userns=handle(path,O_RDONLY);
    kill(p,SIGKILL);waitpid(p,NULL,0);
    mountfs("cgroup2",CG,"cgroup2",MS_NODEV|MS_NOEXEC|MS_NOSUID,NULL);
#ifdef S7_MANAGER
    /* RAM systemd already runs. Do not change its cgroup membership. */
    put(CG "/cgroup.subtree_control","+memory +pids +cpuset +cpu");
#else
    dir(CG "/ram");
    put(CG "/ram/cgroup.procs","0");
    put(CG "/cgroup.subtree_control","+memory +pids +cpuset +cpu");
    put(CG "/ram/cpuset.cpus","0");
#endif
}
static void delegate(void){
    EQ(mkdir(JOB(""),0755),0);
    put(JOB("/memory.max"),"%u",DISK_MIB*1024*1024);
    put(JOB("/memory.oom.group"),"1");
    if(!access(JOB("/memory.swap.max"),F_OK))put(JOB("/memory.swap.max"),"0");
    put(JOB("/cpu.max"),"85000 100000");
    put(JOB("/pids.max"),"%d",TASKS);
    /* Keep CPU 0 available for the RAM supervisor in the two-CPU
     * model and use the same permitted little CPU on the g0q. */
    put(JOB("/cpuset.cpus"),"1");
    EQ(chown(JOB(""),MAP_BASE,MAP_BASE),0);
    EQ(chown(JOB("/cgroup.procs"),MAP_BASE,MAP_BASE),0);
    EQ(chown(JOB("/cgroup.threads"),MAP_BASE,MAP_BASE),0);
    EQ(chown(JOB("/cgroup.subtree_control"),MAP_BASE,MAP_BASE),0);
}

static void device(const char *src,const char *dest){
    int fd=handle(dest,O_WRONLY|O_CREAT|O_EXCL);close(fd);
    mountfs(src,dest,NULL,MS_BIND,NULL);
}
static void tmp(const char *dir,const char *data){
    mountfs("tmpfs",dir,"tmpfs",MS_NOSUID|MS_NODEV,data);
    EQ(chown(dir,MAP_BASE,MAP_BASE),0);
}
#include <linux/magic.h>
#include <linux/mount.h>
/* Trusted launcher only. Query the actual parent from the kernel before
 * dropping initial-namespace authority. No directory traversal or mount IDs
 * from a different namespace. Verify both the path and the held descriptor. */
static void mount_record(uint64_t id,struct statmount *out){
    struct mnt_id_req req={.size=MNT_ID_REQ_SIZE_VER0,.mnt_id=id,
        .param=STATMOUNT_SB_BASIC|STATMOUNT_MNT_BASIC};
    EQ(syscall(SYS_statmount,&req,out,sizeof *out,0),0);
    EQ(out->mask&req.param,req.param);
    EQ(out->mnt_id,id);
}
static void check_root_parent(int pinned){
    struct statx path,fd;
    EQ(statx(AT_FDCWD,"/",0,STATX_MNT_ID_UNIQUE,&path),0);
    EQ(statx(pinned,"",AT_EMPTY_PATH,STATX_MNT_ID_UNIQUE,&fd),0);
    EQ(path.stx_mask&fd.stx_mask&STATX_MNT_ID_UNIQUE,STATX_MNT_ID_UNIQUE);
    EQ(path.stx_mnt_id,fd.stx_mnt_id);
    struct statmount root,parent;
    mount_record(path.stx_mnt_id,&root);
    EQ(root.sb_magic,EXT4_SUPER_MAGIC);
    mount_record(root.mnt_parent_id,&parent);
    EQ(parent.sb_magic,NULL_FS_MAGIC);
    EQ(parent.mnt_parent_id,parent.mnt_id);
    dprintf(2,"DISK_ROOT parent=nullfs pinned=1\n");
}
static void child_init(int slave,const char *phase){
    dprintf(2,"CHILD pid=%d uid=%d slave=%d\n",getpid(),getuid(),slave);
    EQ(getpid(),1);
    mountfs("proc","proc","proc",MS_NOSUID|MS_NODEV|MS_NOEXEC,NULL);
    const char *mask[]={"proc/sys","proc/sysrq-trigger","proc/irq","proc/bus"};
    for(unsigned i=0;i<sizeof mask/sizeof mask[0];i++){
        if(access(mask[i],F_OK))continue;
        mountfs(mask[i],mask[i],NULL,MS_BIND,NULL);
        mountfs(NULL,mask[i],NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NOEXEC|MS_NOSUID|MS_NODEV,NULL);
    }
    const char *sensitive[]={"proc/kcore","proc/kallsyms","proc/kmsg","proc/keys",
                             "proc/sched_debug","proc/timer_list"};
    for(unsigned i=0;i<sizeof sensitive/sizeof *sensitive;i++){
        struct stat st;
        if(lstat(sensitive[i],&st) && errno==ENOENT)continue;
        mountfs("/dev/null",sensitive[i],NULL,MS_BIND,NULL);
        mountfs(NULL,sensitive[i],NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NOEXEC|MS_NOSUID,NULL);
    }
    mountfs("cgroup2","sys/fs/cgroup","cgroup2",MS_NODEV|MS_NOSUID|MS_NOEXEC,NULL);
    EQ(setsid(),1);
    for(int i=0;i<3;i++)EQ(dup2(slave,i),i);
#ifdef S7_MANAGER
    /* The small A image has no Python. Export only the immutable
     * interpreter and library, never the RAM root or station config. */
    dir("run/py");dir("run/py/bin");dir("run/py/lib");dir("run/py/lib/python3.13");
    const char *from[]={"/debian/usr/bin/python3","/debian/usr/lib/python3.13",
                        "/debian/usr/lib/aarch64-linux-gnu/libexpat.so.1"};
    const char *to[]={"run/py/bin/python3","run/py/lib/python3.13","run/py/lib/libexpat.so.1"};
    for(int i=0;i<3;i++){
        if(i!=1)close(handle(to[i],O_WRONLY|O_CREAT|O_EXCL));
        mountfs(from[i],to[i],NULL,MS_BIND,NULL);
        mountfs(NULL,to[i],NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NODEV|MS_NOSUID,NULL);
    }
    /* Resolve the mountpoint under the inactive root without following
     * any directory or leaf link from a previous session. */
    struct open_how how={.flags=O_PATH|O_CLOEXEC,.resolve=RESOLVE_BENEATH|RESOLVE_NO_SYMLINKS|RESOLVE_NO_XDEV};
    int target=syscall(SYS_openat2,AT_FDCWD,"etc/ssh/sshd_config",&how,sizeof how);
    struct stat config;
    OK(target>=0 && !fstat(target,&config) && S_ISREG(config.st_mode));
    char path[64];
    snprintf(path,sizeof path,"/proc/self/fd/%d",target);
    mountfs("/s7/config",path,NULL,MS_BIND,NULL);
    /* The original fd points underneath the bind. Use the checked,
     * quiescent path for the read-only remount. */
    mountfs(NULL,"etc/ssh/sshd_config",NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NODEV|MS_NOSUID|MS_NOEXEC,NULL);
    EQ(close(target),0);
    dir("run/server7");
    mountfs("/debian/slot/view","run/server7",NULL,MS_BIND,NULL);
    mountfs(NULL,"run/server7",NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NODEV|MS_NOEXEC|MS_NOSUID,NULL);
    char key[8192];
    int in=handle("/s7/host",O_RDONLY);
    ssize_t n=read(in,key,sizeof key);
    OK(n>0 && n<sizeof key);
    close(in);
    int out=handle("run/s7-host",O_WRONLY|O_CREAT|O_EXCL);
    EQ(write(out,key,n),n);
    EQ(fchown(out,MAP_BASE,MAP_BASE),0);
    EQ(close(out),0);
    explicit_bzero(key,sizeof key);
#else
    close(handle("run/scenario",O_WRONLY|O_CREAT));
    put("run/scenario","%s\n",phase);
    EQ(chmod("run/scenario",0444),0);
#endif
    dprintf(2,"PTY_WORKS\n");
    int pinned=handle(".",O_PATH|O_DIRECTORY);
    /* The receiver must occupy the previous RAM mount's place. */
    EQ(syscall(SYS_pivot_root,".","."),0);
    EQ(umount2(".",MNT_DETACH),0);
    EQ(chdir("/"),0);
    check_root_parent(pinned);
    EQ(close(pinned),0);
    struct rlimit files={1024,4096};
    EQ(setrlimit(RLIMIT_NOFILE,&files),0);
    EQ(setgroups(0,NULL),0);
    EQ(setns(userns,CLONE_NEWUSER),0);
    EQ(setresgid(0,0,0),0);EQ(setresuid(0,0,0),0);
    EQ(unshare(CLONE_NEWNS),0);
    for(int i=0;i<=CAP_LAST_CAP;i++){
        if(i==CAP_CHOWN || i==CAP_DAC_OVERRIDE || i==CAP_FOWNER || i==CAP_FSETID ||
           i==CAP_SETGID || i==CAP_SETUID || i==CAP_SETPCAP ||
           /* OpenSSH privilege separation enters its empty chroot before auth. */
           i==CAP_SYS_CHROOT || i==CAP_KILL || i==CAP_NET_BIND_SERVICE || i==CAP_SYS_ADMIN ||
           i==CAP_SYS_BOOT || i==CAP_SETFCAP || i==CAP_AUDIT_WRITE || i==CAP_SYS_RESOURCE)continue;
        EQ(prctl(PR_CAPBSET_DROP,i,0,0,0),0);
    }
    EQ(close_range(3,~0U,0),0);
    restrict_root();
    clearenv();setenv("container","lab",1);setenv("PATH","/usr/sbin:/usr/bin:/sbin:/bin",1);
    setenv("LANG","C",1);setenv("SYSTEMD_LOG_TARGET","console",1);setenv("SYSTEMD_COLORS","0",1);
    dprintf(2,"SYSTEMD_EXEC uid=%d gid=%d executable=%d\n",getuid(),getgid(),access("/usr/lib/systemd/systemd",X_OK));
#ifdef S7_MANAGER
    execl("/usr/lib/systemd/systemd","/sbin/init","--system","--unit=server7.target","--show-status=no",NULL);
#else
    execl("/usr/lib/systemd/systemd","/sbin/init","--system","--unit=lab.target","--show-status=no",NULL);
#endif
    fail("systemd",errno,0,__LINE__);
}
static void launch(int report,int slave,const char *tty,const char *phase){
    put(JOB("/cgroup.procs"),"0");
    EQ(unshare(CLONE_NEWNS|CLONE_NEWCGROUP|CLONE_NEWPID|CLONE_NEWIPC|CLONE_NEWUTS),0);
    EQ(setns(peer_ns,CLONE_NEWNET),0);
    #ifdef S7_MANAGER
    EQ(sethostname("server7",7),0);
#else
    EQ(sethostname("debian",6),0);
#endif
    mountfs(NULL,"/",NULL,MS_PRIVATE|MS_REC,NULL);
    /* Linux 7.2.11 attaches mutable rootfs directly to nullfs. Pivot
     * from that mount itself. Never interpose a bind of the RAM tree. */
    int mountfd=syscall(SYS_open_tree,AT_FDCWD,ROOT,OPEN_TREE_CLONE|OPEN_TREE_CLOEXEC);
    OK(mountfd>=0);
    struct mount_attr attr={.attr_set=MOUNT_ATTR_IDMAP|MOUNT_ATTR_NODEV,
                            .attr_clr=MOUNT_ATTR_NOEXEC|MOUNT_ATTR_NOSUID,.userns_fd=userns};
    EQ(syscall(SYS_mount_setattr,mountfd,"",AT_EMPTY_PATH,&attr,sizeof attr),0);
    EQ(syscall(SYS_move_mount,mountfd,"",AT_FDCWD,"/realm",MOVE_MOUNT_F_EMPTY_PATH),0);
    close(mountfd);
    EQ(chdir("/realm"),0);
    /* Only this private launcher builds the guest tmpfs directories.
     * The storage worker uses 077. Real-root-owned sys/fs, dev and run/py
     * must be searchable by mapped root. Private files use explicit 0600. */
    umask(022);
    /* Both initial start and restart have an empty disk subtree. Do not
     * let names in the mutable root redirect a host-side mount. Below
     * these anchors, create new nodes only on fresh tmpfs instances. */
    const char *anchors[]={"run","tmp","sys","dev","proc"};
    for(size_t i=0;i<sizeof anchors/sizeof anchors[0];i++){
        struct stat st;
        if(lstat(anchors[i],&st))fail(anchors[i],errno,0,__LINE__);
        if(!S_ISDIR(st.st_mode))fail(anchors[i],st.st_mode&S_IFMT,S_IFDIR,__LINE__);
    }
    tmp("run","size=48m,mode=0755");tmp("tmp","size=64m,mode=1777");
    dir("run/lock");tmp("run/lock","size=4m,mode=1777");
    dir("run/log");tmp("run/log","size=8m,mode=0755");
    tmp("sys","size=64k,mode=0755");dir("sys/fs");dir("sys/fs/cgroup");
    mountfs(NULL,"sys",NULL,MS_REMOUNT|MS_RDONLY|MS_NODEV|MS_NOSUID|MS_NOEXEC,NULL);
    tmp("dev","size=1m,mode=0755");dir("dev/pts");dir("dev/shm");
    const char *nodes[]={"/dev/null","/dev/zero","/dev/full","/dev/random","/dev/urandom","/dev/tty"};
    for(int i=0;i<6;i++)device(nodes[i],nodes[i]+1);
    EQ(chown(tty,MAP_BASE,MAP_BASE),0);
    device(tty,"dev/console");
    char opts[96];
    snprintf(opts,sizeof opts,"newinstance,max=64,ptmxmode=0666,mode=0620,gid=%u",MAP_BASE+5);
    mountfs("devpts","dev/pts","devpts",MS_NOSUID|MS_NOEXEC,opts);
    EQ(symlink("pts/ptmx","dev/ptmx"),0);
    EQ(symlink("/proc/self/fd","dev/fd"),0);
    EQ(symlink("/proc/self/fd/0","dev/stdin"),0);
    EQ(symlink("/proc/self/fd/1","dev/stdout"),0);
    EQ(symlink("/proc/self/fd/2","dev/stderr"),0);
    dir("dev/mqueue");
    mountfs("mqueue","dev/mqueue","mqueue",MS_NOSUID|MS_NODEV|MS_NOEXEC,NULL);
    tmp("dev/shm","size=32m,mode=1777");
    pid_t p=fork();OK(p>=0);
    if(!p)child_init(slave,phase);
    EQ(write(report,&p,sizeof p),sizeof p);
    dprintf(2,"DISK_PID=%d\n",p);
    _exit(0);
}

#ifdef S7_MANAGER
#include "manager.inc"
#else
struct pulses { _Atomic unsigned count,worst; _Atomic int done; };
static struct pulses *pulse;
static uint64_t return_deadline;
static pid_t feeder;
static void feed(void){
    pulse=mmap(NULL,sizeof *pulse,PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANONYMOUS,-1,0);
    OK(pulse!=MAP_FAILED);
    feeder=fork();OK(feeder>=0);
    if(feeder)return;
    close_range(3,~0U,0);
    uint64_t last=ms();
    while(!pulse->done){
        usleep(FEED_MS*1000);
        uint64_t now=ms();
        unsigned delta=now-last;
        if(delta>pulse->worst)pulse->worst=delta;
        pulse->count++;
        if(pulse->count%10==0)dprintf(2,"RAM_FEED n=%u max_ms=%u\n",pulse->count,pulse->worst);
        last=now;
    }
    _exit(0);
}
static void ssh_test(int stress){
    pid_t p=fork();
    if(!p){
        EQ(setns(home_ns,CLONE_NEWNET),0);
        alarm(30);
        execl("/ssh","ssh","-p","2222","-F","/dev/null","-oHostKeyAlias=lab","-oStrictHostKeyChecking=yes",
              "-oUserKnownHostsFile=/known","-oBatchMode=yes","-oConnectTimeout=10","-i","/client",
              "lab@" DISK_NAME,stress?
              "set -e; test $(id -u) = 1000; echo SSH_USER_OK; touch ~/flood":
              "set -e; test $(id -u) = 1000; echo persistent > ~/saved; truncate -s 3G ~/large; sync; echo SSH_USER_OK",NULL);
        fail("ssh_exec",errno,0,__LINE__);
    }
    successful(p);
}

static unsigned gate_flushes(void){
    char line[256];
    get("/sys/module/g0q_ml030/parameters/window",line,sizeof line);
    unsigned n;
    EQ(sscanf(line,"%*u %*u %u",&n),1);
    return n;
}

static int cycle(const char *phase,int stress){
    int master,slave;
    char tty[128];
    EQ(openpty(&master,&slave,tty,NULL,NULL),0);
    int report[2];EQ(pipe2(report,O_CLOEXEC),0);
    pid_t start=fork();
    if(!start)launch(report[1],slave,tty,phase);
    successful(start);
    pid_t manager;
    close(report[1]);EQ(read(report[0],&manager,sizeof manager),sizeof manager);close(report[0]);
    uint64_t until=ms()+MAX_BOOT_S*1000ULL;
    char buf[4096]={0};
    size_t used=0;
    int ready=0;
    unsigned baseline=0;
    int updated=0;
    while(ms()<until){
        struct pollfd fd={master,POLLIN,0};
        if(poll(&fd,1,500)<=0){int status;pid_t dead=waitpid(-1,&status,WNOHANG);if(dead>0){dprintf(2,"DAEMON_EXIT pid=%d status=%d\n",dead,status);break;}continue;}
        ssize_t n=read(master,buf+used,sizeof buf-1-used);
        if(n<=0){dprintf(2,"PTY_END n=%ld errno=%d\n",(long)n,errno);break;}
        OK(write(2,buf+used,n)==n);
        used+=n;buf[used]=0;
        if(!strcmp(phase,"cut") && strstr(buf,"Unpacking tree"))model_cut();
        if(!baseline && strstr(buf,"DNS_OK"))baseline=gate_flushes();
        if(!updated && strstr(buf,"KERNEL_PIN_OK")){
            unsigned end=gate_flushes();
            dprintf(2,"UPDATE_FLUSHES %u\n",end-baseline);
            baseline=end;updated=1;
        }
        if(strstr(buf,"SERVER_READY ")){ready=1;break;}
        if(strstr(buf,"CHECK command_line=") || strstr(buf,"prove.service: Main process exited"))break;
        if(used>2048){memmove(buf,buf+used-128,128);used=128;}
    }
    if(updated && ready)dprintf(2,"INSTALL_FLUSHES %u\n",gate_flushes()-baseline);
    int offline_test=0;
#ifdef VM_TICKET
    offline_test=!strcmp(phase,"offline");
#endif
    if(ready && !stress && !offline_test){
        shell("ip link set wlan0 down");
        usleep(200000);
        shell("ip link set wlan0 up");
        dprintf(2,"REJOIN link=up manager=%d\n",manager);
    }
    if(ready && !offline_test)ssh_test(stress);
    int status;
    if(ready && !stress){
        EQ(kill(manager,SIGRTMIN+3),0);
        uint64_t by=ms()+45000;
        pid_t rc;
        while(!(rc=waitpid(manager,&status,WNOHANG)) && ms()<by){
            char buf[4096];
            struct pollfd fd={master,POLLIN,0};
            if(poll(&fd,1,100)>0){
                ssize_t n=read(master,buf,sizeof buf);
                if(n>0)OK(write(2,buf,n)==n);
            }
        }
        dprintf(2,"SYSTEMD_STOP reaped=%d status=%d\n",rc==manager,rc==manager?status:-1);
        if(rc!=manager)ready=0;
    }
    if(ready && stress){
        uint64_t deadline=ms()+RETURN_S*1000;
        return_deadline=deadline+DRAIN_S*1000;
        unsigned before=pulse->count;
        int oom=0;
        while(ms()<deadline){
            char line[4096];
            struct pollfd fd={master,POLLIN,0};
            if(poll(&fd,1,50)>0){
                ssize_t n=read(master,line,sizeof line);
                if(n>0)OK(write(2,line,n)==n);
            }
            get(JOB("/memory.events"),line,sizeof line);
            char *field=strstr(line,"oom_kill ");
            if(field && atoi(field+9)>0)oom=1;
        }
        unsigned late=ms()-deadline;
        dprintf(2,"RAM_RETURN late_ms=%u feeds=%u oom_kill=%d\n",late,pulse->count-before,oom);
        unsigned minimum=RETURN_S*1000/FEED_MS-2;
        if(late>=MAX_LATE_MS)fail("late_ms",late,MAX_LATE_MS-1,__LINE__);
        if(pulse->count-before<minimum)fail("feeds",pulse->count-before,minimum,__LINE__);
        EQ(oom,1);
    }
    if(!ready || stress){
        put(JOB("/cgroup.kill"),"1");
        dprintf(2,"RAM_SUBTREE_KILL generation=%u\n",generation);
    }
    close(master);close(slave);
    int drained=0;
    for(int i=0;i<100;i++){
        while(waitpid(-1,&status,WNOHANG)>0){}
        char events[256];get(JOB("/cgroup.events"),events,sizeof events);
        if(strstr(events,"populated 0")){drained=1;break;}
        usleep(50000);
    }
    OK(drained);
    char events[512];get(JOB("/memory.events"),events,sizeof events);
    dprintf(2,"MEMORY generation=%u %s",generation,events);
    dprintf(2,"CYCLE phase=%s ready=%d feeds=%u\n",phase,ready,pulse->count);
    return ready;
}
/* Model the validated RAM-side sender of a public key list. Exercise
 * real sshd decisions before removal, after removal and after addition. */
static int fixture_keys(int install)
{
    char frame[512]="K";
    if(install)get("/operator.seed",frame+1,sizeof frame-1);
    struct sockaddr_un a={.sun_family=AF_UNIX,.sun_path="/debian/slot/enroll"};
    int s=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
    if(s<0 || connect(s,(void*)&a,sizeof a))return 0;
    struct pollfd p={s,POLLIN,0};
    char ack[2]={0};
    int ok=send(s,frame,strlen(frame),MSG_NOSIGNAL)==(ssize_t)strlen(frame) &&
           poll(&p,1,5000)==1 && recv(s,ack,2,0)==1 && ack[0]=='K';
    close(s);
    return ok;
}
static int station_ssh(int action)
{
    int pipes[2];
    EQ(pipe2(pipes,O_CLOEXEC),0);
    pid_t child=fork();
    if(!child){
        alarm(action==2?60:20);
        EQ(dup2(pipes[1],2),2);
        execl("/ssh","ssh","-p","2222","-F","/dev/null","-oHostKeyAlias=lab",
              "-oStrictHostKeyChecking=yes","-oUserKnownHostsFile=/known","-oBatchMode=yes",
              "-oConnectTimeout=2","-i","/client","lab@" DISK_NAME,action==2?
              "sudo -n /usr/local/sbin/prove-late":action==3?
              "test $(id -u) = 1000 && test $(sudo -n id -u) = 0 && test -s /run/repair-needed && grep -q 'sudo dpkg --configure -a' /run/repair-needed && dpkg-query -s tree | grep -q 'ok unpacked' && sudo -n systemctl is-active ssh":
              "test $(id -u) = 1000 && test $(sudo -n id -u) = 0 && test -s /run/verified-install && grep -q '^storage_4k used=' /run/server7/status && tree --version >/dev/null && touch ~/checked && LD_LIBRARY_PATH=/run/py/lib /run/py/bin/python3 -IB /usr/local/lib/banner.py | grep -q 'UTC ntp'",NULL);
        _exit(127);
    }
    close(pipes[1]);
    int st;
    EQ(waitpid(child,&st,0),child);
    char line[2048]={0};
    ssize_t n=read(pipes[0],line,sizeof line-1);
    close(pipes[0]);
    OK(n>=0);
    if(st && n>0 && action!=1)dprintf(2,"VM SSH status=%d stderr=%s\n",st,line);
    if(action==1)return WIFEXITED(st) && WEXITSTATUS(st)==255 && n>0 &&
                      strstr(line,"Permission denied (publickey")!=NULL && !strstr(line,"remaining_s=");
    return st==0 && !strstr(line,"server7 remaining_s=");
}
static void station_login(void)
{
    EQ(setns(home_ns,CLONE_NEWNET),0);
    for(int i=0;i<36;i++){
        sleep(4);
        int bad=!access("/repair-error",F_OK) || !access("/repair",F_OK);
        if(station_ssh(bad?3:0)){
            if (bad || !access("/repair",F_OK)){
                dprintf(2,"REPAIR_LOGIN_OK\n");
                break;
            }
            dprintf(2,"STATION_HTTPS_SSH_OK\n");
            if(!access("/heat-idle",F_OK) || !access("/withdraw-idle",F_OK) || !access("/silent",F_OK)){
                close(handle("/heat-rest",O_WRONLY|O_CREAT));
                _exit(0);
            }
            /* The home chain admits 12 new connections per minute. Give
             * each fresh login a full interval, including after rejection. */
            if(fixture_keys(0)){
                sleep(7);
                if(station_ssh(1)){
                    dprintf(2,"REVOKED_LOGIN_DENIED\n");
                    if(fixture_keys(1)){
                        dprintf(2,"KEY_READBACK_OK\n");
                        sleep(7);
                        int bad=!access("/repair-error",F_OK) || !access("/repair",F_OK);
        if(station_ssh(bad?3:0)){
            if (bad || !access("/repair",F_OK)){
                dprintf(2,"REPAIR_LOGIN_OK\n");
                break;
            }
                            dprintf(2,"RESTORED_LOGIN_OK\n");
                            close(handle("/simulate_late",O_WRONLY|O_CREAT));
                            sleep(7);
                            if(access("/debian/slot/view/allow",F_OK) && errno==ENOENT &&
                               station_ssh(2))dprintf(2,"LATE_APT_REFUSED\n");
                        }
                    }
                }
            }
            break;
        }
    }
    close(handle("/debian/slot/stop",O_WRONLY|O_CREAT));
    _exit(0);
}
#include "storage.inc"
int main(void){
    if(getpid()!=1)return 2;
    umask(022);setenv("PATH","/bin",1);
    mountfs("devtmpfs","/dev","devtmpfs",0,NULL);
    mountfs("proc","/proc","proc",0,NULL);mountfs("sysfs","/sys","sysfs",0,NULL);
    int fd=handle("/dev/ttyAMA0",O_RDWR);
    EQ(dup2(fd,1),1);EQ(dup2(fd,2),2);
    dir("/dev/pts");mountfs("devpts","/dev/pts","devpts",0,"ptmxmode=0666,mode=0620");
    EQ(chmod("/dev/ptmx",0666),0);
    get("/mode",mode,sizeof mode);
    dprintf(2,"SUPERVISOR phase=%s\n",mode);
    shell("/bin/busybox --install -s /bin");
    if(strcmp(mode,"station"))namespaces();
    life=mmap(NULL,sizeof *life,PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANONYMOUS,-1,0);
    OK(life!=MAP_FAILED);
    pid_t observer=-1;
    feed();link_setup();
    if(!strcmp(mode,"station")){
        if(access("/publication",F_OK)) {
            shell("sh /time-test $(date +%s)");
            OK(!access("/debian/run/server1.utc",F_OK));
            life->slot_utc=1;
        }
        observer=fork();
        OK(observer>=0);
        if(!observer){
            while (!s7_operator_due(ms())) usleep(250000);
            dprintf(2,"OPERATOR_ARMED state=%d\n",life->slot_state);
            _exit(0);
        }
        pid_t tester=fork();
        OK(tester>=0);
        if(!tester){
            if(!access("/heat-apt",F_OK) || !access("/withdraw-apt",F_OK) || !access("/withdraw-before",F_OK) || !access("/publication",F_OK))_exit(0);
            station_login();
        }
    }
    if(!strcmp(mode,"offline"))shell("ip link set wlan0 down");
    life->epoch=proof.epoch=now_ms();
    life->armed=life->permitted=1;
    life->battery=life->peak=30000;
    memcpy(proof.seed,seed_map,32);
#ifdef STATION_VM
    umask(077); /* match the real s2_worker before opening the gate */
#endif
    proof.rc=do_once();
    proof.rc=s2_snapshot();
    if (life->slot_state==1) life->slot_state=proof.release && proof.verified && !proof.rc?2:4;
    /* The synthetic VM otherwise powers off between two guardian polls
     * and loses the last serial observation on a fast unmount. */
    if (observer>0 && !access("/debian/slot/stop",F_OK)) successful(observer);
    if (life->slot_heat) {
        uint64_t t=ms();
        dprintf(2,"HEAT_CLOSE end=%llu elapsed=%llu ro=%u release=%u verified=%u\n",
            (unsigned long long)t,(unsigned long long)(t-life->heat_at),
            proof.end_ro,proof.release,proof.verified);
    }
    int good=!proof.rc && proof.release && proof.verified;
    if(!good)dprintf(2,"RAM_FALLBACK check=%s measured=%lld limit=%lld stage=%u errno=%u blocks=%u\n",
        proof.check,(long long)proof.observed,(long long)proof.wanted,proof.pass,proof.rc,proof.blocks);
    else dprintf(2,"GATE_CLOSED commands=%u blocks=%u flushes=%u pending=%u denied=%u\n",
        proof.sent,proof.blocks,proof.flushes,proof.pending,proof.denied);
    if (!access("/withdraw-before",F_OK) || !access("/withdraw-idle",F_OK) || !access("/withdraw-apt",F_OK)) {
        dprintf(2,"WITHDRAW_END sent=%u ro=%u verified=%u refused=%u\n",
                proof.sent,proof.end_ro,proof.verified,proof.denied);
    }
    if (!access("/silent",F_OK)) {
        OK(lease_ended && !life->slot_stop && !life->stopped && !life->returning);
        OK(!strcmp(last_stop,"lease") && now_ms()<s7_lease.until);
        OK(s7_term_read(1)<0);
        dprintf(2,"LEASE_CLOSED_RAM_ALIVE gap=%llu\n",s7_lease.until-now_ms());
    }
    if (!strcmp(mode,"rescue")) {
        pid_t p=fork();
        OK(p>=0);
        if (!p) {
            EQ(setgroups(0,NULL),0);
            EQ(setresgid(1000,1000,1000),0);
            EQ(setresuid(1000,1000,1000),0);
            EQ(chdir("/debian/slot/A"),0);
            OK(!access("var/lib/dpkg/status",R_OK) && access("var/lib/dpkg/status",W_OK));
            OK(access(".",W_OK) && access("home/lab",W_OK));
            dprintf(2,"RESCUE_READ_ONLY\n");
            _exit(0);
        }
        successful(p);
    }
    pulse->done=1;successful(feeder);
    if(return_deadline){
        long long margin=(long long)return_deadline-(long long)ms();
        dprintf(2,"RAM_DRAINED margin_ms=%lld\n",margin);
        if(margin<0)fail("drain_margin_ms",margin,0,__LINE__);
    }
    if(pulse->worst>FEED_MS+MAX_LATE_MS)fail("feed_gap_ms",pulse->worst,FEED_MS+MAX_LATE_MS,__LINE__);
    dprintf(2,"RAM_END good=%d feeds=%u max_ms=%u\n",good,pulse->count,pulse->worst);
    reboot(RB_POWER_OFF);
    return 1;
}
#endif
