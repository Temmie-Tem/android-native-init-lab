// SPDX-License-Identifier: GPL-2.0
/* Included in clk.c. All timings and prepare/enable calls run in process
 * context under the existing prepare lock, outside the enable spinlock. */
#include <linux/y2q-ladder.h>
#include <linux/ktime.h>

static unsigned int settle_ms __initdata;
static bool settle_seen __initdata, keep_seen __initdata, inverted __initdata;
static bool bad_args __initdata, tried __initdata;
static char keep_list[1024] __initdata;
static unsigned int nr_gates __initdata, nr_saved __initdata;
static struct clk_core *saved[160] __initdata;
static u64 sweep_start __initdata;
static unsigned int baseline __initdata;

static int __init y2q_settle_setup(char *s)
{
	if (settle_seen || kstrtouint(s, 10, &settle_ms) || settle_ms > 40)
		bad_args = true;
	settle_seen = true;
	return 1;
}
__setup("y2q_settle=", y2q_settle_setup);

static int __init y2q_keep_setup(char *s)
{
	char *item, *p;

	if (keep_seen || !*s || strscpy(keep_list, s, sizeof(keep_list)) < 0)
		goto bad;
	keep_seen = true;
	inverted = !strncmp(keep_list, "*,", 2);
	p = keep_list + (inverted ? 2 : 0);
	while ((item = strsep(&p, ","))) {
		if (inverted && *item++ != '!')
			goto bad;
		if (!*item || item[strspn(item, "abcdefghijklmnopqrstuvwxyz0123456789_")])
			goto bad;
	}
	return 1;
bad:
	bad_args = true;
	return 1;
}
__setup("y2q_keep=", y2q_keep_setup);

/* Wildcard followed by explicit exceptions also covers clocks which
 * were off in the reference boot. Never force an inherited-off gate on. */
static bool __init keep_gate(const char *name)
{
	const char *p = keep_list + (inverted ? 2 : 0);

	while (*p) {
		if (!strcmp(name, p + inverted))
			return !inverted;
		p += strlen(p) + 1;
		if (p >= keep_list + sizeof(keep_list))
			break;
	}
	return inverted;
}

#if IS_ENABLED(CONFIG_USB_DUMMY_HCD)
#include "settle-model.inc"
#endif

static unsigned int __init gate_speed(struct clk_core *core)
{
	unsigned int mb = ladder_speed();

#if IS_ENABLED(CONFIG_USB_DUMMY_HCD)
	if (mb)
		return model_speed();
#endif
	return mb;
}

struct sample {
	unsigned int first, last, worst, count, slow, fast, onset_us, elapsed_us;
};

static bool __init timed_out(void)
{
	return ktime_get_ns() - sweep_start >= 3200ULL * NSEC_PER_MSEC;
}

/* Scan continuously. Report a noisy minimum separately from persistent
 * loss. Confirm a transition at the window edge with two extra scans. */
static struct sample __init observe_gate(struct clk_core *core)
{
	struct sample s = { .worst = UINT_MAX };
	u64 start = ktime_get_ns(), end = start + settle_ms * NSEC_PER_MSEC;
	u64 next_yield = start + NSEC_PER_MSEC, now;
	unsigned int extra = 0;

	do {
		unsigned int mb = gate_speed(core);

		now = ktime_get_ns();
		if (!s.count++)
			s.first = mb;
		s.last = mb;
		s.worst = min(mb, s.worst);
		s.slow = mb && mb < baseline / 4 ? s.slow + 1 : 0;
		s.fast = mb && mb >= baseline / 2 ? s.fast + 1 : 0;
		if (s.slow == 3 && !s.onset_us)
			s.onset_us = div_u64(now - start, NSEC_PER_USEC);
		if (!settle_ms || timed_out() || !mb)
			break;
		if (now >= end && (s.slow >= 3 || s.fast >= 3 || extra++ >= 2))
			break;
		if (now >= next_yield) {
			cond_resched();
			next_yield = now + NSEC_PER_MSEC;
		}
	} while (true);
	s.elapsed_us = div_u64(now - start, NSEC_PER_USEC);
	return s;
}

static void __init restore_gates(void)
{
	unsigned int i = nr_saved;

	tried = true;
	while (i) {
		struct clk_core *core = saved[--i];
		struct sample s;
		unsigned long flags;
		int rc, on;

		pr_info("Y2Q_RESTORE begin name=%s remaining=%u\n", core->name, i);
		rc = clk_core_prepare_enable(core);
		flags = clk_enable_lock();
		on = clk_core_is_enabled(core);
		clk_enable_unlock(flags);
		s = observe_gate(core);
		pr_info("Y2Q_RESTORE end name=%s rc=%d on=%d first=%u min=%u last=%u windows=%u us=%u fast=%u\n",
			core->name, rc, on, s.first, s.worst, s.last, s.count, s.elapsed_us, s.fast);
		if (s.fast >= 3 || timed_out())
			break;
	}
}

static void __init gate_done(struct clk_core *core, const char *op, int on,
			     unsigned int before, unsigned int cpu)
{
	struct sample s;
	bool armed = settle_ms && !tried && !timed_out();

	if (armed && !baseline && before >= 1000)
		baseline = before;
	if (armed && !on && nr_saved < ARRAY_SIZE(saved))
		saved[nr_saved++] = core;
	s = observe_gate(core);
	pr_info("Y2Q_GATE n=%u name=%s op=%s on=%d cpu=%u/%u pre=%u post=%u min=%u last=%u windows=%u us=%u low_us=%u slow=%u\n",
		++nr_gates, core->name, op, on, cpu, raw_smp_processor_id(), before, s.first,
		s.worst, s.last, s.count, s.elapsed_us, s.onset_us, s.slow);
	if (armed && nr_saved && s.slow >= 3 && cpu == raw_smp_processor_id() && !timed_out())
		restore_gates();
}

/* A loss in the gap between visits still belongs to the preceding gate. */
static unsigned int __init before_gate(struct clk_core *core)
{
	unsigned int mb = gate_speed(core);

	if (settle_ms && !tried && nr_saved && mb && mb < baseline / 4 && !timed_out()) {
		struct sample s = observe_gate(core);

		if (s.slow >= 3 && !timed_out()) {
			pr_info("Y2Q_GAP before=%s last=%u\n", core->name, s.last);
			restore_gates();
			mb = gate_speed(core);
		}
	}
	return mb;
}
