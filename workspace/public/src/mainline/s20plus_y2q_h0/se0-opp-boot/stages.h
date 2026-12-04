/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef Y2Q_OPP_BOOT_STAGES_H
#define Y2Q_OPP_BOOT_STAGES_H
enum y2q_opp_stage {
	Y2Q_BASIC_ENTER, Y2Q_DEFERRED_OPEN, Y2Q_DEFERRED_RETURN,
	Y2Q_BASIC_RETURN, Y2Q_INITRAMFS_READY, Y2Q_PID1,
	Y2Q_RPMHPD_PROBE, Y2Q_PROVIDER, Y2Q_CX_VOTE, Y2Q_RPMHPD_SYNC,
	Y2Q_SE0_ATTACH, Y2Q_SE0_PROBE,
	Y2Q_DWC3_GLUE, Y2Q_DWC3_CORE, Y2Q_DWC3_PHY_INIT, Y2Q_DWC3_PHY_POWER,
	Y2Q_MOUNTS, Y2Q_UDC_WAIT, Y2Q_GADGET, Y2Q_UDC_BIND,
	Y2Q_STATE_5S, Y2Q_STATE_25S, Y2Q_CONFIGURED,
	Y2Q_USB_SUPPLIERS, Y2Q_USB_GDSC, Y2Q_STAGE_COUNT
};
#define Y2Q_ENTER 32767
#define Y2Q_MAX_RECORDS 96
#ifdef __KERNEL__
#include <linux/types.h>
struct device;
bool y2q_usb_glue(const struct device *dev);
bool y2q_usb_core(const struct device *dev);
void y2q_opp_mark(enum y2q_opp_stage stage, int rc);
ssize_t y2q_opp_user(const char *buf, size_t count);
#endif
#endif
