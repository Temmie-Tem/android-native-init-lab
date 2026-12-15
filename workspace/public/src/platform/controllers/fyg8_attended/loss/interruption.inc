/* One FYG8 observer-side loss after the installed service is sealed and
 * the coordinator verifies the watchdog is disabled. This page is never
 * a permission for work or return. All original deadlines stand. */
#include <stdatomic.h>
#include <sys/mman.h>
_Static_assert(ATOMIC_INT_LOCK_FREE == 2, "requires lock-free process-shared state");
enum { LOSS_IDLE, LOSS_ARMED, LOSS_DROPPED, LOSS_ABORTED };
static _Atomic unsigned *loss_stage;

static int loss_prepare(void)
{
    if (loss_stage) return 0;
    void *p = mmap(NULL, sizeof(*loss_stage), PROT_READ|PROT_WRITE,
                   MAP_SHARED|MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) return 0;
    loss_stage = p;
    atomic_init(loss_stage, LOSS_IDLE);
    return 1;
}

static int loss_commit(void)
{
    unsigned expected = LOSS_ARMED;
    return atomic_compare_exchange_strong(loss_stage, &expected, LOSS_DROPPED);
}

int loss_after_seal(void)
{
    uint64_t start = now_ms();
    unsigned expected = LOSS_IDLE;
    if (!loss_stage || start < 165000 || start >= 775000 ||
        !atomic_compare_exchange_strong(loss_stage, &expected, LOSS_ARMED)) return 0;
    for (;;) {
        uint64_t now = now_ms();
        if (now < start || now-start >= 1800) break;
        if (atomic_load(loss_stage) == LOSS_DROPPED) return 1;
        if (usleep(5000)) break;
    }
    expected = LOSS_ARMED;
    (void)atomic_compare_exchange_strong(loss_stage, &expected, LOSS_ABORTED);
    return 0;
}
