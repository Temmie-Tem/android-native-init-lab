// SPDX-License-Identifier: GPL-2.0-only
/* Only included in the pinned ID build of pcie-qcom.c. */
#include <linux/kthread.h>
#include <linux/of_platform.h>
#include <linux/pinctrl/consumer.h>

static atomic_t y2q_claim = ATOMIC_INIT(0);
static bool y2q_done;
static ktime_t y2q_end;
static char y2q_trace[300];
static int y2q_cleanup;
static unsigned int y2q_used;
static struct task_struct *y2q_owner;
static struct device *y2q_binding;

bool y2q_late_match(struct device *dev);
bool y2q_late_match(struct device *dev)
{
	return current == READ_ONCE(y2q_owner) && dev == READ_ONCE(y2q_binding);
}

static bool y2q_expired(void)
{
	return ktime_compare(ktime_get_boottime(), y2q_end) >= 0;
}

/* One producer. Only the immutable prefix is visible to the getter, even
 * if the very next operation sleeps forever. No lock shared with hardware. */
static void y2q_note(const char *stage, int rc)
{
	unsigned int n = y2q_used;

	n += scnprintf(y2q_trace + n, sizeof(y2q_trace) - n, " %s=%d", stage, rc);
	smp_store_release(&y2q_used, n);
}

/* Preserve the provider's reference accounting. Collect errors from
 * helpers whose callers otherwise discard the release status. */
void y2q_release(const char *stage, int rc)
{
	if (current != READ_ONCE(y2q_owner))
		return;
	y2q_note(stage, rc);
	y2q_cleanup = y2q_cleanup ?: rc;
}

static int y2q_get(char *buf, const struct kernel_param *kp)
{
	bool done = smp_load_acquire(&y2q_done);
	unsigned int n = smp_load_acquire(&y2q_used);

	if (n == sizeof(y2q_trace) - 1)
		return -EOVERFLOW;
	return sysfs_emit(buf, "%s%.*s\n", done ? "done" : "pending", n, y2q_trace);
}

static int y2q_run_bound(struct platform_device *pdev);

/* The three marked nodes are normally present but cannot match any driver.
 * device_attach is synchronous. Disallow even a deferred retry by another
 * task, and do the link work after the probe count and device lock drop. */
static int y2q_bind(struct platform_device *pdev)
{
	int ret;

	if (ktime_get_boottime_seconds() >= 20 || y2q_expired())
		return -ETIMEDOUT;
	if (!pdev || !of_property_present(pdev->dev.of_node, "samsung,y2q-late") ||
	    pdev->dev.driver)
		return -ENODEV;
	WRITE_ONCE(y2q_binding, &pdev->dev);
	ret = device_attach(&pdev->dev);
	WRITE_ONCE(y2q_binding, NULL);
	return ret == 1 ? 0 : ret ?: -ENODEV;
}

static int y2q_bind_supplier(struct device_node *np, const char *name,
			     const char *compat)
{
	struct device_node *node = of_parse_phandle(np, name, 0);
	struct platform_device *pdev;
	int ret;

	if (!node || !of_device_is_compatible(node, compat)) {
		of_node_put(node);
		return -ENODEV;
	}
	pdev = of_find_device_by_node(node);
	of_node_put(node);
	ret = y2q_bind(pdev);
	platform_device_put(pdev);
	return ret;
}

static int y2q_once(void)
{
	struct device_node *np = of_find_node_with_property(NULL, "samsung,y2q-rc0-id-only");
	struct platform_device *rc;
	int ret;

	if (!np || !of_device_is_compatible(np, "qcom,pcie-sm8250")) {
		of_node_put(np);
		return -ENODEV;
	}
	rc = of_find_device_by_node(np);
	ret = y2q_bind_supplier(np, "wlan-enable-supply", "regulator-fixed");
	y2q_note("wl_bind", ret);
	if (!ret) {
		ret = y2q_bind_supplier(np, "phys", "qcom,sm8250-qmp-gen3x1-pcie-phy");
		y2q_note("qmp", ret);
	}
	of_node_put(np);
	if (!ret) {
		ret = y2q_bind(rc);
		y2q_note("rc", ret);
		if (!ret) {
			ret = y2q_run_bound(rc);
			device_release_driver(&rc->dev);
		}
	}
	platform_device_put(rc);
	return ret;
}

static int y2q_work(void *unused)
{
	int ret;

	WRITE_ONCE(y2q_owner, current);
	ret = y2q_once();
	WRITE_ONCE(y2q_owner, NULL);
	y2q_note("end", ret ?: y2q_cleanup);
	smp_store_release(&y2q_done, true);
	return 0;
}

static int y2q_set(const char *val, const struct kernel_param *kp)
{
	struct task_struct *task;

	if (task_pid_nr(current) != 1 || !of_machine_is_compatible("samsung,y2q") ||
	    !val || strcmp(val, "start\n"))
		return -EPERM;
	if (atomic_xchg(&y2q_claim, 1))
		return -EALREADY;
	if (ktime_get_boottime_seconds() >= 20)
		return -ETIMEDOUT;
	y2q_end = ktime_add_ms(ktime_get_boottime(), 3000);
	task = kthread_run(y2q_work, NULL, "y2q_id");
	return PTR_ERR_OR_ZERO(task);
}

static const struct kernel_param_ops y2q_ops = { .get = y2q_get, .set = y2q_set };
module_param_cb(y2q_result, &y2q_ops, NULL, 0600);
