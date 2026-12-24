// SPDX-License-Identifier: GPL-2.0-only
/* One serialized job. Timeout burns this channel for the boot. No join,
 * pointer into the submitting task, repeated dispatch, or return-side wait. */
enum panel_op { INSPECT, HOLD, SEND };
static enum panel_op op;
static DECLARE_COMPLETION(submit);
static DECLARE_COMPLETION(reply);
static const char *answer;
static bool panel_ready;
static bool touched;
static atomic_t access_state = ATOMIC_INIT(0);

bool y2q_panel_touched(void);
bool y2q_panel_touched(void)
{
	return READ_ONCE(touched);
}

static void panel_seal(void)
{
	/* Serialize the first request with entry to the existing direct
	 * restart path, even if the station never attached. */
	WRITE_ONCE(touched, atomic_xchg(&access_state, 2) == 1);
}

static int panel_worker(void *arg)
{
	pr_info("Y2Q display worker cpu=%d\n", raw_smp_processor_id());
	for (;;) {
		wait_for_completion(&submit);
		if (panel_safe() && raw_smp_processor_id() == 1) {
			if (op == INSPECT) {
				answer = inspect_panel();
			} else if (op == HOLD) {
				const char *why = panel_gate();

				if (why && !strcmp(why, "mmcx-unproven") &&
				    panel_safe() && hold_mmcx() && panel_safe() &&
				    hold_display_clocks() && panel_safe()) {
					clocks_held = true;
					answer = NULL;
				} else {
					answer = "hold-failed";
				}
			} else {
				answer = panel_off();
			}
		} else {
			answer = "worker-unavailable";
		}
		complete(&reply);
	}
	return 0;
}

static void __init panel_worker_init(void)
{
	struct task_struct *t;

	if (!cpu_online(1))
		return;
	t = kthread_create(panel_worker, NULL, "y2q-display");
	if (IS_ERR(t))
		return;
	kthread_bind(t, 1);
	panel_ready = true;
	wake_up_process(t);
}

/* Only the caller holds panel_lock. Never take it in the worker or guardian.
 * A timed-out worker may still be in the provider. Never expose its snapshot. */
static const char *dispatch(enum panel_op next)
{
	if (!panel_ready || READ_ONCE(abandoned) ||
	    atomic_cmpxchg(&access_state, 0, 1) == 2)
		return "worker-unavailable";
	op = next;
	job_until = ktime_get_ns() + 2 * NSEC_PER_SEC;
	complete(&submit);
	if (!wait_for_completion_timeout(&reply, 2 * HZ) ||
	    ktime_get_ns() >= job_until) {
		WRITE_ONCE(abandoned, true);
		return "worker-timeout";
	}
	return answer;
}
