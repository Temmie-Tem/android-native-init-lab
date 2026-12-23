/* Include after helper(), before the service coordinator. Never own a
 * watchdog fd. Do not put counter reads, module loading or waitpid on
 * the health path. A missing authenticated record means no result. */
#include "observe.inc"

static void s1_worker(pid_t parent)
{
    helper(parent);
    while (!life->epoch && !life->failed && !life->stopped && !life->returning &&
           now_ms()<105000) usleep(50000);
    if (!life->epoch || !life->armed || !life->permitted || life->failed ||
        life->stopped || life->returning || now_ms()>=105000) _exit(1);
    acm_note("s1-start",1);
    signal(SIGALRM,SIG_DFL);
    alarm(16);
    _exit(ro_observe());
}
