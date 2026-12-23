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
    snprintf(path,sizeof path,"%s/" PUBLISHED "/A",L2_ROOT);
    /* An fd opened by the parent still points into its mount namespace.
     * Resolve the target again inside this namespace and compare inodes. */
    if (mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL) || fstat(dir,&held) || chdir(path) ||
        stat(".",&current) || held.st_dev!=current.st_dev || held.st_ino!=current.st_ino ||
        close(dir) || mount(".",".",NULL,MS_BIND,NULL)) return 1;
    if (chdir(path) || mount(NULL,".",NULL,MS_REMOUNT|MS_BIND|MS_NOSUID|MS_NODEV|MS_NOATIME,NULL)) return 2;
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
    if (mkdir("run/s4",0755) || mount("/s4","run/s4",NULL,MS_BIND,NULL) ||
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
    if (fd<0 && errno==ENOENT) fd=slot_file(AT_FDCWD,helper,O_CREAT|O_EXCL|O_WRONLY);
    struct stat st;
    if (fd<0 || fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_size || st.st_nlink!=1 ||
        st.st_uid || close(fd) || mount("/s4/policy-rc.d",helper,NULL,MS_BIND,NULL) ||
        mount(NULL,helper,NULL,MS_REMOUNT|MS_BIND|MS_RDONLY|safe,NULL)) return 8;
    if (chroot(".") || chdir("/") || clearenv() || prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)) return 9;
    for (int i=0;i<=CAP_LAST_CAP;i++) {
        if (i==CAP_CHOWN || i==CAP_DAC_OVERRIDE || i==CAP_FOWNER || i==CAP_FSETID ||
            i==CAP_SETGID || i==CAP_SETUID || i==CAP_SYS_CHROOT) continue;
        if (prctl(PR_CAPBSET_DROP,i,0,0,0) && errno!=EINVAL) return 10;
    }
    return 0;
}

static int run_pkg(const char *op,int output)
{
    pid_t p=fork();
    if (!p) {
        int null=open("/dev/null",O_RDONLY);
        if (null<0 || dup2(null,0)<0 || dup2(output,1)<0 || dup2(output,2)<0 ||
            close_range(3,~0U,0)) _exit(125);
        alarm(180);
        execl("/bin/bash","bash","/run/s4/inside",op,NULL);
        _exit(127);
    }
    int st;
    return p>0 && waitpid(p,&st,0)==p && WIFEXITED(st)?WEXITSTATUS(st):126;
}

#ifndef PAIR_VM
static pid_t lab_shell(int terminal)
{
    pid_t p=fork();
    if (p) return p;
    if (setsid()<0 || ioctl(terminal,TIOCSCTTY,0) || dup2(terminal,0)<0 ||
        dup2(terminal,1)<0 || dup2(terminal,2)<0 || close_range(3,~0U,0) ||
        setgroups(0,NULL) || setgid(1000) || setuid(1000) || chdir("/home/lab")) _exit(125);
    umask(022);
    char *const env[]={"HOME=/home/lab","USER=lab","LOGNAME=lab","SHELL=/bin/bash",
       "LANG=C.UTF-8","TERM=xterm-256color","TZ=Asia/Seoul","PATH=/run/s4:/usr/bin:/bin:/usr/sbin:/sbin",
       "PS1=lab@s22-A:\\w\\$ ",NULL};
    char *const argv[]={"bash","--noprofile","--norc","-i",NULL};
    dprintf(1,"Debian A on native_data. lab login. apt update | apt install tree. RAM owns services.\n");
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
    char op=0;
    struct iovec iov={.iov_base=&op,.iov_len=1};
    struct msghdr m={.msg_iov=&iov,.msg_iovlen=1,.msg_control=ctrl.data,.msg_controllen=sizeof ctrl};
    ssize_t n=recvmsg(fd,&m,MSG_CMSG_CLOEXEC|MSG_DONTWAIT);
    struct cmsghdr *h=CMSG_FIRSTHDR(&m);
    unsigned char status=125;
    if (!life->slot_stop && n==1 && !(m.msg_flags&(MSG_TRUNC|MSG_CTRUNC)) && h &&
        h->cmsg_level==SOL_SOCKET && h->cmsg_type==SCM_RIGHTS &&
        h->cmsg_len==CMSG_LEN(sizeof io) && !CMSG_NXTHDR(&m,h)) {
        memcpy(io,CMSG_DATA(h),sizeof io);
        if (login && op=='S' && !*shell && isatty(io[0])) {
            pid_t p=lab_shell(io[0]);
            if (p>0) { *shell=p; *reply=fd; fd=-1; }
        } else if (!login && (op=='U'||op=='T') && isatty(io[1])) {
            if (!life->slot_utc) dprintf(io[1],"Clock pending. Start s22 watch on the station.\n");
            else if (now_ms()+480000>=proof.epoch+SLOT_SECONDS*1000ULL)
                dprintf(io[1],"Package window closed for return.\n");
            else if (active()) {
                status=run_pkg(op=='U'?"update":"install",io[1]);
                if (status) child_error("apt_exit",status,0,57);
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
    int rc=mount_view(slot);
    if (rc) {
        dprintf(2,"S4 mount_view step=%d errno=%d expected=0\n",rc,errno);
        char name[32];
        snprintf(name,sizeof name,"mount_view_%d",rc);
        return child_error(name,errno,0,40+rc);
    }
    int null=open("/dev/null",O_RDWR);
    if (null<0) return 51;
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
    struct pollfd p[2]={{.fd=slot_listener,.events=POLLIN},
                        {.fd=broker_socket(PACKAGES),.events=POLLIN}};
    if (p[1].fd<0) return 55;
    pid_t shell=0;
    int reply=-1;
    while (!life->slot_stop && now_ms()+300000<proof.epoch+SLOT_SECONDS*1000ULL && active()) {
        int n=poll(p,2,250);
        if (n<0 && errno!=EINTR) return 56;
        if (n>0) for (int i=0;i<2;i++) if (p[i].revents&POLLIN)
            if (request(p[i].fd,i==0,&shell,&reply)) return 57;
        int st;
        pid_t dead;
        while ((dead=waitpid(-1,&st,WNOHANG))>0) {
            if (dead==shell) {
                unsigned char result=WIFEXITED(st)?WEXITSTATUS(st):128;
                send(reply,&result,1,MSG_NOSIGNAL|MSG_DONTWAIT);
                close(reply);
                reply=-1;
                shell=0;
            }
        }
    }
    if (shell>0) kill(shell,SIGHUP);
    if (!active()) return 58;
#endif
    probe=run_pkg("probe",output);
    return probe?child_error("exit_probe",probe,0,59):0;
}
