/* Deterministic cut points plus independent shared-memory worker cancellation.
 * Host-only. No device/sensor or communication to a target. */
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>
static uint64_t ms;
static int when, pause_at, signal_at, decided;
static uint64_t now_ms(void){return 280000+ms;}
static int wait_tick(unsigned);
#define usleep wait_tick
#include "eligibility.inc"
#undef usleep
static int wait_tick(unsigned n)
{
    int start=ms,end=start+n/1000;
    if (start==pause_at) end=1810;
    if(start<when && when<=end){
        ms=when;decided=loss_commit();
    }
    ms=end;
    if(start==signal_at){errno=EINTR;return -1;}
    return 0;
}
int main(void)
{
    assert(loss_prepare());
    unsigned cases=0;
    for (when=1600;when<=1850;++when)
        for(int i=0;i<3;i++){
            atomic_store(loss_stage,LOSS_IDLE);
            ms=0; decided=0; pause_at=i==1?1595:-1; signal_at=i==2?1600:-1;
            int ok=loss_after_seal();
            unsigned st=atomic_load(loss_stage);
            assert(!loss_commit() && !loss_after_seal());
            assert(!decided || when<1650);
            assert(!ok || (ms<1800 && st==LOSS_DROPPED && decided));
            assert(ok || st==(decided?LOSS_UNKNOWN:LOSS_ABORTED));
            assert(ok==(when<1650 && i!=1));
            ++cases;
        }
    for (int i=0;i<48;i++){
        loss_window->start=280000;
        ms=1600+i*5;
        atomic_store(loss_stage,LOSS_ARMED);
        pid_t p=fork();assert(p>=0);
        if(!p)_exit(loss_commit()?41:42);
        if(i%2==0)loss_cancel();
        int status;
        assert(waitpid(p,&status,0)==p && WIFEXITED(status));
        loss_cancel();
        assert(WEXITSTATUS(status)==41 || WEXITSTATUS(status)==42);
        assert(WEXITSTATUS(status)!=41 || ms<1650);
        assert(atomic_load(loss_stage)==(WEXITSTATUS(status)==41?LOSS_UNKNOWN:LOSS_ABORTED));
        assert(!loss_commit());
    }
    printf("%u synthetic cut points and 48 process races passed\n",cases);
}
