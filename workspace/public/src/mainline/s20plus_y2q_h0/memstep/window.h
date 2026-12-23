// SPDX-License-Identifier: GPL-2.0
/* A single, non-renewable lease. No sysfs call waits on ICC or CPUFreq. */
#include <linux/cred.h>
enum phase { NORMAL, BASELINE, CACHE, MEMORY, L3_HIGH, CPU_HIGH, OPP, PHASES };
static const char *const phases[] = { "off", "base", "llcc", "ddr", "l3", "cpu", "opp" };
static DEFINE_SPINLOCK(step_lock);
static unsigned int wanted, applied, sequence;
static bool unlocked, caps_ok, opp_ok, armed_step;
static unsigned long until;
static u32 observed_max[3];

static bool cpu_live(void)
{
	return READ_ONCE(unlocked) && time_before(jiffies, READ_ONCE(until)) &&
		fresh() && READ_ONCE(armed_step);
}

static void cancel_step(const char *reason);
static void expire_step(struct work_struct *work);
static DECLARE_DELAYED_WORK(expiry, expire_step);
