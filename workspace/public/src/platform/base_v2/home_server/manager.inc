/* A child of the station's storage owner. No watchdog API or block fds. */
static volatile sig_atomic_t stopping;
static void stop(int unused){stopping=1;}

static void ip(const char *action, const char *router, const char *device)
{
    pid_t pid=fork();
    if (!pid) {
        execl("/network/busybox","busybox","ip","route",action,"default","via",router,"dev",device,NULL);
        _exit(127);
    }
    successful(pid);
}

static void route(void)
{
    network=handle("/proc/self/ns/net",O_RDONLY);
    EQ(unshare(CLONE_NEWNET),0);
    peer_ns=handle("/proc/self/ns/net",O_RDONLY);
    EQ(setns(network,CLONE_NEWNET),0);
    veth_pair();
    configure("s7net",RAM_IP);
    EQ(setns(peer_ns,CLONE_NEWNET),0);
    configure("peer0",DISK_IP);
    pid_t p=fork();
    if (!p) {
        execl("/network/busybox","busybox","ip","link","set","lo","up",NULL);
        _exit(127);
    }
    successful(p);
    ip("replace",DISK_ROUTER,"peer0");
    EQ(setns(network,CLONE_NEWNET),0);
    ip("replace",HOME_ROUTER,"wlan0");
    put("/proc/sys/net/ipv4/ip_forward","1");
}

int main(void)
{
    if (getpid()==1 || getuid()!=0) return 2;
    signal(SIGTERM,stop);
    signal(SIGPIPE,SIG_IGN);
    EQ(prctl(PR_SET_CHILD_SUBREAPER,1),0);
    EQ(unshare(CLONE_NEWNS),0);
    mountfs(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL);
    dir("/dev/pts");
    mountfs("devpts","/dev/pts","devpts",0,"newinstance,max=64,ptmxmode=0666,mode=0620");
    device("/dev/pts/ptmx","/run/mux");
    mountfs("/run/mux","/dev/ptmx",NULL,MS_BIND,NULL);
    namespaces();
    route();
    delegate();
    int master,slave,report[2],status;
    char tty[96];
    EQ(openpty(&master,&slave,tty,NULL,NULL),0);
    EQ(pipe2(report,O_CLOEXEC),0);
    pid_t start=fork();
    if (!start) launch(report[1],slave,tty,"board");
    successful(start);
    pid_t pid;
    close(report[1]);
    EQ(read(report[0],&pid,sizeof pid),sizeof pid);
    close(report[0]);
    close(slave);
    /* Test one fixed entry on the pinned guest tmpfs, never open it or
     * accept any bytes from C. The marker is advisory, not authority. */
    char rundir[64];
    snprintf(rundir,sizeof rundir,"/proc/%d/root/run",pid);
    int guest_run=-1,noted=0;
    uint64_t until=0;
    while (1) {
        if (!noted) {
            if (guest_run<0) guest_run=open(rundir,O_DIRECTORY|O_PATH|O_NOFOLLOW|O_CLOEXEC);
            struct stat st;
            if (guest_run>=0 && !fstatat(guest_run,"repair-needed",&st,AT_SYMLINK_NOFOLLOW)) {
                close(handle("/debian/slot/repair-needed",O_WRONLY|O_CREAT));
                noted=1;
#ifdef S7_DIAGNOSTIC_VM
                dprintf(2,"RAM_DPKG_PENDING\n");
#endif
            }
            /* Before pivot_root this may still be the wrong /run. */
            if (guest_run>=0) {close(guest_run);guest_run=-1;}
        }
        if (stopping && !until) {
            if (kill(pid,SIGRTMIN+3) && errno!=ESRCH) return 5;
            until=ms()+20000;
        }
        pid_t got=waitpid(pid,&status,WNOHANG);
        if (got==pid) break;
        if (got<0 && errno!=EINTR) return 6;
        if (until && ms()>=until) {
            put(JOB("/cgroup.kill"),"1");
            EQ(waitpid(pid,&status,0),pid);
            break;
        }
        char line[4096];
        struct pollfd watch={master,POLLIN,0};
        if (poll(&watch,1,100)>0 && (watch.revents&POLLIN)) {
            /* Discard untrusted console output. No station commands. */
            ssize_t n=read(master,line,sizeof line);
            if (n<0 && errno!=EIO && errno!=EINTR) return 7;
            if (n<=0) usleep(50000);
#ifdef S7_DIAGNOSTIC_VM
            if (n>0) {
                OK(write(2,line,n)==n);
                if (memmem(line,n,"Unpacking tree",14) && (!access("/heat-apt",F_OK) || !access("/withdraw-apt",F_OK)))
                    close(handle("/heat-unpack",O_WRONLY|O_CREAT));
            }
#endif
        } else if (watch.revents) usleep(50000);
    }
    put(JOB("/cgroup.kill"),"1");
    char events[256];
    for (int i=0;i<100;i++) {
        get(JOB("/cgroup.events"),events,sizeof events);
        if (strstr(events,"populated 0")) return stopping && !status?0:8;
        usleep(50000);
    }
    return 9;
}
