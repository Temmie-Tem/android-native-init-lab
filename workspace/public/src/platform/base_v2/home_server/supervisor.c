/* VM fixture only. No USB, phone return or real watchdog calls. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <dirent.h>
#include <fcntl.h>
#include <linux/fs.h>
#include <linux/rtnetlink.h>
#include <linux/veth.h>
#include <linux/capability.h>
#include <net/if.h>
#include <sys/mount.h>
#include <sys/socket.h>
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

#define WINDOW "/sys/module/g0q_ml030/parameters/window"
#define CG "/sys/fs/cgroup"
/* A fresh subtree per manager. Never put processes back into a killed
 * hierarchy. Keep both outside the RAM guardian's subtree. */
static unsigned generation;
#define JOB(file) (generation?CG "/second" file:CG "/first" file)
#define ROOT "/disk/.diskroot/A"
#define PART "/dev/sda41"
static uint64_t ms(void){
    struct timespec t;clock_gettime(CLOCK_BOOTTIME,&t);
    return (uint64_t)t.tv_sec*1000+t.tv_nsec/1000000;
}
static _Noreturn void fail(const char *name,long long value,long long want,int line){
    dprintf(2,"REFUSE %s line=%d measured=%lld limit=%lld errno=%d\n",name,line,value,want,errno);
    if(getpid()==1)reboot(RB_POWER_OFF);
    _exit(91);
}
#define OK(x) do{if(!(x))fail(#x,0,1,__LINE__);}while(0)
#define EQ(x,y) do{long long a_=(x),b_=(y);if(a_!=b_)fail(#x,a_,b_,__LINE__);}while(0)
#define assert(x) OK(x)
#include "links.inc"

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

static int whole,part;
static int storage(void){
    module("/sd");module("/ufs");
    for(int i=0;i<1000 && access(PART,F_OK);i++)usleep(10000);
    whole=handle("/dev/sda",O_RDONLY);
    put(WINDOW,"fixture %d 0",whole);
    part=handle(PART,O_RDONLY);
    int ro;
    EQ(ioctl(part,BLKROGET,&ro),0);EQ(ro,1);
    uint8_t sb[1024];
    EQ(pread(part,sb,sizeof sb,1024),sizeof sb);
    EQ(sb[56]|sb[57]<<8,0xef53);
    int replay=(sb[96]&4)!=0;
    dprintf(2,"EXT4 journal_recovery_needed=%d\n",replay);
    put(WINDOW,"begin %d %d",whole,part);
    EQ(fsync(whole),0);put(WINDOW,"drained");
    ro=0;EQ(ioctl(whole,BLKROSET,&ro),0);put(WINDOW,"reserve");
    mountfs(PART,"/disk","ext4",MS_NODEV|MS_NOSUID|MS_NOEXEC|MS_NOATIME,
        "data=ordered,barrier=1,nodiscard,noinit_itable,errors=remount-ro");
    struct statvfs f;
    EQ(statvfs("/disk",&f),0);EQ(f.f_flag&ST_RDONLY,0);
    if(replay)shell("dmesg | grep 'EXT4-fs.*recovery complete' || echo JOURNAL_LOG_UNAVAILABLE");
    dprintf(2,"GATED_MOUNT rw replay=%d\n",replay);
    return replay;
}
static void release_disk(void){
    int fd=handle("/disk",O_DIRECTORY|O_RDONLY);
    EQ(syncfs(fd),0);close(fd);EQ(umount("/disk"),0);
    fd=handle(PART,O_RDONLY|O_EXCL);EQ(fsync(fd),0);close(fd);
    put(WINDOW,"end");
    int ro=1;EQ(ioctl(whole,BLKROSET,&ro),0);EQ(ioctl(part,BLKROGET,&ro),0);EQ(ro,1);
    char buf[256];get(WINDOW,buf,sizeof buf);
    unsigned cmds,b,f,d,p,e,r,reason;
    EQ(sscanf(buf,"%u %u %u %u %u %u %u %u",&cmds,&b,&f,&d,&p,&e,&r,&reason),8);
    EQ(d,0);EQ(p,0);EQ(e,0);EQ(r,0);EQ(reason,0);
    if(!b || b>BLOCKS)fail("blocks",b,BLOCKS,__LINE__);
    dprintf(2,"GATE_CLOSED commands=%u blocks=%u flushes=%u pending=%u denied=%u\n",cmds,b,f,p,d);
    close(part);close(whole);
}

static void dns(void){
    int s=socket(AF_INET,SOCK_DGRAM,0);
    struct sockaddr_in a={.sin_family=AF_INET,.sin_port=htons(53),.sin_addr.s_addr=htonl(RAM_IP)};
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
            uint32_t ip=htonl(RAM_IP);memcpy(msg+size,&ip,4);size+=4;
            dprintf(2,"VM_DNS A reply\n");
        }
        sendto(s,msg,size,0,(void*)&a,len);
    }
}
static int network,userns;
static void link_setup(void){
    module("/llc");module("/stp");module("/bridge");module("/veth");
    network=handle("/proc/self/ns/net",O_RDONLY);
    EQ(unshare(CLONE_NEWNET),0);
    peer_ns=handle("/proc/self/ns/net",O_RDONLY);
    EQ(setns(network,CLONE_NEWNET),0);
    veth_pair();
    shell("brctl addbr br0; brctl addif br0 wlan0; ip link set wlan0 up");
    configure("br0",RAM_IP);
    EQ(setns(peer_ns,CLONE_NEWNET),0);
    configure("peer0",DISK_IP);
    shell("ip link set lo up");
    EQ(setns(network,CLONE_NEWNET),0);
    pid_t p=fork();OK(p>=0);
    if(!p)dns();
    p=fork();OK(p>=0);
    if(!p){execl("/bin/busybox","busybox","httpd","-f","-h","/mirror",NULL);_exit(126);}
    dprintf(2,"BRIDGE_READY\n");
}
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
    dir(CG "/ram");
    put(CG "/ram/cgroup.procs","0");
    put(CG "/cgroup.subtree_control","+memory +pids +cpuset");
    put(CG "/ram/cpuset.cpus","0");
}
static void delegate(void){
    dir(JOB(""));
    put(JOB("/memory.max"),"%u",DISK_MIB*1024*1024);
    put(JOB("/memory.oom.group"),"1");
    if(!access(JOB("/memory.swap.max"),F_OK))put(JOB("/memory.swap.max"),"0");
    put(JOB("/pids.max"),"%d",TASKS);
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
    mountfs("cgroup2","sys/fs/cgroup","cgroup2",MS_NODEV|MS_NOSUID|MS_NOEXEC,NULL);
    EQ(setsid(),1);
    for(int i=0;i<3;i++)EQ(dup2(slave,i),i);
    close(handle("run/scenario",O_WRONLY|O_CREAT));
    put("run/scenario","%s\n",phase);
    EQ(chmod("run/scenario",0444),0);
    dprintf(2,"PTY_WORKS\n");
    EQ(chroot("."),0);EQ(chdir("/"),0);
    EQ(setgroups(0,NULL),0);
    EQ(setns(userns,CLONE_NEWUSER),0);
    EQ(setresgid(0,0,0),0);EQ(setresuid(0,0,0),0);
    EQ(unshare(CLONE_NEWNS),0);
    for(int i=0;i<=CAP_LAST_CAP;i++){
        if(i==CAP_CHOWN || i==CAP_DAC_OVERRIDE || i==CAP_FOWNER || i==CAP_FSETID ||
           i==CAP_SYS_CHROOT || i==CAP_SETGID || i==CAP_SETUID || i==CAP_SETPCAP ||
           i==CAP_KILL || i==CAP_NET_BIND_SERVICE || i==CAP_SYS_ADMIN ||
           i==CAP_SYS_BOOT || i==CAP_SETFCAP || i==CAP_AUDIT_WRITE || i==CAP_SYS_RESOURCE)continue;
        EQ(prctl(PR_CAPBSET_DROP,i,0,0,0),0);
    }
    EQ(close_range(3,~0U,0),0);
    clearenv();setenv("container","lab",1);setenv("PATH","/usr/sbin:/usr/bin:/sbin:/bin",1);
    setenv("LANG","C",1);setenv("SYSTEMD_LOG_TARGET","console",1);setenv("SYSTEMD_COLORS","0",1);
    dprintf(2,"SYSTEMD_EXEC uid=%d gid=%d executable=%d\n",getuid(),getgid(),access("/usr/lib/systemd/systemd",X_OK));
    execl("/usr/lib/systemd/systemd","/sbin/init","--system","--unit=lab.target","--show-status=no",NULL);
    fail("systemd",errno,0,__LINE__);
}
static void launch(int report,int slave,const char *tty,const char *phase){
    put(JOB("/cgroup.procs"),"0");
    EQ(unshare(CLONE_NEWNS|CLONE_NEWCGROUP|CLONE_NEWPID|CLONE_NEWIPC|CLONE_NEWUTS),0);
    EQ(setns(peer_ns,CLONE_NEWNET),0);
    EQ(sethostname("debian",6),0);
    mountfs(NULL,"/",NULL,MS_PRIVATE|MS_REC,NULL);
    int mountfd=syscall(SYS_open_tree,AT_FDCWD,ROOT,OPEN_TREE_CLONE|OPEN_TREE_CLOEXEC);
    OK(mountfd>=0);
    struct mount_attr attr={.attr_set=MOUNT_ATTR_IDMAP|MOUNT_ATTR_NODEV,
                            .attr_clr=MOUNT_ATTR_NOEXEC|MOUNT_ATTR_NOSUID,.userns_fd=userns};
    EQ(syscall(SYS_mount_setattr,mountfd,"",AT_EMPTY_PATH,&attr,sizeof attr),0);
    EQ(syscall(SYS_move_mount,mountfd,"",AT_FDCWD,"/realm",MOVE_MOUNT_F_EMPTY_PATH),0);
    close(mountfd);
    EQ(chdir("/realm"),0);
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
    tmp("sys","size=64k,mode=0755");dir("sys/fs");dir("sys/fs/cgroup");
    mountfs(NULL,"sys",NULL,MS_REMOUNT|MS_RDONLY|MS_NODEV|MS_NOSUID|MS_NOEXEC,NULL);
    tmp("dev","size=1m,mode=0755");dir("dev/pts");dir("dev/shm");
    const char *nodes[]={"/dev/null","/dev/zero","/dev/full","/dev/random","/dev/urandom","/dev/tty"};
    for(int i=0;i<6;i++)device(nodes[i],nodes[i]+1);
    EQ(chown(tty,MAP_BASE,MAP_BASE),0);
    device(tty,"dev/console");
    char opts[96];
    snprintf(opts,sizeof opts,"newinstance,ptmxmode=0666,mode=0620,gid=%u",MAP_BASE+5);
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
    while(ms()<until){
        struct pollfd fd={master,POLLIN,0};
        if(poll(&fd,1,500)<=0){int status;pid_t dead=waitpid(-1,&status,WNOHANG);if(dead>0){dprintf(2,"DAEMON_EXIT pid=%d status=%d\n",dead,status);break;}continue;}
        ssize_t n=read(master,buf+used,sizeof buf-1-used);
        if(n<=0){dprintf(2,"PTY_END n=%ld errno=%d\n",(long)n,errno);break;}
        OK(write(2,buf+used,n)==n);
        used+=n;buf[used]=0;
        if(strstr(buf,"SERVER_READY ")){ready=1;break;}
        if(strstr(buf,"CHECK command_line=") || strstr(buf,"prove.service: Main process exited"))break;
        if(used>2048){memmove(buf,buf+used-128,128);used=128;}
    }
    if(ready)ssh_test(stress);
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
int main(void){
    if(getpid()!=1)return 2;
    umask(022);setenv("PATH","/bin",1);
    mountfs("devtmpfs","/dev","devtmpfs",0,NULL);
    mountfs("proc","/proc","proc",0,NULL);mountfs("sysfs","/sys","sysfs",0,NULL);
    int fd=handle("/dev/ttyAMA0",O_RDWR);
    EQ(dup2(fd,1),1);EQ(dup2(fd,2),2);
    dir("/dev/pts");mountfs("devpts","/dev/pts","devpts",0,"ptmxmode=0666,mode=0620");
    EQ(chmod("/dev/ptmx",0666),0);
    char mode[32];get("/mode",mode,sizeof mode);
    dprintf(2,"SUPERVISOR phase=%s\n",mode);
    shell("/bin/busybox --install -s /bin");
    namespaces();feed();link_setup();
    int replay=storage();
    if(strcmp(mode,"recover")){
        EQ(replay,0);
        shell("/bin/sh /prepare");
    }else EQ(replay,1);
    delegate();
    int good=cycle(mode,0);
    if(good && (!strcmp(mode,"recover") || !strcmp(mode,"test"))){
        dprintf(2,"RAM_RESTARTING_DISK supervisor_pid=%d feeds=%u\n",getpid(),pulse->count);
        generation++;delegate();
        good=cycle("restart",1);
    }
    release_disk();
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
