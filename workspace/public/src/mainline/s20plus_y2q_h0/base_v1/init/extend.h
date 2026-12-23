// SPDX-License-Identifier: GPL-2.0-only
/* long/stay.h heartbeat applied to the Debian1 kernel guardian.
 * No callbacks, locks or device access on the deadline path. */
#include "battery.h"
#include "panel_worker.h"

static bool admitted;

static unsigned long pulse_at;

/* Name the first condition that forbids a longer stay, or NULL. */
static const char *blocked(void)
{
	unsigned long valid = smp_load_acquire(&gauge_valid);
	int i;

	if (!smp_load_acquire(&dark))
		return "not-confirmed-dark";
	if (smp_load_acquire(&danger))
		return "alarm";
	if (!battery_ok())
		return "battery-temperature";
	if (!fresh())
		return "cpu-temperature-age";
	if (READ_ONCE(cooling))
		return "cooling";
	if (!valid || time_after_eq(jiffies, valid + 2*HZ))
		return "charger-or-gauge";
	for (i = 0; i < SENSORS; ++i)
		if (READ_ONCE(sample[i]) >= 58000)
			return "cpu-warm";
	return NULL;
}

static bool extendable(void)
{
	return !blocked();
}

static bool panel_extended(void)
{
	unsigned long last = READ_ONCE(pulse_at);

	return smp_load_acquire(&admitted) && last && time_before(jiffies, last + 30*HZ) && extendable();
}

static ssize_t pulse_store(struct kobject *k, struct kobj_attribute *a, const char *buf, size_t count)
{
	if (!uid_eq(current_euid(), KUIDT_INIT(1000)) || count != 5 || memcmp(buf, "beat\n", 5) ||
	    !smp_load_acquire(&admitted) || !extendable() || ktime_get_seconds() >= 3552)
		return -EPERM;
	WRITE_ONCE(pulse_at, jiffies);
	return count;
}

static bool hold_used;

static ssize_t panel_store(struct kobject *k, struct kobj_attribute *a, const char *buf, size_t count)
{
	ssize_t ret = -EPERM;
	const char *err;

	if (!uid_eq(current_euid(), KUIDT_INIT(1000)) || !panel_health() || !mutex_trylock(&panel_lock))
		return ret;
	if (READ_ONCE(abandoned)) {
		mutex_unlock(&panel_lock);
		return -ETIMEDOUT;
	}
	if (!spent && count == 5 && !memcmp(buf, "read\n", 5)) {
		err = dispatch(INSPECT);
		live = !err;
		result = err ?: "live";
		ret = err ? -EAGAIN : count;
	} else if (!spent && !hold_used && count == 5 && !memcmp(buf, "hold\n", 5) &&
		   !strcmp(result, "mmcx-unproven")) {
		hold_used = true;
		err = dispatch(HOLD);
		if (!err) {
			result = "held-read-again";
			ret = count;
		} else {
			result = err;
		}
	} else if (!spent && live && count == 4 && !memcmp(buf, "off\n", 4)) {
		spent = true;
		live = false;
		err = dispatch(SEND);
		sent = !err;
		result = err ?: "host-complete";
		ret = err ? -EIO : count;
	} else if (sent && !dark && count == 13 && !memcmp(buf, "confirm-dark\n", 13)) {
		/* A human attests to darkness on this boot, never implied by DMA_DONE. */
		if (!battery_start()) {
			smp_store_release(&dark, true);
			result = "operator-confirmed";
			ret = count;
		}
	} else if (!sampling && count == 6 && !memcmp(buf, "sense\n", 6)) {
		/* Thermistor only. No panel access and no effect on the stay. */
		ret = battery_start() ?: count;
	} else if (sent && dark && !admitted && count == 6 && !memcmp(buf, "admit\n", 6) &&
		   extendable() && ktime_get_seconds() < 540) {
		smp_store_release(&admitted, true);
		result = "admitted";
		ret = count;
	}
	mutex_unlock(&panel_lock);
	return ret;
}

static ssize_t panel_show(struct kobject *k, struct kobj_attribute *a, char *buf)
{
	ssize_t n;

	if (!mutex_trylock(&panel_lock))
		return sysfs_emit(buf, "panel=running\n");
	if (READ_ONCE(abandoned)) {
		mutex_unlock(&panel_lock);
		return sysfs_emit(buf, "panel=worker-timeout channel=closed guest=running\n");
	}
	n = sysfs_emit(buf, "panel=%s live=%u spent=%u trigger=%u completed=%u confirmed=%u "
		"admitted=%u adc_valid=%u battery_mC=%d eligible=%u pulse_valid=%u guest=running\n"
		"gcc_ahb_xo_hf_sf_qmip=%08x,%08x,%08x,%08x,%08x "
		"cc_read=%u gdsc_reset_xo_ahb_mdp_vsync_byte_intf_pixel_esc=%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x\n"
		"ctl_active=%x,%x,%x,%x,%x,%x ctl=%d schedule=%x te=%x ar=%x frame=%u,%u line=%u,%u\n"
		"dsi0_version=%x ctrl=%x status=%x fifo=%x lanes=%x clocks=%x pll=%x dma=%x len=%u irq=%x trig=%x\n",
		result, live, spent, kicks, done, dark, admitted, battery_ok(),
		READ_ONCE(battery_mc), extendable(), panel_extended(),
		ps.gcc[0], ps.gcc[1], ps.gcc[2], ps.gcc[3], ps.gcc[4],
		cc_count, ps.cc[0], ps.cc[1], ps.cc[2], ps.cc[3], ps.cc[4], ps.cc[5], ps.cc[6], ps.cc[7], ps.cc[8], ps.cc[9],
		ps.active[0], ps.active[1], ps.active[2], ps.active[3], ps.active[4], ps.active[5],
		ps.route, ps.ctl, ps.te, ps.ar, before_frame, ps.frame, before_line, ps.line,
		ps.ver, ps.ctrl, ps.busy, ps.fifo, ps.lane, ps.clocks, ps.pll,
		ps.mode, ps.len, ps.intr, ps.trig);
	n += sysfs_emit_at(buf, n, "extension=%s\n", blocked() ?: "allowed-if-admitted");
	n += battery_show(buf, n);
	if (smp_load_acquire(&y2q_gcc_sampled))
		n += sysfs_emit_at(buf, n, "gcc_probe_ahb_xo_hf_sf_qmip=%08x,%08x,%08x,%08x,%08x\n",
			y2q_gcc_entry[0], y2q_gcc_entry[1], y2q_gcc_entry[2],
			y2q_gcc_entry[3], y2q_gcc_entry[4]);
	mutex_unlock(&panel_lock);
	return n;
}
static struct kobj_attribute panel_ctl = __ATTR(y2q_panel, 0600, panel_show, panel_store);
static struct kobj_attribute panel_pulse = __ATTR(y2q_pulse, 0200, NULL, pulse_store);

static void __init panel_setup(void)
{
	struct kobj_attribute *attrs[] = { &panel_ctl, &panel_pulse };
	int i;

	panel_worker_init();
	for (i = 0; i < ARRAY_SIZE(attrs); ++i)
		if (sysfs_create_file(kernel_kobj, &attrs[i]->attr) ||
		    sysfs_file_change_owner(kernel_kobj, attrs[i]->attr.name,
					    KUIDT_INIT(1000), KGIDT_INIT(1000)))
			pr_warn("Y2Q panel control unavailable\n");
}
