/* Only PID 1 feeds before takeover. A completed bootstrap step earns at
 * most one ping. A live PID, poll timeout or guardian earns none. */
enum { BOOTSTRAP, REQUESTED, RELEASED, TAKEN };
static int boot_fd=-1, take_socket=-1;
static uint64_t released_at;

static int early_safe(void)
{
    return guardian_alive() && !life->stopped && !life->failed && !life->done &&
           now_ms()<105000;
}

/* Move the open file description, never reopen. Across fork the only
 * reference is queued towards PID 1. Across takeover the coordinator
 * may recvmsg only AFTER PID 1 has closed and published RELEASED. */
static void queue_watchdog(int sock)
{
    struct iovec io={&last_feed,sizeof last_feed};
    union { struct cmsghdr align; char bytes[CMSG_SPACE(sizeof(int))]; } buf={0};
    struct msghdr msg={.msg_iov=&io,.msg_iovlen=1,
                        .msg_control=buf.bytes,.msg_controllen=sizeof buf.bytes};
    struct cmsghdr *c=CMSG_FIRSTHDR(&msg);
    c->cmsg_level=SOL_SOCKET;
    c->cmsg_type=SCM_RIGHTS;
    c->cmsg_len=CMSG_LEN(sizeof(int));
    memcpy(CMSG_DATA(c),&boot_fd,sizeof boot_fd);
    if (boot_fd<0 || sendmsg(sock,&msg,MSG_DONTWAIT|MSG_NOSIGNAL)!=sizeof last_feed ||
        close(boot_fd)) stop_armed(73);
    boot_fd=-1;
}

static int receive_watchdog(int sock, uint64_t *previous)
{
    struct iovec io={previous,sizeof *previous};
    union { struct cmsghdr align; char bytes[CMSG_SPACE(sizeof(int))]; } buf={0};
    struct msghdr msg={.msg_iov=&io,.msg_iovlen=1,
                        .msg_control=buf.bytes,.msg_controllen=sizeof buf.bytes};
    if (recvmsg(sock,&msg,MSG_DONTWAIT|MSG_CMSG_CLOEXEC)!=sizeof *previous ||
        (msg.msg_flags&(MSG_TRUNC|MSG_CTRUNC))) stop_armed(74);
    struct cmsghdr *c=CMSG_FIRSTHDR(&msg);
    if (!c || c->cmsg_level!=SOL_SOCKET || c->cmsg_type!=SCM_RIGHTS ||
        c->cmsg_len!=CMSG_LEN(sizeof(int)) || CMSG_NXTHDR(&msg,c)) stop_armed(75);
    int fd;
    memcpy(&fd,CMSG_DATA(c),sizeof fd);
    if (fd<3 || !early_safe() || !in_window(*previous,now_ms())) stop_armed(76);
    return fd;
}

static int begin_watchdog(void)
{
    if (getpid()!=1 || !early_safe() || !recovery_platform_ready()) return 0;
    boot_fd=arm_watchdog();
    if (boot_fd<0 || !read_state(-1,ACTIVE,0,last_feed,last_feed)) return 0;
    acm_note("wdt-armed-ms",now_ms());
    return 1;
}

static void progressed(void)
{
    life->progress_ms=now_ms();
}

/* The only intentional idle intervals are the absolute station and
 * gauge start floors. Split those waits, never a peer or module wait.
 * Do not bank credit or catch up missed periods after descheduling. */
static int bootstrap_wait(uint64_t end, pid_t wire, pid_t ssh)
{
    for (;;) {
        if (!early_safe() || (wire>0 && (!life->permitted || waitpid(wire,NULL,WNOHANG) ||
                                       waitpid(ssh,NULL,WNOHANG)))) return 0;
        uint64_t now=now_ms();
        progressed();
        if (now>=end) return 1;
        uint64_t due=now+5000<end ? now+5000 : end;
        struct timespec ts={due/1000,(due%1000)*1000000};
        if (clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&ts,NULL)) return 0;
    }
}

static int boot_tick(int sock)
{
    int phase=life->handover;
    if (phase==TAKEN) return 1;
    if (!early_safe()) return 0;
    uint64_t progress=life->progress_ms, now=now_ms();
    if (phase==RELEASED) return fresh(released_at,now,1200);
    if (boot_fd<0 || !in_window(last_feed,now)) return 0;
    if (phase==REQUESTED) {
        released_at=now;
        queue_watchdog(sock);
        life->handover=RELEASED;
        return 1;
    }
    if (progress<=last_feed || !fresh(progress,now,500)) return 1;
    int zero=0;
    if (ioctl(boot_fd,WDIOC_KEEPALIVE,&zero) ||
        !read_state(-1,ACTIVE,0,last_feed,now)) return 0;
    last_feed=now;
    return 1;
}

static int take_watchdog(const struct meter *m, uint64_t *previous)
{
    if (take_socket<0 || life->handover!=BOOTSTRAP || !early_safe() ||
        get_nprocs()!=8 || !within_limits(m,NULL)) return -1;
    uint64_t sent=now_ms();
    life->handover=REQUESTED;
    while (life->handover==REQUESTED && fresh(sent,now_ms(),1200))
        usleep(1000);
    if (life->handover!=RELEASED || !fresh(sent,now_ms(),1200)) return -1;
    int fd=receive_watchdog(take_socket,previous);
    if (close(take_socket) || !within_limits(m,NULL)) stop_armed(77);
    return fd;
}
