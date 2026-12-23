// SPDX-License-Identifier: GPL-2.0-only
/* Built into the U3 board only. This is an output-only TLMM group.
 * No direction or mux register exists. Never use its negative OE field.
 */
#include <linux/of_platform.h>
#include <linux/delay.h>
extern void y2q_ufs_note(const char *fmt, ...) __printf(1, 2);
extern bool y2q_permit(void);

static int y3_pulse(struct msm_pinctrl *p, const struct msm_pingroup *g)
{
	unsigned long flags;
	u32 ctl, io, low, high;
	ktime_t t;
	s64 elapsed;

	if (g->tile != 1 || g->ctl_reg != 0xb8000 || g->io_reg != 0xb8004 ||
	    g->pull_bit != 3 || g->drv_bit || g->out_bit ||
	    strcmp(g->grp.name, "ufs_reset") || !y2q_permit())
		return -EPERM;

	raw_spin_lock_irqsave(&p->lock, flags);
	ctl = msm_readl_ctl(p, g);
	io = msm_readl_io(p, g);
	if (!(io & 1) || io == ~0U || ctl == ~0U) {
		raw_spin_unlock_irqrestore(&p->lock, flags);
		return -EIO;
	}
	/* IYC2 dev-reset-assert and dev-reset-deassert both use
	 * pull-down (1) and 8 mA (8 / 2 - 1). Preserve all other fields.
	 */
	ctl = (ctl & ~0x1fU) | (MSM_PULL_DOWN << 3) | 3;
	msm_writel_ctl(ctl, p, g);
	if (msm_readl_ctl(p, g) != ctl) {
		raw_spin_unlock_irqrestore(&p->lock, flags);
		return -EIO;
	}
	msm_writel_io(io & ~1U, p, g);
	low = msm_readl_io(p, g);
	t = ktime_get();
	raw_spin_unlock_irqrestore(&p->lock, flags);

	/* Always release, including on failed assertion readback. No
	 * permission checks, log calls or fallible work between edges.
	 */
	usleep_range(10, 15);
	raw_spin_lock_irqsave(&p->lock, flags);
	msm_writel_io(io, p, g);
	high = msm_readl_io(p, g);
	raw_spin_unlock_irqrestore(&p->lock, flags);
	elapsed = ktime_us_delta(ktime_get(), t);
	usleep_range(10, 15);
	y2q_ufs_note("rst_n ctl=%x low=%x high=%x pulse_us=%lld\n",
		     ctl, low, high, elapsed);
	return low == (io & ~1U) && high == io ? 0 : -EIO;
}

int y3_reset_device(void);
int y3_reset_device(void)
{
	static atomic_t spent = ATOMIC_INIT(0);
	struct device_node *node;
	struct platform_device *pdev;
	struct resource *res;
	struct msm_pinctrl *p;
	int rc = -ENODEV;

	if (atomic_xchg(&spent, 1) || !of_machine_is_compatible("samsung,y2q"))
		return -EPERM;
	node = of_find_node_by_path("/soc@0/pinctrl@f100000");
	pdev = of_find_device_by_node(node);
	of_node_put(node);
	if (!pdev)
		return rc;
	device_lock(&pdev->dev);
	res = platform_get_resource_byname(pdev, IORESOURCE_MEM, "south");
	if (!of_device_is_compatible(pdev->dev.of_node, "qcom,sm8250-pinctrl") ||
	    !pdev->dev.driver || strcmp(pdev->dev.driver->name, "sm8250-pinctrl") ||
	    !res || res->start != 0xf500000 || resource_size(res) != 0x300000)
		goto out;
	p = platform_get_drvdata(pdev);
	if (p && p->soc->ngroups > 180 && p->soc->ntiles == 3 &&
	    !strcmp(p->soc->tiles[1], "south") && p->regs[1])
		rc = y3_pulse(p, &p->soc->groups[180]);
out:
	device_unlock(&pdev->dev);
	put_device(&pdev->dev);
	return rc;
}
