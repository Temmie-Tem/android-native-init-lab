// SPDX-License-Identifier: GPL-2.0
/* H0 observer of the netdev present when Linux enters and leaves system PM. */
#include <linux/ktime.h>
#include <linux/module.h>
#include <linux/netdevice.h>
#include <linux/pci.h>
#include <linux/spinlock.h>
#include <linux/suspend.h>
#include <net/net_namespace.h>

struct sample {
    u32 sequence;
    int prepare_index;
    int post_index;
    u64 prepare_cs;
    u64 post_cs;
};

static struct sample latest;
static DEFINE_SPINLOCK(sample_lock);

static int station_index(void)
{
    struct net_device *netdev;
    struct pci_dev *pci;
    int index = 0;

    rcu_read_lock();
    netdev = dev_get_by_name_rcu(&init_net, "wlan0");
    if (netdev && netdev->dev.parent && dev_is_pci(netdev->dev.parent)) {
        pci = to_pci_dev(netdev->dev.parent);
        if (pci->vendor == 0x14e4 && pci->device == 0x4441 &&
            pci->class == 0x028000 && !strcmp(pci_name(pci), "0000:01:00.0"))
            index = READ_ONCE(netdev->ifindex);
    }
    rcu_read_unlock();
    return index;
}

static int record_event(struct notifier_block *block, unsigned long event,
                        void *argument)
{
    u64 now;
    int index;

    if (event != PM_SUSPEND_PREPARE && event != PM_POST_SUSPEND)
        return NOTIFY_DONE;

    index = station_index();
    now = div_u64(ktime_get_boottime_ns(), 10000000);
    spin_lock(&sample_lock);
    if (event == PM_SUSPEND_PREPARE) {
        latest.sequence++;
        latest.prepare_index = index;
        latest.prepare_cs = now;
        latest.post_index = 0;
        latest.post_cs = 0;
    } else {
        latest.post_index = index;
        latest.post_cs = now;
    }
    spin_unlock(&sample_lock);
    return NOTIFY_DONE;
}

static int read_state(char *buf, const struct kernel_param *parameter)
{
    struct sample copy;

    spin_lock(&sample_lock);
    copy = latest;
    spin_unlock(&sample_lock);
    return sysfs_emit(buf, "%u %d %llu %d %llu\n", copy.sequence,
                      copy.prepare_index, copy.prepare_cs, copy.post_index, copy.post_cs);
}

static const struct kernel_param_ops ops = { .get = read_state };
module_param_cb(state, &ops, NULL, 0444);
static struct notifier_block listener = { .notifier_call = record_event };

static int __init observe_init(void)
{
    return register_pm_notifier(&listener);
}
static void __exit observe_exit(void)
{
    unregister_pm_notifier(&listener);
}
module_init(observe_init);
module_exit(observe_exit);
MODULE_DESCRIPTION("Read-only Wi-Fi identity snapshots at system PM notifications");
MODULE_LICENSE("GPL");
