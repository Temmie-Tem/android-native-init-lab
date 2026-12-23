// SPDX-License-Identifier: GPL-2.0-only
#include <linux/sched/signal.h>
#include <linux/task_work.h>

/* No stop job or wait on PID 1. SIGSTOP/SIGKILL cannot stop global init.
 * Park it at the next task-work boundary and signal the other user groups.
 * Tasks stuck in the kernel cannot delay the return request. */
static struct callback_head park_init;
static void park_until_reset(struct callback_head *cb)
{
	pr_emerg("Y2Q PID1 parked\n");
	for (;;)
		schedule_timeout_uninterruptible(MAX_SCHEDULE_TIMEOUT);
}

static void halt_users(bool first)
{
	struct task_struct *p;
	unsigned int count = 0;

	rcu_read_lock();
	for_each_process(p) {
		if (is_global_init(p)) {
			if (first) {
				init_task_work(&park_init, park_until_reset);
				task_work_add(p, &park_init, TWA_SIGNAL);
			}
		} else if (!(READ_ONCE(p->flags) & PF_KTHREAD) && !READ_ONCE(p->exit_state)) {
			send_sig(SIGKILL, p, 1);
			count++;
		}
	}
	rcu_read_unlock();
	if (first || count)
		pr_emerg("Y2Q terminal user groups=%u\n", count);
}
