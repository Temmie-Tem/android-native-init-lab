/* QEMU only. No ADC or IIO code. Keep the second parameter read inside
 * the kernel for longer than the entire freshness interval. */
#include <linux/module.h>
#include <linux/delay.h>
#include <linux/atomic.h>
#include <linux/ktime.h>
#include "fixture_attr.inc"

static atomic_t state = ATOMIC_INIT(0);
static ssize_t fixture_show(const struct module_attribute *a, struct module_kobject *k, char *b)
{
    if (atomic_cmpxchg(&state, 4, 5) == 4) {
        msleep(5000);
        atomic_set(&state, 6);
    }
    return completed_get(a,k,b);
}
static ssize_t state_get(const struct module_attribute *a, struct module_kobject *k, char *b)
{
    return sysfs_emit(b, "%d\n", atomic_read(&state));
}
static struct module_attribute state_attr = {
    .attr = { .name = "fixture_state", .mode = 0400 }, .show = state_get
};
static int snapshot_get(char *buf, const struct kernel_param *unused)
{
    if (atomic_cmpxchg(&state, 0, 1) == 0) {
        atomic64_set(&completed_ms, 180000 + ktime_get_boottime_ns()/1000000);
        return sysfs_emit(buf, "ok\n");
    }
    if (atomic_cmpxchg(&state, 3, 4) == 3)
        return sysfs_emit(buf, "delay\n");
    if (atomic_cmpxchg(&state, 1, 2) != 1)
        return -EINVAL;
    msleep(96000);
    atomic_set(&state, 3);
    return -EIO;
}
static const struct kernel_param_ops ops = { .get = snapshot_get };
module_param_cb(snapshot, &ops, NULL, 0400);

static int __init fixture_init(void)
{
    struct kobject *k = &THIS_MODULE->mkobj.kobj;
    int ret;
    complete_attr.show = fixture_show;
    ret = sysfs_create_file(k, &complete_attr.attr);
    if (ret) return ret;
    ret = sysfs_create_file(k, &state_attr.attr);
    if (ret) sysfs_remove_file(k, &complete_attr.attr);
    return ret;
}
module_init(fixture_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Offline QEMU blocked callback fixture");
