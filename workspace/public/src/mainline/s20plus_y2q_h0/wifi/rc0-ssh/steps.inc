// SPDX-License-Identifier: GPL-2.0-only
/* One local lab user, one forward-only sequence. No polling or joins in shutdown. */
#include <linux/completion.h>
#include <linux/cred.h>
#include <linux/kobject.h>
#include <linux/kthread.h>
#include <linux/of_platform.h>
#include <linux/pinctrl/consumer.h>

enum y2q_step { Y_IDLE, Y_BIND, Y_READY, Y_TRAIN, Y_LINKED, Y_READ, Y_CLOSING, Y_DONE };
static const char * const y2q_steps[] = {
	"idle", "binding", "ready", "training", "linked", "reading", "closing", "done"
};
static atomic_t y2q_phase = ATOMIC_INIT(Y_IDLE);
static DECLARE_COMPLETION(y2q_request);
static ktime_t y2q_end;
static char y2q_trace[320];
static unsigned int y2q_used;
static int y2q_cleanup, y2q_probe_error;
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

static void y2q_note(const char *stage, int rc)
{
	unsigned int n = y2q_used;

	n += scnprintf(y2q_trace + n, sizeof(y2q_trace) - n, " %s=%d", stage, rc);
	smp_store_release(&y2q_used, n);
	pr_info("Y2Q_RC0 %s=%d\n", stage, rc);
}

/* Called before the core converts a probe failure to an unmatched driver. */
void y2q_probe_fault(const char *where, int rc);
void y2q_probe_fault(const char *where, int rc)
{
	if (current == READ_ONCE(y2q_owner) && rc && !y2q_probe_error) {
		y2q_probe_error = rc;
		y2q_note(where, rc);
	}
}

void y2q_release(const char *stage, int rc)
{
	if (current != READ_ONCE(y2q_owner))
		return;
	y2q_note(stage, rc);
	y2q_cleanup = y2q_cleanup ?: rc;
}

static int y2q_run_bound(struct platform_device *pdev);

static int y2q_bind(struct platform_device *pdev)
{
	int ret;

	if (y2q_expired())
		return -ETIMEDOUT;
	if (!pdev) {
		y2q_note("no_pdev", -ENODEV);
		return -ENODEV;
	}
	if (!of_property_present(pdev->dev.of_node, "samsung,y2q-late") ||
	    pdev->dev.driver) {
		y2q_note("late_guard", -EBUSY);
		return -EBUSY;
	}
	WRITE_ONCE(y2q_binding, &pdev->dev);
	ret = device_attach(&pdev->dev);
	WRITE_ONCE(y2q_binding, NULL);
	if (ret != 1) {
		y2q_note("attach", ret);
		return y2q_probe_error ?: ret ?: -ENODEV;
	}
	return 0;
}

static int y2q_supplier(struct device_node *np, const char *name, const char *compat)
{
	struct device_node *node = of_parse_phandle(np, name, 0);
	struct platform_device *pdev;
	int ret;

	if (!node || !of_device_is_compatible(node, compat)) {
		of_node_put(node);
		y2q_note("phandle", -ENODEV);
		return -ENODEV;
	}
	pdev = of_find_device_by_node(node);
	of_node_put(node);
	ret = y2q_bind(pdev);
	platform_device_put(pdev);
	return ret;
}

/* Do not train twice to perform a later read. Only the original worker can
 * read CFG0, during the remaining part of its original three seconds. */
static int y2q_wait_id(void)
{
	s64 ms = ktime_ms_delta(y2q_end, ktime_get_boottime());

	if (ms <= 0)
		return -ETIMEDOUT;
	atomic_set_release(&y2q_phase, Y_LINKED);
	wait_for_completion_timeout(&y2q_request, msecs_to_jiffies(ms));
	if (atomic_cmpxchg(&y2q_phase, Y_LINKED, Y_CLOSING) == Y_LINKED) {
		y2q_note("link_only", 1);
		return 0;
	}
	return y2q_expired() ? -ETIMEDOUT : 1;
}

static void y2q_finish(int rc)
{
	y2q_note("end", rc ?: y2q_cleanup);
	atomic_set_release(&y2q_phase, Y_DONE);
}

static int y2q_work(void *unused)
{
	struct device_node *np = of_find_node_with_property(NULL, "samsung,y2q-rc0-id-only");
	struct platform_device *rc;
	bool binding = atomic_read(&y2q_phase) == Y_BIND;
	int ret = -ENODEV;

	WRITE_ONCE(y2q_owner, current);
	if (!np || !of_device_is_compatible(np, "qcom,pcie-sm8250"))
		goto out;
	if (binding) {
		ret = y2q_supplier(np, "wlan-enable-supply", "regulator-fixed");
		y2q_note("wl_bind", ret);
		if (!ret) {
			ret = y2q_supplier(np, "phys", "qcom,sm8250-qmp-gen3x1-pcie-phy");
			y2q_note("qmp", ret);
		}
	} else {
		rc = of_find_device_by_node(np);
		ret = y2q_bind(rc);
		y2q_note("rc", ret);
		if (!ret) {
			ret = y2q_run_bound(rc);
			device_release_driver(&rc->dev);
		}
		platform_device_put(rc);
	}
out:
	of_node_put(np);
	WRITE_ONCE(y2q_owner, NULL);
	if (binding && !ret && !y2q_expired())
		atomic_set_release(&y2q_phase, Y_READY);
	else
		y2q_finish(ret ?: (binding ? -ETIMEDOUT : 0));
	return 0;
}

static ssize_t rc0_show(struct kobject *k, struct kobj_attribute *attr, char *buf)
{
	int phase = atomic_read_acquire(&y2q_phase);
	unsigned int n = smp_load_acquire(&y2q_used);

	if (n == sizeof(y2q_trace) - 1)
		return -EOVERFLOW;
	return sysfs_emit(buf, "%s%.*s\n", y2q_steps[phase], n, y2q_trace);
}

static ssize_t rc0_store(struct kobject *k, struct kobj_attribute *attr,
			 const char *buf, size_t count)
{
	struct task_struct *task;
	int prev, next;
	ktime_t admission = ktime_get_boottime();

	if (!uid_eq(current_euid(), KUIDT_INIT(1000)) ||
	    !of_machine_is_compatible("samsung,y2q"))
		return -EPERM;
	if (ktime_compare(admission, ktime_set(500, 0)) >= 0)
		return -ETIMEDOUT;
	if (count == 10 && !memcmp(buf, "suppliers\n", 10)) {
		prev = Y_IDLE;
		next = Y_BIND;
	} else if (count == 5 && !memcmp(buf, "link\n", 5)) {
		prev = Y_READY;
		next = Y_TRAIN;
	} else if (count == 3 && !memcmp(buf, "id\n", 3)) {
		prev = Y_LINKED;
		next = Y_READ;
	} else {
		return -EINVAL;
	}
	if (atomic_cmpxchg(&y2q_phase, prev, next) != prev)
		return -EALREADY;
	pr_info("Y2Q_RC0 request=%s\n", y2q_steps[next]);
	if (next == Y_READ) {
		complete(&y2q_request);
		return count;
	}
	y2q_end = ktime_add_ms(admission, 3000);
	task = kthread_run(y2q_work, NULL, "y2q_id");
	if (IS_ERR(task)) {
		y2q_finish(PTR_ERR(task));
		return PTR_ERR(task);
	}
	return count;
}

static struct kobj_attribute rc0_attr = __ATTR(y2q_rc0, 0660, rc0_show, rc0_store);

static int __init y2q_control(void)
{
	int ret;

	if (!of_machine_is_compatible("samsung,y2q"))
		return 0;
	ret = sysfs_create_file(kernel_kobj, &rc0_attr.attr);
	if (ret)
		return ret;
	return sysfs_file_change_owner(kernel_kobj, "y2q_rc0", GLOBAL_ROOT_UID, KGIDT_INIT(1000));
}
late_initcall(y2q_control);
