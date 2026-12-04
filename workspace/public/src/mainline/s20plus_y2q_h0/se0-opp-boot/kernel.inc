/* SPDX-License-Identifier: GPL-2.0-only */
#include <linux/mutex.h>
#include <linux/y2q-opp-stages.h>

static DEFINE_MUTEX(opp_receipt_lock);
static u32 opp_sequence, opp_entered, opp_returned, opp_ok, opp_last;
static bool opp_pid1;

static bool usb_glue_node(const struct device_node *node)
{
	return node && node->parent &&
		of_machine_is_compatible("samsung,y2q") &&
		of_device_is_compatible(node, "qcom,dwc3") &&
		!strcmp(kbasename(node->full_name), "usb@a6f8800") &&
		node->parent->parent == of_root &&
		!strcmp(kbasename(node->parent->full_name), "soc@0");
}

bool y2q_usb_glue(const struct device *dev)
{
	return usb_glue_node(dev->of_node);
}

bool y2q_usb_core(const struct device *dev)
{
	const struct device_node *node = dev->of_node;

	return node && !strcmp(kbasename(node->full_name), "usb@a600000") &&
		of_device_is_compatible(node, "snps,dwc3") && usb_glue_node(node->parent);
}

void y2q_opp_mark(enum y2q_opp_stage stage, int rc)
{
	u32 frame[10] = {}, last, bit;

	/* Do not wait on another probe or map memory in an atomic context. */
	if (!smp_load_acquire(&recording) || !in_task() || in_atomic() ||
	    irqs_disabled() || (unsigned int)stage >= Y2Q_STAGE_COUNT ||
	    rc < -4095 || (rc > 0 && rc != Y2Q_ENTER) ||
	    !mutex_trylock(&opp_receipt_lock))
		return;

	bit = BIT(stage);
	last = ((u32)stage << 16) | (u16)rc;
	if (opp_sequence >= Y2Q_MAX_RECORDS ||
	    (opp_sequence && opp_last == last))
		goto out;
	if (rc != Y2Q_ENTER && ((stage >= Y2Q_RPMHPD_PROBE && stage <= Y2Q_UDC_BIND) ||
	    stage >= Y2Q_USB_SUPPLIERS) &&
	    !(opp_entered & bit))
		goto out;

	frame[0] = 0x314f3259; /* Y2O1 */
	frame[1] = opp_sequence + 1;
	if (rc == Y2Q_ENTER)
		opp_entered |= bit;
	else {
		opp_returned |= bit;
		if (!rc)
			opp_ok |= bit;
	}
	frame[2] = opp_entered;
	frame[3] = opp_returned;
	frame[4] = opp_ok;
	frame[5] = last;
	blake2s((u8 *)frame + 24, (const u8 *)frame, instance, 16, 24, 16);
	if (y2q_write_slot(80 + 40 * (opp_sequence & 1), (u8 *)frame)) {
		opp_sequence++;
		opp_last = last;
	}
out:
	mutex_unlock(&opp_receipt_lock);
}

ssize_t y2q_opp_user(const char *buf, size_t count)
{
	unsigned int stage;
	int rc;

	/* Three bytes from the existing exact /init PID 1 getpid witness. */
	if (!global_thread_one() || !opp_pid1 || count != 3)
		return -EINVAL;
	stage = (u8)buf[0];
	rc = (s16)((u8)buf[1] | (u16)(u8)buf[2] << 8);
	if (stage < Y2Q_MOUNTS || stage > Y2Q_CONFIGURED ||
	    (stage >= Y2Q_STATE_5S && rc == Y2Q_ENTER) ||
	    (stage == Y2Q_CONFIGURED && rc))
		return -EINVAL;
	y2q_opp_mark(stage, rc);
	return count;
}
