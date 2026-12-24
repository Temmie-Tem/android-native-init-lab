// SPDX-License-Identifier: GPL-2.0-only
/* long/stay.h heartbeat applied to the Debian1 kernel guardian.
 * No callbacks, locks or device access on the deadline path. */
#include "battery.h"
#include "panel_worker.h"

static u32 server_end;
static bool admitted;

static unsigned long pulse_at;

/* Name the first condition that forbids a longer stay, or NULL. */
static const char *blocked(void)
{
	const char *power;
	unsigned int level = smp_load_acquire(&cooling);
	int i;

	if (!smp_load_acquire(&dark))
		return "not-confirmed-dark";
	if (smp_load_acquire(&danger))
		return "alarm";
	if (!battery_ok())
		return "battery-temperature";
	if (!fresh())
		return "cpu-temperature-age";
	if (READ_ONCE(server_end) <= 552)
		return "duration";
	/* Never admit while cooling. Once admitted, tolerate a single
	 * continuous moderate episode for strictly less than 60 seconds. */
	if (level && (!smp_load_acquire(&admitted) || level >= 5 ||
		      time_after_eq(jiffies, READ_ONCE(cooling_since) + 60*HZ)))
		return "cooling";
	power = power_block();
	if (power)
		return power;
	for (i = 0; i < SENSORS; ++i)
		if (READ_ONCE(sample[i]) >= (level ? 66000 : 58000))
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

static void explain_stay(const char *event)
{
	const char *why = blocked();
	unsigned long pulse = READ_ONCE(pulse_at);
	int i, peak = 0;

	for (i = 0; i < SENSORS; i++)
		peak = max(peak, READ_ONCE(sample[i]));
	pr_warn_ratelimited("Y2Q stay %s check=%s sec=%llu admit_before=540 end=%u admitted=%u dark=%u pulse_age_ms=%u limit_ms=30000 level=%u limit=5 cool_ms=%u limit_ms=60000 peak_mC=%d limits=58000,66000 battery_mC=%d limits=10000,40000\n",
		event, why ?: "admission-or-pulse", ktime_get_seconds(), READ_ONCE(server_end),
		READ_ONCE(admitted), READ_ONCE(dark), pulse ? jiffies_to_msecs(jiffies - pulse) : ~0U,
		READ_ONCE(cooling), READ_ONCE(cooling) ? jiffies_to_msecs(jiffies - READ_ONCE(cooling_since)) : 0,
		peak, READ_ONCE(battery_mc));
}

static ssize_t pulse_store(struct kobject *k, struct kobj_attribute *a, const char *buf, size_t count)
{
	if (!uid_eq(current_euid(), KUIDT_INIT(1000)) || count != 5 || memcmp(buf, "beat\n", 5) ||
	    !smp_load_acquire(&admitted) || !extendable() || ktime_get_seconds() >= READ_ONCE(server_end)) {
		explain_stay("pulse");
		return -EPERM;
	}
	WRITE_ONCE(pulse_at, jiffies);
	return count;
}

/* Diagnostic only. DPU and DSI are both on the host side. No new I/O. */
static bool dpu_quiet, dsi_complete;
static void log_panel_pair(const char *human)
{
	pr_info("Y2Q shadow dpu_quiet=%d te_enable=%u ar_enable=%u dsi_complete=%d kicks=%u done=%u expected=3 busy=%u fifo_empty=%d lanes_stop=%d panel_read=absent rail_read=absent verdict=unknown human=%s\n",
		dpu_quiet, !!(ps.te & BIT(20)), !!(ps.ar & BIT(31)), dsi_complete,
		kicks, done, ps.busy, (ps.fifo & P_EMPTY) == P_EMPTY, (ps.lane & 0x1f1f) == 0x1f1f, human);
}

static bool hold_used;

static ssize_t panel_store(struct kobject *k, struct kobj_attribute *a, const char *buf, size_t count)
{
	ssize_t ret = -EPERM;
	const char *err;

	if (!uid_eq(current_euid(), KUIDT_INIT(1000)) || !panel_health() || !mutex_trylock(&panel_lock)) {
		explain_stay("panel-health-or-busy");
		return ret;
	}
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
		if (!READ_ONCE(abandoned)) {
			dpu_quiet = sent && !(ps.te & BIT(20)) && !(ps.ar & BIT(31)) && (ps.ctl & 1) &&
			    (!(ps.line & 0xffff) || (ps.line & 0xffff) == 3200);
			dsi_complete = sent && kicks == 3 && done == 3 && !ps.busy &&
			       (ps.fifo & P_EMPTY) == P_EMPTY;
			log_panel_pair("pending");
		}
		result = err ?: "host-complete";
		ret = err ? -EIO : count;
	} else if (sent && !dark && count == 13 && !memcmp(buf, "confirm-dark\n", 13)) {
		/* A human attests to darkness on this boot, never implied by DMA_DONE. */
		if (!battery_start()) {
			smp_store_release(&dark, true);
			result = "operator-confirmed";
			log_panel_pair("dark");
			ret = count;
		}
	} else if (sent && !dark && count == 10 && !memcmp(buf, "still-lit\n", 10)) {
		log_panel_pair("lit");
		ret = count;
	} else if (!sampling && count == 6 && !memcmp(buf, "sense\n", 6)) {
		/* Thermistor only. No panel access and no effect on the stay. */
		ret = battery_start() ?: count;
	} else if (sent && dark && !admitted && count == 6 && !memcmp(buf, "admit\n", 6) &&
		   extendable() && ktime_get_seconds() < 540) {
		smp_store_release(&admitted, true);
		result = "admitted";
		ret = count;
	}
	if (ret < 0)
		explain_stay(result);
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
	n += sysfs_emit_at(buf, n, "shadow=unknown dpu_quiet=%u dsi_complete=%u panel_read=absent rail_read=absent end_s=%u cooling_s=%u grace_s=60 pulse_age_ms=%u pulse_limit_ms=30000\n",
		dpu_quiet, dsi_complete, READ_ONCE(server_end),
		READ_ONCE(cooling) ? (unsigned int)((jiffies - READ_ONCE(cooling_since)) / HZ) : 0,
		READ_ONCE(pulse_at) ? jiffies_to_msecs(jiffies - READ_ONCE(pulse_at)) : ~0U);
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
