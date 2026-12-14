/* H0, fixed short profile. completed_ms is a separate, read-only atomic
 * attribute. Reading it must never trigger the ADC or acquire sample_lock. */
static int fresh_completion(const char *buf, size_t length, uint64_t now)
{
    if (!length || length > 21 || buf[length-1] != '\n' ||
        buf[0] < '1' || buf[0] > '9' || now == UINT64_MAX) return 0;
    uint64_t stamp = 0;
    for (size_t i=0; i+1<length; ++i) {
        if (buf[i] < '0' || buf[i] > '9') return 0;
        unsigned digit = buf[i] - '0';
        if (stamp > (UINT64_MAX - digit)/10) return 0;
        stamp = stamp*10 + digit;
    }
    return stamp >= 60000 && stamp <= now && now-stamp < 90000;
}

/* Keep sysfs outside the return owner's timer path as well. One private
 * socket, at most one outstanding read. A late reply is never retried. */
static void observe_completions(int fd, pid_t parent)
{
    if (prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent ||
        dup2(fd,3)!=3 || close_range(4,UINT_MAX,0) || close_range(0,2,0)) _exit(81);
    for (;;) {
        char request, buf[32];
        ssize_t n = recv(3,&request,1,MSG_TRUNC);
        if (!n) _exit(0);
        if (n!=1 || request!='T') _exit(82);
        int f = open("/sys/module/pc_service_power/completed_ms",
                     O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
        if (f<0) _exit(83);
        n = read(f,buf,sizeof(buf));
        if (close(f) || n<=0 || n>21 ||
            send(3,buf,n,MSG_DONTWAIT|MSG_NOSIGNAL)!=n) _exit(84);
    }
}

static int sample_current(int *channel, int timer)
{
    uint64_t before = now_ms();
    if (before < 165000) return 1;
    if (before >= M4_FALLBACK_MS) return 0;
    if (*channel<0) {
        int pair[2];
        if (socketpair(AF_UNIX,SOCK_SEQPACKET | SOCK_CLOEXEC,0,pair)) return 0;
        pid_t parent = getpid(), child = fork();
        if (!child) observe_completions(pair[1],parent);
        close(pair[1]);
        if (child<0) { close(pair[0]); return 0; }
        *channel=pair[0];
    }
    if (send(*channel,"T",1,MSG_DONTWAIT|MSG_NOSIGNAL)!=1) return 0;
    uint64_t now = now_ms();
    if (now<before || now-before>=1000 || now>=M4_FALLBACK_MS) return 0;
    struct pollfd p[2]={{timer,POLLIN,0},{*channel,POLLIN,0}};
    if (poll(p,2,(int)(1000-(now-before)))!=1 || p[0].revents ||
        p[1].revents!=POLLIN) return 0;
    char buf[32];
    ssize_t n = recv(*channel,buf,sizeof(buf),MSG_DONTWAIT|MSG_TRUNC);
    uint64_t after = now_ms();
    return n>0 && n<=21 && after>=now && after-before<1000 &&
           after<M4_FALLBACK_MS && fresh_completion(buf,(size_t)n,after);
}
