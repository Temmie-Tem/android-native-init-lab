/* Disk Debian lives in a separate PID and mount namespace. The station,
 * its sshd, host credentials and all watchdog descriptors stay in RAM. */
#include <linux/capability.h>
#include <sys/resource.h>
#include <sys/un.h>
#include <sys/socket.h>
#include <poll.h>
#include <grp.h>
#include <signal.h>
#include <sched.h>
#include <sys/prctl.h>
#include "request.h"
#include "isolate.inc"
#include "egress.inc"
#include "lan.h"
#include "lan.inc"
#include "daemon.inc"
#include "forward.inc"
#define CONTROL "/debian/slot/control"
#define PACKAGES "/run/packages"
static int broker_socket(const char *name)
{
    int fd=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    struct sockaddr_un a={.sun_family=AF_UNIX};
    snprintf(a.sun_path,sizeof a.sun_path,"%s",name);
    if (fd<0 || bind(fd,(void *)&a,sizeof a) || chmod(name,0666) || listen(fd,4)) return -1;
    return fd;
}

static int mount_view(int dir)
{
    char path[96];
    struct stat held,current;
    snprintf(path,sizeof path,"%s/" PUBLISHED "/%c",L2_ROOT,read_only_session?current_slot:trial_slot);
    /* An fd opened by the parent still points into its mount namespace.
     * Resolve the target again inside this namespace and compare inodes. */
    if (mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL) || fstat(dir,&held) || chdir(path) ||
        stat(".",&current) || held.st_dev!=current.st_dev || held.st_ino!=current.st_ino ||
        close(dir) || mount(".",".",NULL,MS_BIND,NULL)) return 1;
    if (chdir(path) || mount(NULL,".",NULL,MS_REMOUNT|MS_BIND|MS_NOSUID|MS_NODEV|MS_NOATIME|(read_only_session?MS_RDONLY:0),NULL)) return 2;
    const char *folders[]={"run","tmp","dev","sys","proc"};
    for (int i=0;i<5;i++) {
        int fd=slot_file(AT_FDCWD,folders[i],O_DIRECTORY|O_RDONLY);
        if (fd<0 || close(fd)) return 3;
    }
    int safe=MS_NODEV|MS_NOSUID;
    if (mount("tmpfs","run","tmpfs",safe,"size=8m,mode=0755") ||
        mount("tmpfs","tmp","tmpfs",safe,"size=64m,mode=1777") ||
        mount("tmpfs","dev","tmpfs",safe|MS_NOEXEC,"size=256k,mode=0755") ||
        mount("tmpfs","sys","tmpfs",safe|MS_RDONLY|MS_NOEXEC,"size=64k,mode=0555") ||
        mount("proc","proc","proc",safe|MS_NOEXEC|MS_RDONLY,NULL)) return 4;
    if (mkdir("run/web",0700) || chown("run/web",33,33) ||
        mkdir("run/http",0700) || chown("run/http",33,33) || mkdir("run/s4",0755) || mount("/s4","run/s4",NULL,MS_BIND,NULL) ||
        mount(NULL,"run/s4",NULL,MS_REMOUNT|MS_BIND|MS_RDONLY|safe,NULL)) return 5;
    const char *nodes[]={"/dev/null","/dev/zero","/dev/random","/dev/urandom","/dev/tty"};
    for (unsigned i=0;i<sizeof nodes/sizeof nodes[0];i++) {
        if (close(open(nodes[i]+1,O_CREAT|O_EXCL,0600)) ||
            mount(nodes[i],nodes[i]+1,NULL,MS_BIND,NULL)) return 6;
    }
    if (mkdir("dev/pts",0755) || mount("devpts","dev/pts","devpts",MS_NOSUID|MS_NOEXEC,
                  "newinstance,ptmxmode=0666,mode=0620,gid=5") ||
        symlink("pts/ptmx","dev/ptmx") || symlink("/proc/self/fd","dev/fd")) return 7;
    /* The installed policy path was absent in the signed archive. Create
     * only its empty mount point. Never execute an on-disk replacement. */
    const char *helper="usr/sbin/policy-rc.d";
    int fd=slot_file(AT_FDCWD,helper,O_RDONLY);
    if (!read_only_session && fd<0 && errno==ENOENT) fd=slot_file(AT_FDCWD,helper,O_CREAT|O_EXCL|O_WRONLY);
    struct stat st;
    if (!(read_only_session && fd<0 && errno==ENOENT) &&
        (fd<0 || fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_size || st.st_nlink!=1 ||
        st.st_uid || close(fd) || mount("/s4/policy-rc.d",helper,NULL,MS_BIND,NULL) ||
        mount(NULL,helper,NULL,MS_REMOUNT|MS_BIND|MS_RDONLY|safe,NULL))) return 8;
    if (chroot(".") || chdir("/") || clearenv() || restrict_slot()) return 9;
    return 0;
}

static int run_args(const char *op,int output,int count,char **packages)
{
    pid_t p=fork();
    if (!p) {
        int null=open("/dev/null",O_RDONLY);
        if (null<0 || dup2(null,0)<0 || dup2(output,1)<0 || dup2(output,2)<0 ||
            close_range(3,~0U,0)) _exit(125);
        char *argv[PKG_ARGS+4]={"bash","/run/s4/inside",(char*)op};
        for(int i=0;i<count;i++)argv[i+3]=packages[i];
        argv[count+3]=NULL;
        alarm(300);
        execv("/bin/bash",argv);
        _exit(127);
    }
    int st;
    return p>0 && waitpid(p,&st,0)==p && WIFEXITED(st)?WEXITSTATUS(st):126;
}

static int run_pkg(const char *op,int output)
{
    return run_args(op,output,0,NULL);
}

static int package_job(char op,int output,int count,char **packages)
{
    const char *action=op=='U'?"update":op=='I'?"install":op=='R'?"remove":"upgrade";
    if(stop_services())return 61;
    child_detail->fetch=op!='R';
    int result=run_args(action,output,count,packages);
    child_detail->fetch=0;
    if(result && result!=24) child_error("apt_exit",result,0,57);
    return result;
}

#ifndef PAIR_VM
static pid_t lab_shell(int terminal,int web)
{
    pid_t p=fork();
    if (p) return p;
    if (setsid()<0 || ioctl(terminal,TIOCSCTTY,0) || dup2(terminal,0)<0 ||
        dup2(terminal,1)<0 || dup2(terminal,2)<0 || close_range(3,~0U,0) ||
        setgroups(0,NULL) || setgid(1000) || setuid(1000) || chdir("/home/lab")) _exit(125);
    umask(022);
    char prompt[]="PS1=lab@s22-A:\\w\\$ ";
    prompt[12]=read_only_session?current_slot:trial_slot;
    char *const env[]={"HOME=/home/lab","USER=lab","LOGNAME=lab","SHELL=/bin/bash",
       "LANG=C.UTF-8","TERM=xterm-256color","TZ=Asia/Seoul","PATH=/run/s4:/usr/bin:/bin:/usr/sbin:/sbin",
       prompt,web?"https_proxy=http://" SLOT_STATION ":3143":NULL,NULL};
    char *const argv[]={"bash","--noprofile","--norc","-i",NULL};
    if(recovered_trial)
        dprintf(1,"Previous session incomplete. Working from verified %c. Uncommitted trial retained separately.\n",current_slot);
    if(read_only_session)dprintf(1,"Debian %c read-only rescue. Copy out files. No changes or publication.\n",current_slot);
    else dprintf(1,"Debian %c on native_data. lab login. apt update, install, remove or upgrade. apt service nginx|cron|stop. apt rollback discards this trial.\n",trial_slot);
    execve("/bin/bash",argv,env);
    _exit(127);
}

static int request(int listener,int login,pid_t *shell,int *reply)
{
    int fd=accept4(listener,NULL,NULL,SOCK_CLOEXEC);
    if (fd<0) return 0;
    struct ucred peer;
    socklen_t size=sizeof peer;
    struct pollfd ready={fd,POLLIN,0};
    if (getsockopt(fd,SOL_SOCKET,SO_PEERCRED,&peer,&size) || size!=sizeof peer ||
        peer.uid!=1000 || poll(&ready,1,250)!=1) { close(fd);return 0; }
    int io[3]={-1,-1,-1};
    union {struct cmsghdr h; char data[CMSG_SPACE(sizeof io)];} ctrl={0};
    struct package_request req={0};
    struct iovec iov={.iov_base=&req,.iov_len=sizeof req};
    struct msghdr m={.msg_iov=&iov,.msg_iovlen=1,.msg_control=ctrl.data,.msg_controllen=sizeof ctrl};
    ssize_t n=recvmsg(fd,&m,MSG_CMSG_CLOEXEC|MSG_DONTWAIT);
    struct cmsghdr *h=CMSG_FIRSTHDR(&m);
    unsigned char status=125;
    char *packages[PKG_ARGS];
    int count=n>0?unpack_request(&req,n,packages):-1;
    char op=req.op;
    if (!life->slot_stop &&
#ifdef SERVER6
        !life->slot_heat &&
#endif
        count>=0 && !(m.msg_flags&(MSG_TRUNC|MSG_CTRUNC)) && h &&
        h->cmsg_level==SOL_SOCKET && h->cmsg_type==SCM_RIGHTS &&
        h->cmsg_len==CMSG_LEN(sizeof io) && !CMSG_NXTHDR(&m,h)) {
        memcpy(io,CMSG_DATA(h),sizeof io);
        if(read_only_session && !(login && (op=='S'||op=='Y'||op=='T'))){
            if(isatty(io[1]))dprintf(io[1],"check=read_only value=1 limit=0\n");
        } else if (login && (op=='S' || op=='H' || (op=='Y' && (recovered_trial||read_only_session))) && !*shell && isatty(io[0])) {
            pid_t p=lab_shell(io[0],op=='H');
            if(p>0 && op=='H')child_detail->fetch=2;
            if (p>0) { *shell=p; *reply=fd; fd=-1; }
        } else if(login && op=='Y' && !recovered_trial) {
            if(isatty(io[1]))dprintf(io[1],"check=previous_pending value=0 expected=1. Use a normal login.\n");
#ifdef SERVER6
        } else if(op=='V' && isatty(io[1])){
            child_detail->inspect=1;
            uint64_t until=now_ms()+SLOT_SCAN_MS+2000;
            while(child_detail->inspect && !life->slot_heat && !life->slot_stop && now_ms()<until)usleep(50000);
            if(!child_detail->inspect){
                status=notice->check[0]?1:0;
                if(!login)dprintf(io[1],"checkpoint %s file=%s check=%s measured=%lld limit=%lld skipped_sockets=%u\n",
                    status?"refused":"preflight OK",status?notice->path:".",status?notice->check:"none",
                    notice->measured,notice->limit,notice->sockets);
            }else dprintf(io[1],"check=scan_pending value=1 limit=0\n");
#endif
        } else if(login && op=='T' && isatty(io[1])) {
            status=run_pkg("status",io[1]);
        } else if(login && strchr("LlWwOP",op) && isatty(io[1])) {
            status=publication(op,io[1]);
        } else if (!login && strchr("UIRGXDCN",op) && isatty(io[1])) {
            uint64_t age=now_ms()-proof.epoch;
            if (op=='X') {
                dprintf(io[1],"Rollback requested. The previous verified slot stays selected.\n");
                child_error("rollback",1,0,57);
                status=0;
            } else if (op=='D') status=stop_services();
            else if (child_detail->fetch==2) dprintf(io[1],"check=web_login value=1 limit=0. Reconnect with s22 for apt.\n");
            else if (!life->slot_utc) dprintf(io[1],"check=utc value=0 limit=1. Start s22 watch.\n");
            else if (age>=(SLOT_SECONDS-660)*1000ULL)
                dprintf(io[1],"check=package_ms value=%llu limit=%llu\n",
                        (unsigned long long)age,(SLOT_SECONDS-660)*1000ULL);
            else if (active()) {
                if (op=='C'||op=='N') status=launch_service(op=='C',io[1]);
                else status=package_job(op,io[1],count,packages);
            }
        }
    }
    for (h=CMSG_FIRSTHDR(&m);h;h=CMSG_NXTHDR(&m,h))
        if (h->cmsg_level==SOL_SOCKET && h->cmsg_type==SCM_RIGHTS)
            for (size_t j=0;j<(h->cmsg_len-CMSG_LEN(0))/sizeof(int);j++)
                close(((int *)CMSG_DATA(h))[j]);
    if (fd>=0) {send(fd,&status,1,MSG_NOSIGNAL|MSG_DONTWAIT);close(fd);}
    return child_detail->check[0]?1:0;
}
#endif

static int session(int slot)
{
    umask(022);
    int devnull=open("/dev/null",O_RDWR|O_CLOEXEC);
    if(devnull<0 || dup2(devnull,0)<0 || dup2(devnull,1)<0 ||
#ifndef PAIR_VM
       dup2(devnull,2)<0 ||
#endif
       (devnull>2 && close(devnull)))return child_error("stdio",errno,0,31);
    if(read_only_session?unshare(CLONE_NEWNET):private_network())return child_error("private_network",errno,0,32);
    int rc=mount_view(slot);
    if (rc) {
        dprintf(2,"S4 mount_view step=%d errno=%d expected=0\n",rc,errno);
        char name[32];
        snprintf(name,sizeof name,"mount_view_%d",rc);
        return child_error(name,errno,0,40+rc);
    }
    int null=open("/dev/null",O_RDWR);
    if (null<0) return child_error("null_open",errno,0,51);
#ifdef PAIR_VM
    int output=2;
#else
    int output=null;
#endif
    int probe=run_pkg("probe",output);
    if (probe) return child_error("probe",probe,0,52);
#ifdef PAIR_VM
    if (!access("/run/s4/tree.deb",F_OK) && run_pkg("install",output)) return 53;
    if (access("/usr/bin/tree",X_OK)) return 54;
    dprintf(2,"S4_TREE_OK\n");
#else
    struct pollfd p[3]={{.fd=ingress,.events=POLLIN},{.fd=slot_listener,.events=POLLIN},
                        {.fd=broker_socket(PACKAGES),.events=POLLIN}};
    if (p[2].fd<0) return child_error("listen_packages",errno,0,55);
    if(recovered_trial)policy_id=0;
#ifdef SERVER6
    if(life->slot_heat)return child_error("cpu_drain_mc",life->slot_heat,S4_CPU_DRAIN_MC,66);
#endif
    if(policy_id && publication(policy_id,output)){
        if(child_detail->check[0])return 65;
        policy_id=0;
    }
    child_detail->ready=1;
    pid_t shell=0;
    int reply=-1;
    while (!life->slot_stop && now_ms()+300000<proof.epoch+SLOT_SECONDS*1000ULL && active()) {
#ifdef SERVER6
        if (life->slot_heat) break;
#endif
        int n=poll(p,3,250);
        if (n<0 && errno!=EINTR) return 56;
        if(n>0 && p[0].revents&POLLIN)forward_http();
        if (n>0) for (int i=1;i<3;i++) if (p[i].revents&POLLIN)
            if (request(p[i].fd,i==1,&shell,&reply)) return 57;
        int st;
        pid_t dead;
        while ((dead=waitpid(-1,&st,WNOHANG))>0) {
            if(dead==relay_pid)return child_error("relay_exit",st,0,63);
            for(int j=0;j<4;j++)if(dead==streams[j])streams[j]=0;
            for(int j=0;j<3;j++)if(dead==daemon_pid[j])return child_error("daemon_exit",st,0,64);
            if (dead==shell) {
                unsigned char result=WIFEXITED(st)?WEXITSTATUS(st):128;
                send(reply,&result,1,MSG_NOSIGNAL|MSG_DONTWAIT);
                close(reply);
                child_detail->fetch=0;
                reply=-1;
                shell=0;
            }
        }
    }
    if(stop_services()) return 61;
    child_detail->saved=policy_id;
    if (shell>0) kill(shell,SIGHUP);
    if (!active()) return 58;
#endif
    probe=run_pkg("probe",output);
    return probe?child_error("exit_probe",probe,0,59):0;
}
