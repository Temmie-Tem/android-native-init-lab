/* Called by PID 1, which has no watchdog descriptor. Do not block the
 * station, meter, watchdog or return owner on allocation or verification. */
static void rdx_tick(void)
{
    static pid_t worker;
    uint64_t epoch=life->epoch, now=now_ms();
    if (worker>0) {
        int status;
        if (waitpid(worker,&status,WNOHANG)==worker) {
            worker=-1;
            if (!WIFEXITED(status) || WEXITSTATUS(status)) life->failed=1;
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
            acm_note("rdx-skip",1);
            _exit(0);
        }
        acm_note("rdx-load",1);
        int err=load_once("/rdx_pages.ko") ? errno : 0;
        acm_note("rdx-return",err);
        _exit(err ? 1 : 0);
    }
    if (worker<0) acm_note("rdx-fork-error",errno);
}
