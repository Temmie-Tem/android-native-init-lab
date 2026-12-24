/* Compile the real pre-handoff checks in both configurations. No devices,
 * sleeps or reboot calls. An attempted pause is a terminal test event. */
#include <assert.h>
#include <errno.h>
#include <setjmp.h>
#include <stdint.h>
#include <string.h>

static jmp_buf result;
static int trial_route, healthy, guardian, freezes;
static uint64_t tick;
static struct {
    uint64_t last_ping, usb, withheld, neutral;
    int slot60, head, panel_bytes, stopped;
} state, *life = &state;

struct meter { int unused; };
static uint64_t now_ms(void) { return tick; }
static int guardian_alive(void) { return guardian; }
static int within_limits(const struct meter *m, uint64_t *now)
{
    (void)m;
    *now = tick;
    return healthy;
}

#define S4_TEST(test, ...) (test)
#define s4_expect(test, name) (test)
#define s4_due(name, now, start, limit) ((now)-(start)>=(limit))
#define s4_fresh(name, old, now, limit) ((now)>=(old) && (now)-(old)<(limit))
#define stop_armed(code) longjmp(result, code)
#define trial_log(...) ((void)0)
#define pause() longjmp(result, 1)
#include "action.inc"

#if TRIAL_STALL
/* Intercept the freeze requests too, including all filesystem operations. */
#undef trial_log
#define trial_log(name, value, limit) ((void)(name), (void)(value), (void)(limit))
#define fresh(old, now, limit) s4_fresh("", old, now, limit)
#define open(path, flags) (assert(strstr((path), "cgroup.freeze")), 3)
#define close(fd) ((void)(fd))
#define write(fd, data, n) (assert((fd)==3 && !strcmp((data),"1")), ++freezes, (n))
#define usleep(us) (tick += (us)/1000)
#include "inhibit.inc"
#endif

static int effect(void)
{
    int rc = setjmp(result);
    if (rc) return rc;
    trial_after_feed(1000, NULL);
    return 0;
}

int main(void)
{
    for (int i=0; i<12; ++i) {
        tick = 76000;
        memset(life, 0, sizeof state);
        trial_route = guardian = healthy = 1;
        life->usb = 1001;
        life->panel_bytes = life->slot60 = 1;
        life->head = 3;
        switch (i) {
        case 0: trial_route = 0; break;
        case 1: tick--; break;
        case 2: tick = 83000; break;
        case 3: life->slot60 = 0; break;
        case 4: life->usb = 1000; break;
        case 5: life->head--; break;
        case 6: life->panel_bytes = 0; break;
        case 7: healthy = 0; break;
        case 8: guardian = 0; break;
        case 9: break; /* stale final feed */
        case 10: tick = 82999; break;
        case 11: break; /* first eligible millisecond */
        }
        life->last_ping = tick - (i==9 ? 1000 : 999);
        int eligible = i>=10;
        assert(effect() == (i<2 ? 0 : !eligible ? 91 : !TRIAL_STALL));
        assert(life->neutral == (eligible && !TRIAL_STALL ? life->last_ping : 0));
        assert(life->withheld == (eligible && TRIAL_STALL ? life->last_ping : 0));
    }
#if TRIAL_STALL
    tick = life->withheld + 13999;
    inhibit_late_download();
    assert(!life->stopped && !freezes);
    tick++;
    if (!setjmp(result)) {
        inhibit_late_download();
        assert(0);
    }
    assert(life->stopped && freezes==2 && tick==life->withheld+38000);
#else
    assert(!freezes);
#endif
}
