// SPDX-License-Identifier: GPL-2.0-only
/* Built into init/base.c. No descriptor, userspace heartbeat or service owns
 * this clock. Only confirmed darkness and a valid pulse allow extension. */
#include <linux/reboot.h>
#include <linux/sched/rt.h>
#include <linux/ip.h>
#include <linux/netfilter_ipv4.h>
#include <linux/netdevice.h>
#include <linux/inetdevice.h>
#include <net/ip.h>
#include "peers.h"
#include "stop.h"
extern void y2q_station_seal(void);

static struct task_struct *owner;
static atomic_t slot = ATOMIC_INIT(0);
static bool filtered;
extern int y2q_pon_once(void);

bool y2q_is_owner(void);
bool y2q_is_owner(void)
{
	return current == READ_ONCE(owner);
}

/* Only home SSH gains the bound home prefix. Its socket must be
 * listening on the WLAN address. The other listeners stay PC-only. */
static unsigned int ingress(void *p, struct sk_buff *skb, const struct nf_hook_state *s)
{
	const struct iphdr *ip = ip_hdr(skb);
	__be16 ports[2], *v;
	const char *name = s->in->name;
	bool usb = !strcmp(name, "usb0"), wlan = !strcmp(name, "wlan0");

	if (READ_ONCE(stopped))
		return NF_DROP;
	if (s->in->flags & IFF_LOOPBACK)
		return NF_ACCEPT;
	if (ip_is_fragment(ip))
		return NF_DROP;
	if (ip->protocol == IPPROTO_ICMP)
		return NF_ACCEPT;
	v = skb_header_pointer(skb, ip_hdrlen(skb), sizeof(ports), ports);
	if (!v)
		return NF_DROP;
	if (ip->protocol == IPPROTO_UDP && wlan && v[0] == htons(67) && v[1] == htons(68))
		return NF_ACCEPT;
	if (ip->protocol != IPPROTO_TCP || (v[1] != htons(2222) && v[1] != htons(8081)))
		return NF_DROP;
	if (usb && ip->saddr == htonl(USB_PC) && ip->daddr == htonl(USB_SELF))
		return NF_ACCEPT;
	if (wlan && (ip->saddr == htonl(WIFI_PC) ||
		     (v[1] == htons(2222) &&
		      !((ntohl(ip->saddr) ^ WIFI_PC) & 0xffffff00U) &&
		      !((ntohl(ip->daddr) ^ WIFI_PC) & 0xffffff00U))) &&
	    __in_dev_get_rcu(s->in) &&
	    inet_confirm_addr(s->net, __in_dev_get_rcu(s->in), 0, ip->daddr, RT_SCOPE_HOST) == ip->daddr)
		return NF_ACCEPT;
	return NF_DROP;
}

static const struct nf_hook_ops input_filter = {
	.hook = ingress, .pf = NFPROTO_IPV4,
	.hooknum = NF_INET_LOCAL_IN, .priority = NF_IP_PRI_FIRST,
};

static ssize_t slot_store(struct kobject *k, struct kobj_attribute *a,
			  const char *buf, size_t count)
{
	unsigned int n;
	if (task_tgid_nr(current) != 1 || !READ_ONCE(owner) || READ_ONCE(stopped) ||
	    ktime_get_seconds() >= 344 || atomic_read(&slot) == 34)
		return -EPERM;
	if (kstrtouint(buf, 10, &n) || n > 34)
		return -EINVAL;
	if (n == 34 && (!filtered || !fresh() || ktime_get_seconds() >= 150))
		return -EAGAIN;
	atomic_set(&slot, n);
	if (n == 34)
		complete_all(&services);
	return count;
}
static struct kobj_attribute slot_attr = __ATTR(y2q_slot, 0200, NULL, slot_store);

#include "panel.h"
#include "extend.h"

static int guardian(void *unused)
{
	u32 cap = 0;
	unsigned int due = 354;
	bool latched = false;
	char cause = 'T';

	/* Immutable per package. Unknown variants cannot extend. */
	of_property_read_u32(of_root, "samsung,server-seconds", &cap);
	if (cap != 1800 && cap != 21600) {
		pr_warn("Y2Q stay invalid seconds=%u allowed=1800,21600 fallback=552\n", cap);
		cap = 552;
	}
	WRITE_ONCE(server_end, cap);
	sched_set_fifo_low(current);
	complete_all(&armed);
	pr_info("Y2Q guardian armed cpu=%d\n", raw_smp_processor_id());
	for (;;) {
		unsigned long last = smp_load_acquire(&last_good);
		u64 sec = ktime_get_seconds();

		if (READ_ONCE(overheated))
			cause = 'H';
		else if (smp_load_acquire(&danger))
			cause = 'B';
		else if (sec >= 20 && (!last || time_after_eq(jiffies, last + 5 * HZ)))
			cause = last ? 'L' : 'N';
		if (!latched && sec >= 344) {
			due += 6 * min(atomic_read(&slot), 33);
			latched = true;
		}
		if (cause == 'T' && due == 552 && sec >= due && atomic_read(&slot) == 34 &&
		    sec < cap && panel_extended()) {
			due = cap;
			pr_info("Y2Q extended to %u\n", due);
		}
		if (cause != 'T' || sec >= due || (due > 552 && !panel_extended()))
			break;
		msleep(100);
	}
	if (cause == 'T' && due > 552 && ktime_get_seconds() < due)
		explain_stay("return");
	WRITE_ONCE(stopped, true);
	panel_seal();
	y2q_station_seal();
	halt_users(true);
	pr_emerg("Y2Q return cause=%c due=%u\n", cause, due);
	if (y2q_pon_once() == 9)
		kernel_restart("download");
	pr_emerg("Y2Q return failed, physical recovery required\n");
	/* Retain the task identity even if the platform reset failed. */
	for (;;) {
		msleep(500);
		halt_users(false);
	}
}
