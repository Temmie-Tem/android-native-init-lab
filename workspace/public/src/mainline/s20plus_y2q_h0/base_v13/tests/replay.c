// SPDX-License-Identifier: GPL-2.0
/* Single-threaded replay. Use the production checks with a millisecond clock.
 * No device access. The input stream consists only of numeric sample fields. */
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <sys/types.h>

typedef uint8_t u8;
typedef uint16_t u16;
#define HZ 1000UL
#define BIT(b) (1U << (b))
#define time_before(a,b) ((long)((a)-(b)) < 0)
#define time_after_eq(a,b) (!time_before(a,b))
#define msecs_to_jiffies(x) (x)
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x,y) ((x)=(y))
#define smp_load_acquire(p) (*(p))
#define smp_store_release(p,v) (*(p)=(v))
#define current_euid() 1000
#define KUIDT_INIT(x) (x)
#define uid_eq(x,y) ((x)==(y))
#define ktime_get_seconds() (jiffies/HZ)
struct kobject;
struct kobj_attribute;
static unsigned long jiffies, battery_valid, last_good;
static bool stopped, danger, dark, overheated;
static bool services = true;
#define completion_done(p) (*(p))
static int cooling;

#include "admission.h"
#include "conditions.h"

static void good(void)
{
	battery_valid = last_good = gauge_valid = jiffies;
}

static void boundaries(void)
{
	unsigned int x;

	for (x = 0; x <= UINT16_MAX; x++) {
		/* Samsung's computation before the final min(soc,1000). */
		unsigned int tenth = ((x >> 8) * 100 + (x & 255) * 100 / 256) / 10;
		assert(!power_fault(1, 1, 20, 20, 1, 128, x, 55254) == (x && tenth <= 1000));
		assert(!power_fault(1, 1, 20, 20, 1, 128, 25603, x) == (39680 <= x && x < 55680));
		assert(!power_fault(1, 1, 20, 20, 1, x, 25603, 55254) == !(x & 10));
	}
	assert(!strcmp(power_fault(1, 1, 20, 21, 1, 128, 25603, 55254), "mode"));
	assert(!strcmp(power_fault(1, 1, -1, 20, 1, 128, 25603, 55254), "mode"));
	assert(!strcmp(power_fault(1, 0, 20, 20, 1, 128, 25603, 55254), "charger-state"));
	assert(!strcmp(power_fault(1, 1, 20, 20, 0, 128, 25603, 55254), "gauge-read"));
	assert(!strcmp(power_fault(0, 1, 20, 20, 1, 128, 25603, 55254), "charger-read"));
	jiffies = pulse_at = HZ;
	good();
	dark = admitted = true;
	/* Half an hour at a 100 ms guardian cadence, one dropped heartbeat. */
	for (; jiffies < 1850 * HZ; jiffies += 100) {
		good();
		if (!(jiffies % (10 * HZ)) && jiffies != 610 * HZ) {
			int accepted = pulse_store(NULL, NULL, "beat\n", 5) == 5;
			assert(accepted == (jiffies < 1800 * HZ));
		}
		assert(panel_health() == (jiffies < 540 * HZ));
		if (jiffies < 1800 * HZ)
			assert(panel_extended());
	}
	assert(!panel_extended());
	pulse_at = jiffies - 30 * HZ;
	assert(!panel_extended());
	pulse_at++;
	assert(panel_extended());
	for (cooling=1; cooling<5; cooling++) {
        cooling_since=jiffies-59999;
        assert(panel_extended());
        admitted=0;
        assert(!extendable());
        admitted=1;
        sample[0]=66000;
        assert(!panel_extended());
        sample[0]=65999;
        assert(panel_extended());
        cooling_since--;
        assert(!panel_extended());
    }
    cooling_since=jiffies;
	assert(!panel_extended());
	cooling = 0;
	sample[0] = 58000;
	assert(!panel_extended());
	sample[0] = 57999;
	assert(panel_extended());
	last_good = jiffies - 700;
	assert(!panel_extended());
	good();
	battery_valid -= 2000;
	assert(!panel_extended());
	good();
	gauge_valid -= 1999;
	assert(panel_extended());
	gauge_valid--;
	assert(!panel_extended() && !strcmp(blocked(), "stale"));
	good();
	danger = 1;
	assert(!panel_extended());
	danger = admitted = 0;
}

/* Where a raw charger field is absent, assume the snapshot still passes.
 * The caller distinguishes this conditional result from measured eligibility. */
int main(void)
{
	unsigned int confirmed, adc, level, peak, ok, accepted, mode, gauge, status, soc, cell;
	int expected;
	unsigned int now, age;

	boundaries();
	while (scanf("%u%u%u%u%u%u%u%d%u%u%u%u%u%u", &now, &confirmed, &adc, &level, &peak, &ok,
		     &accepted, &expected, &mode, &gauge, &status, &soc, &cell, &age) == 14) {
		const char *fault = power_fault(ok, accepted, expected, mode, gauge, status, soc, cell);
		jiffies = now * HZ;
		good();
		dark = confirmed;
		if (!adc)
			battery_valid = 0;
		cooling = level;
        cooling_since=jiffies-age*HZ;
        admitted=1;
		sample[0] = peak;
		if (fault)
			power_invalid(fault);
		printf("%s %s %u\n", power_block() ?: "ok", blocked() ?: "ok",
		       (unsigned int)(extendable() && panel_health()));
	}
	return feof(stdin) ? 0 : 1;
}
