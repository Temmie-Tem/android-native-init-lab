/* One anonymous page per boot. No event here permits work, a reset or a ping.
 * Reserve the last 150 ms for observing the commit, never for another omission. */
#include <stdatomic.h>
#include <sys/mman.h>
_Static_assert(ATOMIC_INT_LOCK_FREE==2, "shared state must be lock-free");
enum { LOSS_IDLE, LOSS_ARMING, LOSS_ARMED, LOSS_CHECKING, LOSS_DROPPED,
       LOSS_ABORTED, LOSS_UNKNOWN };
struct loss_window { _Atomic unsigned stage; uint64_t start; };
static struct loss_window *loss_window;
static _Atomic unsigned *loss_stage;

static int loss_prepare(void)
{
    if (loss_stage) return 0;
    void *p=mmap(NULL,sizeof(*loss_window),PROT_READ|PROT_WRITE,
                 MAP_SHARED|MAP_ANONYMOUS,-1,0);
    if (p==MAP_FAILED) return 0;
    loss_window=p;
    loss_stage=&loss_window->stage;
    atomic_init(loss_stage,LOSS_IDLE);
    return 1;
}

static int loss_commit(void)
{
    unsigned expected=LOSS_ARMED;
    if (!atomic_compare_exchange_strong(loss_stage,&expected,LOSS_CHECKING)) return 0;
    uint64_t now=now_ms(), start=loss_window->start;
    unsigned next=now>=start && now-start<1650 ? LOSS_DROPPED : LOSS_ABORTED;
    expected=LOSS_CHECKING;
    return atomic_compare_exchange_strong(loss_stage,&expected,next) && next==LOSS_DROPPED;
}

/* Exactly one controller. If the observer crossed our final look, record
 * uncertainty, never issue a late DONE or retroactively certify cancellation. */
static void loss_cancel(void)
{
    unsigned state=atomic_load(loss_stage);
    while (state==LOSS_ARMED || state==LOSS_CHECKING || state==LOSS_DROPPED) {
        unsigned next=state==LOSS_DROPPED ? LOSS_UNKNOWN : LOSS_ABORTED;
        if (atomic_compare_exchange_strong(loss_stage,&state,next)) return;
    }
}

int loss_after_seal(void)
{
    uint64_t start=now_ms();
    unsigned expected=LOSS_IDLE;
    if (!loss_stage || start<165000 || start>=775000 ||
        !atomic_compare_exchange_strong(loss_stage,&expected,LOSS_ARMING)) return 0;
    loss_window->start=start;
    atomic_store(loss_stage,LOSS_ARMED);
    for (;;) {
        unsigned state=atomic_load(loss_stage);
        uint64_t now=now_ms();
        if (now<start || now-start>=1800 || state==LOSS_ABORTED) break;
        if (state==LOSS_DROPPED) return 1;
        if (usleep(5000) && errno!=EINTR) break;
    }
    loss_cancel();
    return 0;
}
