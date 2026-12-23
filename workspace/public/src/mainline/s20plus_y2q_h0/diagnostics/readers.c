// SPDX-License-Identifier: GPL-2.0-only
/* Fixed, one-shot snapshots for the pinned y2q RAM image. */
#include <linux/delay.h>
#include <linux/fs.h>
#include <linux/i2c.h>
#include <linux/io.h>
#include <linux/kthread.h>
#include <linux/memblock.h>
#include <linux/of_address.h>
#include <linux/proc_fs.h>
#include <linux/regmap.h>
#include <linux/seq_buf.h>
#include <linux/seq_file.h>
#include <linux/spmi.h>
#include <linux/vmalloc.h>
#include <soc/qcom/qcom-spmi-pmic.h>

#if defined(CONFIG_DEVMEM) || defined(CONFIG_CPU_FREQ) || defined(CONFIG_WATCHDOG) || \
    defined(CONFIG_THERMAL) || defined(CONFIG_PCI) || defined(CONFIG_SCSI_UFSHCD) || \
    defined(CONFIG_MEMORY_HOTPLUG) || defined(CONFIG_MFD_MAX77705)
#error unexpected owner in the diagnostic image
#endif

struct branch { const char *name; u32 off, mask, want; };
struct reg { const char *name; u32 off; };
#include "registers.h"

#define emit seq_buf_printf
#ifdef Y2Q_MODEL
/* Absent from the phone kernel. No real device reads in this backend. */
static bool fault(const char *prop)
{
	return of_property_read_bool(of_root, prop);
}
#endif

static void memory(struct seq_buf *b)
{
	struct device_node *root;
	struct memblock_type *sets[] = { &memblock.memory, &memblock.reserved };
	struct file *file;
	loff_t pos = 0;
	char buf[512];
	int i, n;
	struct resource r;

	file = filp_open("/proc/iomem", O_RDONLY | O_NOFOLLOW, 0);
	if (IS_ERR(file)) {
		emit(b, "iomem error=%ld\n", PTR_ERR(file));
	} else {
		emit(b, "root iomem\n");
		while ((n = kernel_read(file, buf, sizeof(buf), &pos)) > 0)
			seq_buf_putmem(b, buf, n);
		if (n < 0)
			emit(b, "iomem error=%d\n", n);
		filp_close(file, NULL);
	}

	/* ARCH_KEEP_MEMBLOCK, no memory hotplug. End is inclusive. */
	for (i = 0; i < ARRAY_SIZE(sets); ++i) {
		struct memblock_type *t = sets[i];
		unsigned long j;

		emit(b, "memblock %s count=%lu total=%llu\n",
		     i ? "reserved" : "memory", t->cnt, t->total_size);
		for (j = 0; j < t->cnt; j++) {
			struct memblock_region *m = &t->regions[j];

			if (m->size)
				emit(b, "%llx-%llx flags=%x\n", m->base,
				     m->base + m->size - 1, m->flags);
		}
	}
	root = of_find_node_by_path("/reserved-memory");
	emit(b, "DT reserved-memory %s\n", root ? "enabled nodes" : "absent");
	if (!root)
		return;
	for_each_available_child_of_node_scoped(root, child) {
		for (i = 0; !of_address_to_resource(child, i, &r); i++)
			emit(b, "%pOFn %llx-%llx\n", child, r.start, r.end);
		if (!i)
			emit(b, "%pOFn no fixed range\n", child);
	}
	of_node_put(root);
}

static void watchdog(struct seq_buf *b)
{
#ifdef Y2Q_MODEL
	u32 en = 0, status = 2, bark = 100, bite = 200;
#else
	void __iomem *p = ioremap(APSS_BASE, 24);
	u32 en, status, bark, bite;

	if (!p) {
		emit(b, "skip APSS mapping\n");
		return;
	}
	en = readl(p + 8);
	status = readl(p + 12);
	bark = readl(p + 16);
	bite = readl(p + 20);
	iounmap(p);
#endif
	emit(b, "APSS en=%x status=%x ticks=%u bark=%u bite=%u secure=unproven\n",
	     en, status, (status >> 1) & 0xfffff, bark, bite);
}

static void pmic(struct seq_buf *b)
{
	static const char * const names[] = {
		"type", "subtype", "pon_rev", "pon_sub", "pon", "warm", "poff", "off", "s3"
	};
#ifdef Y2Q_MODEL
	const unsigned int data[] = { 0x51, PM8150_SUBTYPE, 1, 4, 65, 0, 2, 128, 0 };
#else
	static const u16 regs[] = { 0x104, 0x105, 0x801, 0x805, 0x8c0, 0x8c2, 0x8c5, 0x8c7, 0x8ca };
	struct device_node *node = of_find_node_by_path(PM_PATH);
	struct spmi_device *dev = node ? spmi_find_device_by_of_node(node) : NULL;
	struct regmap *map = dev && !dev->usid ? dev_get_regmap(&dev->dev, NULL) : NULL;

	of_node_put(node);
#endif
	emit(b, "PM8150B skip no bound SID2\n");
	for (int i = 0; i < ARRAY_SIZE(names); ++i) {
		unsigned int v;
#ifdef Y2Q_MODEL
		v = data[i];
#else
		if (!map || regmap_read(map, regs[i], &v)) {
			emit(b, "absent or failed %s\n", names[i]);
			break;
		}
#endif
		emit(b, "%s=%x\n", names[i], v);
		if ((!i && v != 0x51) || (i == 1 && v != PM8150_SUBTYPE) ||
		    (i == 2 && v != 1) || (i == 3 && v != 4)) {
			emit(b, "skip unexpected identity\n");
			break;
		}
		if (i == 1)
			emit(b, "PM8150 matched\n");
	}
#ifndef Y2Q_MODEL
	if (dev)
		spmi_device_put(dev);
#endif
}

static void thermal(struct seq_buf *b)
{
#ifdef Y2Q_MODEL
	if (fault("lab,diag-stall")) {
		pr_info("y2q-diag stalled thermal\n");
		for (;;)
			schedule_timeout_uninterruptible(MAX_SCHEDULE_TIMEOUT);
	}
#endif
	for (int d = 0; d < 2; d++) {
		u32 ready;
#ifdef Y2Q_MODEL
		ready = d ? 9 : 8; /* Bit zero may be clear after the first round. */
#else
		void __iomem *p = ioremap(d ? TM1_BASE : TM0_BASE, 0xe8);

		if (!p) {
			emit(b, "skip TM%d mapping\n", d);
			continue;
		}
		ready = readl(p + 0xe4);
#endif
		emit(b, "TM%d ready=%x\n", d, ready);
		if (!(ready & BIT(3)))
			emit(b, "skip not ready\n");
		else for (int i = 0; i < (d ? 9 : 16); i++) {
#ifdef Y2Q_MODEL
			u32 raw = i == 15 ? 0 : BIT(21) | (i ? 375 : 4091);
#else
			u32 raw = readl(p + 0xa0 + 4 * i);
#endif
			int mc = sign_extend32(raw, 11) * 100;

			emit(b, "TM%d.%d raw=%x ", d, i, raw);
			if ((raw & BIT(21)) && !(raw & (BIT(16) | BIT(20))) &&
			    mc >= -40000 && mc <= 150000)
				emit(b, "mC=%d\n", mc);
			else
				emit(b, "invalid\n");
		}
#ifndef Y2Q_MODEL
		iounmap(p);
#endif
	}
}

static u32 epss(void __iomem *p, unsigned int off)
{
#ifdef Y2Q_MODEL
	if (off < 256)
		return off == 32 ? 40 : 1;
	if (off < 512)
		return BIT(30) | (4 << 16) | (39 + (off - 256) / 4);
	return off < 800 ? 750 : 1;
#else
	return readl(p + off);
#endif
}

static void cpu(struct seq_buf *b)
{
	const int cores[] = { 4, 3, 1 };
	for (int d = 0; d < 3; d++) {
		u32 enabled, per, fb;
#ifdef Y2Q_MODEL
		void __iomem *p = NULL;
#else
		static const u32 bases[] = { CPU0_BASE, CPU1_BASE, CPU2_BASE };
		void __iomem *p = ioremap(bases[d], 816);

		if (!p) {
			emit(b, "skip domain%d mapping\n", d);
			continue;
		}
#endif
		enabled = epss(p, 0);
		if (!(enabled & 1)) {
			emit(b, "skip domain%d disabled\n", d);
			goto done;
		}
		per = epss(p, 176);
		fb = epss(p, 32);
		emit(b, "domain%d enabled=%x per=%x feedback=%x nominal_kHz=%u\n",
		     d, enabled, per, fb, (fb & 255) * 19200);
		for (int i = 0; i < (per & 1 ? cores[d] : 1); ++i) {
			u32 req = epss(p, 800+4*i), prev = 0, lut = 0, khz = 0, mv;
			bool valid = req < 40;

			emit(b, "slot%d req=%u ", i, req);
			for (u32 j = 0; valid && j <= req; ++j) {
				lut = epss(p, 256+4*j);
				khz = (lut >> 30) ? (lut & 255) * 19200 : 300000;
				valid = khz != prev && khz;
				prev = khz;
			}
			if (!valid || ((lut >> 16) & 7) == 1) {
				emit(b, "skip invalid or boost row\n");
				continue;
			}
			mv = epss(p, 512+4*req) & 4095;
			if (!mv || epss(p, 800+4*i) != req)
				emit(b, "skip invalid or moving vote\n");
			else
				emit(b, "lut=%x nominal_kHz=%u table_mV=%u\n", lut, khz, mv);
		}
done:
#ifndef Y2Q_MODEL
		iounmap(p);
#endif
		cond_resched();
	}
}

static int max_read(struct i2c_adapter *a, u8 addr, u8 reg, u16 *v)
{
#ifdef Y2Q_MODEL
	if (fault("lab,diag-absent"))
		return -ENXIO;
	if (addr == 0x66)
		*v = reg ? 3 : 5;
	else if (addr == 0x36)
		*v = reg == MAX_VCELL ? 51200 : reg == MAX_TEMP ? 6400 :
		     reg == MAX_IIN ? 2800 : 65504;
	else
		*v = reg == MAX_CV ? 19 : reg == MAX_WIRED ? 143 : reg == MAX_MODE ? 5 : 0;
#else
	u8 bytes[2] = {};
	struct i2c_msg msgs[] = {
		{ .addr = addr, .len = 1, .buf = &reg },
		{ .addr = addr, .flags = I2C_M_RD, .len = addr == 0x36 ? 2 : 1, .buf = bytes },
	};
	int ret = __i2c_transfer(a, msgs, 2);

	if (ret != 2)
		return ret < 0 ? ret : -EIO;
	*v = bytes[0] | (bytes[1] << 8);
#endif
	return 0;
}

static int cv_mv(int code)
{
	if (code < 5)
		return 4000 + 50 * code;
	if (code <= 34)
		return 4200 + 10 * (code - 4);
	return code == 35 ? 4500 : code == 56 ? 3800 : code == 57 ? 3900 : -1;
}

static void charger(struct seq_buf *b)
{
	struct i2c_adapter *a = NULL;
	u16 id, rev, mode, cv, wired, path, ok, input, phase, source, temp, cell, amps, iin, after;
	int err;

#ifndef Y2Q_MODEL
	struct device_node *se = of_find_node_by_path(SE0_PATH);
	a = i2c_get_adapter(0);
	if (!a || !a->dev.of_node || a->dev.of_node != se ||
	    !i2c_check_functionality(a, I2C_FUNC_I2C) ||
	    !i2c_trylock_bus(a, I2C_LOCK_SEGMENT)) {
		of_node_put(se);
		emit(b, "skip SE0 absent, wrong or busy\n");
		if (a)
			i2c_put_adapter(a);
		return;
	}
	of_node_put(se);
#endif
#define GET(addr, reg, var) do { err = max_read(a, addr, MAX_##reg, &var); if (err) goto end; } while (0)
	GET(0x66, ID, id);
	GET(0x66, REV, rev);
	rev &= 7;
	if (!((id == 5 && (rev == 3 || rev == 4)) || (id == 0x15 && rev == 2))) {
		emit(b, "skip MAX identity\n");
		goto end;
	}
	GET(0x69, MODE, mode);
	GET(0x69, OK, ok);
	GET(0x69, INPUTS, input);
	GET(0x69, PHASE, phase);
	GET(0x69, SOURCE, source);
	GET(0x69, CV, cv);
	GET(0x69, WIRED, wired);
	GET(0x69, PATH, path);
	emit(b, "MAX77705 id=%x rev=%u ok=%x inputs=%x phase=%x mode=%x source=%x cv=%x wired=%x path=%x\n",
	     id, rev, ok, input, phase, mode, source, cv, wired, path);
	emit(b, "mode_code=%u wired_enable=%u wired_limit_mA=%u cv_mV=%d\n",
	     mode & 15, wired >> 7, max(100, 25 * ((wired & 127) + 1)), cv_mv(cv & 63));
	GET(0x36, VCELL, cell);
	GET(0x36, TEMP, temp);
	GET(0x36, CURRENT, amps);
	GET(0x36, IIN, iin);
	GET(0x69, MODE, after);
	/* Vendor treats IIN as unsigned. Linux hwmon sign-extends it. */
	emit(b, "chg_bit=%u iin=%x ", mode & 1, iin);
	if (iin & BIT(15))
		emit(b, "input_uA=ambiguous\n");
	else
		emit(b, "input_uA=%u\n", iin * 125);
	emit(b, "cell=%x temp=%x current=%x mode_after=%x mode_changed=%d\n",
	     cell, temp, amps, after, mode != after);
	emit(b, "cell_uV=%d gauge_cached_mC=%d gauge_uA_5mohm=%d\n",
	     cell * 625 / 8, (s16)temp * 1000 / 256, (s16)amps * 625 / 2);
#undef GET
end:
#ifndef Y2Q_MODEL
	i2c_unlock_bus(a, I2C_LOCK_SEGMENT);
	i2c_put_adapter(a);
#endif
	if (err)
		emit(b, "absent or failed MAX read error=%d\n", err);
}

static bool gates(struct seq_buf *b, const struct branch *list, int n)
{
	bool ok = true;
#ifndef Y2Q_MODEL
	void __iomem *gcc = ioremap(GCC_BASE, GCC_SIZE);

	if (!gcc) {
		emit(b, "skip GCC mapping\n");
		return false;
	}
#endif
	for (int i = 0; i < n; i++) {
		const struct branch *g = list+i;
#ifdef Y2Q_MODEL
		u32 v = g->want;

		if (list == ufs_gates && i == 1 && fault("lab,diag-skip"))
			v = BIT(31);
#else
		u32 v = readl(gcc + g->off);
#endif
		bool pass = (v & g->mask) == g->want;

		if (list != ufs_gates) {
			emit(b, "%s=%x raw\n", g->name, v);
			continue;
		}

		emit(b, "%s=%x %s\n", g->name, v, pass ? "sampled" : "off or uncertain");
		ok &= pass;
	}
#ifndef Y2Q_MODEL
	iounmap(gcc);
#endif
	return ok;
}
#define sample(b, group) gates(b, group##_gates, ARRAY_SIZE(group##_gates))

static void display(struct seq_buf *b)
{
	sample(b, display);
	emit(b, "skip DISPCC and MDSS MMCX unproved\n");
}

static void pcie(struct seq_buf *b)
{
	sample(b, pcie);
	emit(b, "skip RC0 link PIPE halt check unsupported\n");
}

static void ufs(struct seq_buf *b)
{
#ifndef Y2Q_MODEL
	sample(b, ufs);
	/* PHY qref is not the host XO. The three BRANCH_HALT_DELAY
	 * symbol gates cannot establish lane availability either. */
	emit(b, "skip HCI host XO and lane clocks unproved\n");
#else
	static const u32 values[] = { 0x300, 0x7001f, 1, 0x10f, 0x400, 0, 0, 1, 0 };
	if (!sample(b, ufs)) {
		emit(b, "skip UFS power or clocks\n");
		return;
	}
	if (!sample(b, ufs)) {
		emit(b, "skip UFS second gate\n");
		return;
	}
	pr_info("y2q-diag UFS before HCI\n");
	for (int i = 0; i < ARRAY_SIZE(hci_regs); ++i) {
		u32 v = values[i];
		emit(b, "HCI %s=%x\n", hci_regs[i].name, v);
		if (!i && v != 0x300) {
			emit(b, "skip HCI version\n");
			break;
		}
	}
#endif
}

struct reader {
	const char *name;
	void (*run)(struct seq_buf *);
	struct completion done;
	struct seq_buf result;
	int started, observed;
};
#define READER(fn) { .name = #fn, .run = fn }
static struct reader readers[] = {
	READER(memory), READER(watchdog), READER(pmic), READER(thermal),
	READER(cpu), READER(display), READER(pcie), READER(ufs), READER(charger)
};

static int snapshot(void *arg)
{
	struct reader *r = arg;

	pr_info("y2q-diag begin %s\n", r->name);
	emit(&r->result, "begin %s ms=%lld\n", r->name, ktime_to_ms(ktime_get()));
	r->run(&r->result);
	emit(&r->result, "end %s ms=%lld\n", r->name, ktime_to_ms(ktime_get()));
	complete_all(&r->done);
	return 0;
}

static int show(struct seq_file *m, void *unused)
{
	struct reader *r = m->private;

	if (!uid_eq(current_euid(), KUIDT_INIT(1000)))
		return -EACCES;
	if (r->run == charger)
		for (struct reader *p = readers; p < r; p++)
			if (!smp_load_acquire(&p->observed)) {
				seq_puts(m, "deferred until other groups attempted\n");
				return 0;
			}
	if (cmpxchg(&r->started, 0, 1) == 0) {
		if (ktime_get_seconds() >= 300) {
			emit(&r->result, "skip late sample\n");
			complete_all(&r->done);
		} else if (IS_ERR(kthread_run(snapshot, r, "diag-%s", r->name))) {
			emit(&r->result, "skip thread unavailable\n");
			complete_all(&r->done);
		}
	}
	if (!wait_for_completion_timeout(&r->done, msecs_to_jiffies(1500)))
		seq_printf(m, "pending %s no retry\n", r->name);
	else if (seq_buf_has_overflowed(&r->result))
		seq_printf(m, "overflow %s\n", r->name);
	else
		seq_write(m, r->result.buffer, r->result.len);
	smp_store_release(&r->observed, 1);
	return 0;
}

static int __init install_readers(void)
{
	struct proc_dir_entry *dir;

	if (!of_machine_is_compatible("samsung,y2q"))
		return -ENODEV;
	dir = proc_mkdir_mode("y2q", 0555, NULL);
	if (!dir)
		return -ENOMEM;
	for (int i = 0; i < ARRAY_SIZE(readers); i++) {
		struct reader *r = readers+i;
		unsigned int size = i ? 4096 : SZ_128K;
		char *buf = vzalloc(size);
		struct proc_dir_entry *entry;

		if (!buf)
			continue;
		init_completion(&r->done);
		seq_buf_init(&r->result, buf, size);
		entry = proc_create_single_data(r->name, 0440, dir, show, r);
		if (entry)
			proc_set_user(entry, GLOBAL_ROOT_UID, KGIDT_INIT(1000));
		else
			vfree(buf);
	}
	return 0;
}
late_initcall(install_readers);
