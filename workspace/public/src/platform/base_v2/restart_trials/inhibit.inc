/* stall1 only. Never initiate Download close to an unresolved bite.
 * Even if the coordinator disappears, the guardian retains the commitment.
 * Freeze discretionary work, including existing SSH sessions. There is
 * deliberately no watchdog reference or second control attempt here. */
static void inhibit_late_download(void)
{
    uint64_t last=life->withheld, now=now_ms();
    if (!last || fresh(last,now,14000)) return;
    life->stopped=1;
    trial_log("download_inhibited_ms",now-last,14000);
    const char *files[]={
        "/proc/1/root/sys/fs/cgroup/system.slice/cgroup.freeze",
        "/proc/1/root/sys/fs/cgroup/honey.slice/cgroup.freeze"
    };
    const char *labels[]={"freeze_system","freeze_honey"};
    for (unsigned i=0;i<2;i++) {
        int fd=open(files[i],O_WRONLY|O_CLOEXEC|O_NOFOLLOW);
        int rc=fd<0 ? -errno : write(fd,"1",1)==1 ? 1 : -errno;
        if (fd>=0) close(fd);
        trial_log(labels[i],rc,1);
    }
    /* An expiry is expected at +32 s, never assumed. At +38 s the owner
     * remains pending for human recovery. No retry, close or rearm. */
    while (now_ms()<last+38000) usleep(100000);
    trial_log("bite_unproved_ms",now_ms()-last,38000);
    for (;;) pause();
}
