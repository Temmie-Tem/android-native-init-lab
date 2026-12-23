/* Image C. Same place, start window and health checks as late.inc in image B.
 * The helper sleeps inside module init while the pages are held. PID 1 only
 * polls it. The return owner never waits for it. A result code from the module
 * is logged and the station keeps running, so a mismatch is still observed for
 * the rest of the run. A helper that dies from a signal (a kernel oops on a
 * refused load ends it that way) requests the normal early return. */
#ifndef HOLD_ARGS
#define HOLD_ARGS ""
#endif
static void hold_tick(void)
{
    static pid_t worker;
    uint64_t epoch=life->epoch, now=now_ms();
    if (worker>0) {
        int status;
        if (waitpid(worker,&status,WNOHANG)==worker) {
            worker=-1;
            acm_note("hold-exit",status);
            if (!WIFEXITED(status)) life->failed=1;
        }
        return;
    }
    if (worker || !epoch || now<epoch+75000) return;
    worker=fork();
    if (!worker) {
        helper(1);
        now=now_ms();
        if (!life->armed || !life->permitted || life->done || life->failed ||
            life->stopped || life->returning || life->epoch!=epoch ||
            now>=epoch+80000 || !contacts_live(now) || life->usb<=epoch ||
            !fresh(life->last_cpu,now,750) || !fresh(life->last_ping,now,15000) ||
            !fresh(life->gauge_end,now,35000)) {
            acm_note("hold-skip",1);
            _exit(0);
        }
        acm_note("hold-load",1);
        int f=open("/hold_pages.ko",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
        int err=f<0 || syscall(SYS_finit_module,f,HOLD_ARGS,0) ? errno : 0;
        acm_note("hold-return",err);
        _exit(err ? 1 : 0);
    }
    if (worker<0) acm_note("hold-fork-error",errno);
}
