/* Isolated prototype. The bound clock and both absolute timers are local.
 * PID 1 names its coordinator child once on a pre-fork private socket pair.
 * Only that child can request the single transition. It supplies no times. */
#include "guard.h"
int soak_channel=-1;
static int guard_channel=-1;
static int command_from(int fd, void *buf, size_t size, pid_t pid)
{
    struct iovec v={.iov_base=buf,.iov_len=size};
    union { struct cmsghdr aligned; char b[CMSG_SPACE(sizeof(struct ucred))]; } u={0};
    struct msghdr m={.msg_iov=&v,.msg_iovlen=1,.msg_control=u.b,.msg_controllen=sizeof(u.b)};
    if (recvmsg(fd,&m,MSG_DONTWAIT)!=(ssize_t)size || (m.msg_flags&(MSG_TRUNC|MSG_CTRUNC))) return 0;
    struct cmsghdr *c=CMSG_FIRSTHDR(&m);
    if (!c || c->cmsg_level!=SOL_SOCKET || c->cmsg_type!=SCM_CREDENTIALS ||
        c->cmsg_len!=CMSG_LEN(sizeof(struct ucred)) || CMSG_NXTHDR(&m,c)) return 0;
    struct ucred peer;
    memcpy(&peer,CMSG_DATA(c),sizeof(peer));
    return peer.pid==pid && peer.uid==0;
}

static void return_owner(int ready_fd)
{
    if (unshare(CLONE_NEWNS) || mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL)) _exit(70);
    sigset_t blocked;
    sigfillset(&blocked);
    if (sigprocmask(SIG_SETMASK,&blocked,NULL)) _exit(71);
    int fd=socket(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    struct sockaddr_un addr={.sun_family=AF_UNIX,.sun_path=RETURN_SOCKET};
    struct deadline_pair arms={0};
    int one=1, observer=-1;
    if (fd<0 || setsockopt(fd,SOL_SOCKET,SO_PASSCRED,&one,sizeof(one)) ||
        setsockopt(guard_channel,SOL_SOCKET,SO_PASSCRED,&one,sizeof(one)) ||
        bind(fd,(struct sockaddr *)&addr,sizeof(addr)) ||
        !start_pair(&arms,SOAK_EARLY_MS*NS_MS,M4_FALLBACK_MS*NS_MS) ||
        write(ready_fd,"Y",1)!=1) _exit(72);
    close(ready_fd);
    pid_t coordinator=0;
    int phase_b=0, active=0;
    uint64_t limit=SOAK_EARLY_MS;
    for (;;) {
        int timer=active?arms.late:arms.early;
        if (now_ms()>=limit || (!active && now_ms()>=165000) ||
            (active && !sample_current(&observer,timer))) break;
        struct pollfd f[]={{timer,POLLIN,0},{fd,POLLIN,0},{guard_channel,POLLIN,0}};
        int rc=poll(f,3,1000);
        if (rc<0 && errno==EINTR) continue;
        if (rc<0 || f[0].revents || now_ms()>=limit) break;
        if (f[1].revents) {
            char op;
            if (f[1].revents!=POLLIN || !command_from(fd,&op,1,1)) break;
            if (!phase_b && op=='B') {phase_b=1;continue;}
            break; /* D, duplicate or malformed phase always ends the trial. */
        }
        if (!f[2].revents) continue;
        /* A pre-switch STOP closes the coordinator side before PID 1 seals
         * the disk. Revoke the transition permanently and keep the original
         * alarm, startup limit and PID 1 channel during orderly teardown. */
        if (active || f[2].revents!=POLLIN || now_ms()>=120000) goto retire;
        if (!coordinator) {
            if (!command_from(guard_channel,&coordinator,sizeof(coordinator),1) || coordinator<=1) goto retire;
            continue;
        }
        char op;
        if (!phase_b || !command_from(guard_channel,&op,1,coordinator) || op!='L' ||
            !sample_current(&observer,timer) || now_ms()>=120000) goto retire;
        if (!arm_shadow(&arms) || !verify_shadow(&arms) || !switch_pair(&arms)) break;
        limit=M4_FALLBACK_MS;
        active=1;
        if (now_ms()>=120000 || send(guard_channel,"Y",1,MSG_NOSIGNAL|MSG_DONTWAIT)!=1) break;
#ifdef BACKUP_VM
        dprintf(2,"S12 timers switched ms=%llu limit=%llu\n",
                (unsigned long long)now_ms(),(unsigned long long)limit);
#endif
retire:
        close(guard_channel); guard_channel=-1;
    }
    if (observer>=0) close(observer);
    close(fd);
    if (now_ms()>=limit+5000 || !recovery_platform_ready() || now_ms()>=limit+5000) _exit(73);
    syscall(SYS_reboot,LINUX_REBOOT_MAGIC1,LINUX_REBOOT_MAGIC2,LINUX_REBOOT_CMD_RESTART2,"download");
    _exit(74);
}
