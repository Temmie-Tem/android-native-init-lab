// SPDX-License-Identifier: GPL-2.0
/* QEMU guest only: unpaced TX burst on wlan0 plus an observer that reads the
 * driver's host-side state directly (works with the unchanged shipped .ko).
 * Struct layouts come from the port headers; the fix does not change them. */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/delay.h>
#include <linux/etherdevice.h>
#include <brcmu_utils.h>
#include "core.h"
#include "bus.h"
#include "commonring.h"

static unsigned int sent, busy;

static int snapshot(char *buf, const struct kernel_param *kp)
{
	struct brcmf_bus_msgbuf *bus;
	struct brcmf_commonring *txc;
	struct net_device *dev;
	struct brcmf_if *ifp;
	int n, i, outstanding = 0;

	dev = dev_get_by_name(&init_net, "wlan0");
	if (!dev)
		return -ENODEV;
	ifp = netdev_priv(dev);
	bus = ifp->drvr->bus_if->msgbuf;
	for (i = 0; i < bus->max_flowrings; i++)
		if (bus->flowrings[i])
			outstanding += atomic_read(&bus->flowrings[i]->outstanding_tx);
	txc = bus->commonrings[BRCMF_D2H_MSGRING_TX_COMPLETE];
	n = sysfs_emit(buf, "sent=%u busy=%u flow_blocked=%d netif_stopped=%d "
		       "outstanding=%d txcpl_host_w=%u txcpl_host_r=%u "
		       "flow0_w=%u flow0_r=%u\n",
		       sent, busy,
		       !!(READ_ONCE(ifp->netif_stop) & BRCMF_NETIF_STOP_REASON_FLOW),
		       netif_queue_stopped(dev), outstanding,
		       READ_ONCE(txc->w_ptr), READ_ONCE(txc->r_ptr),
		       bus->flowrings[0] ? READ_ONCE(bus->flowrings[0]->w_ptr) : 0,
		       bus->flowrings[0] ? READ_ONCE(bus->flowrings[0]->r_ptr) : 0);
	dev_put(dev);
	return n;
}

static const struct kernel_param_ops observer = { .get = snapshot };
module_param_cb(sample, &observer, NULL, 0400);

static int __init burst(void)
{
	struct net_device *dev;
	struct sk_buff *skb;
	struct ethhdr *eth;
	int ret = 0, rc;

	if (!of_machine_is_compatible("linux,dummy-virt"))
		return -ENODEV;
	dev = dev_get_by_name(&init_net, "wlan0");
	if (!dev)
		return -ENODEV;
	while (sent < 1700 && !netif_queue_stopped(dev)) {
		skb = netdev_alloc_skb(dev, 1024 + LL_RESERVED_SPACE(dev));
		if (!skb) {
			ret = -ENOMEM;
			break;
		}
		skb_reserve(skb, LL_RESERVED_SPACE(dev));
		eth = skb_put_zero(skb, 1024);
		ether_addr_copy(eth->h_source, dev->dev_addr);
		ether_addr_copy(eth->h_dest, dev->dev_addr);
		eth->h_dest[5] ^= 1;
		eth->h_proto = htons(ETH_P_802_EX1);
		skb->protocol = eth->h_proto;
		skb_reset_mac_header(skb);
		rc = dev_queue_xmit(skb);
		if (rc == NET_XMIT_DROP || rc < 0) {
			busy++;
			break;
		}
		sent++;
		if (!(sent % 16))
			usleep_range(1000, 1500);
	}
	dev_put(dev);
	return ret;
}

static void __exit finish(void) {}
module_init(burst);
module_exit(finish);
MODULE_LICENSE("GPL");
