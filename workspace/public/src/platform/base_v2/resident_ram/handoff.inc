/* Included only in the RAM systemd successor. The original station and
 * return owner keep their separate RAM views and the same network stack. */
static _Noreturn void resident_stop(const char *stage)
{
#ifdef STATION_VM
    dprintf(2,"RAM stop %s %d\n",stage,errno);
#endif
    life->stopped=1;
    acm_note(stage,errno);
    if (getpid()==1) park(7);
    _exit(97);
}

/* A domain-separated host-key proof. The public response has no control
 * semantics. A PC must compare its boot ID to the signed STA1 exchange. */
static int publish_host(int secret)
{
    unsigned char data[256]="RAMSSH01", mac[32];
    size_t n=0;
    if (fixed_bytes("/proc/sys/kernel/random/boot_id",data+8,37) ||
        read_small("/run/host.pub",data+45,sizeof(data)-45,&n) || n<80 ||
        read(secret,apt_key,32)!=32 || close(secret)) return 0;
    apt_mac(data,45+n,mac);
    explicit_bzero(apt_key,sizeof apt_key);
    int fd=open("/run/public/.new",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0644);
    return fd>=0 && write(fd,data,45+n)==(ssize_t)(45+n) &&
           write(fd,mac,32)==32 && !close(fd) && !rename("/run/public/.new","/run/public/host");
}

static void health_loop(int secret)
{
    while (!life->stopped && !life->returning) {
#ifdef STATION_VM
        if (life->epoch && !access("/fault.sh",F_OK)) {
            pid_t fault=fork();
            if (!fault) {
                execl("/bin/sh","sh","-e","/fault.sh",NULL);
                _exit(127);
            }
            int rc;
            if (fault<0 || waitpid(fault,&rc,0)!=fault || rc)
                resident_stop("fixture-failed");
            if (unlink("/fault.sh")) resident_stop("fixture-unlink");
        }
#endif
        uint64_t start=now_ms();
        if (!life->health && start>=103000) resident_stop("debian-timeout");
        if (!life->health && access("/run/systemd/private",F_OK)) { usleep(100000); continue; }
        pid_t child=fork();
        if (!child) {
            execl("/bin/sh","sh","-e","/probe.sh",NULL);
            _exit(127);
        }
        int status;
        if (child<0 || waitpid(child,&status,0)!=child || !WIFEXITED(status))
            resident_stop("health-child");
        if (!life->health && WEXITSTATUS(status)==10) { usleep(200000); continue; }
        if (WEXITSTATUS(status)) resident_stop("debian-failed");
        if (!life->health) {
            if (!publish_host(secret)) resident_stop("host-proof");
            acm_note("debian-ready",1);
#ifdef STATION_VM
            dprintf(2,"RAM systemd ready %lu\n",now_ms());
#endif
        }
        if (!fresh(start,now_ms(),5000)) resident_stop("probe-stale");
        life->health=start;
        usleep(1500000);
    }
    _exit(0);
}

static _Noreturn void enter_debian(void)
{
    acm_note("debian-exec",1);
    if (close_range(3,UINT_MAX,0)) resident_stop("close");
    int secret=open("/wifi.key",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if (secret<0 || mount(NULL,"/",NULL,MS_PRIVATE|MS_REC,NULL) ||
        mount("/debian","/debian",NULL,MS_BIND,NULL) ||
        mount("/dev","/debian/dev",NULL,MS_MOVE,NULL) ||
        mount("/proc","/debian/proc",NULL,MS_MOVE,NULL) ||
        mount("/sys","/debian/sys",NULL,MS_MOVE,NULL) ||
        chdir("/debian") || mount(".","/",NULL,MS_MOVE,NULL) ||
        chroot(".") || chdir("/") || clearenv() ||
        setenv("PATH","/usr/sbin:/usr/bin:/sbin:/bin",1)) resident_stop("ram-root");
    pid_t monitor=fork();
    if (monitor<0) resident_stop("monitor");
    if (!monitor) health_loop(secret);
    close(secret);
    signal(SIGPIPE,SIG_DFL);
    execl("/usr/lib/systemd/systemd","/sbin/init","--system","--unit=resident.target",NULL);
    resident_stop("systemd-exec");
}
