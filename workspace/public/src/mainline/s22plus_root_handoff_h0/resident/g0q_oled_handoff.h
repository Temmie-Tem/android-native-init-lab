/* SPDX-License-Identifier: GPL-2.0-only */
/* One FYG8 AMB655AY01 command-mode shutdown transaction. */
#ifndef G0Q_OLED_HANDOFF_H
#define G0Q_OLED_HANDOFF_H
#include <linux/atomic.h>
#include <linux/delay.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/types.h>
#include <drm/drm_mipi_dsi.h>
#include <video/mipi_display.h>

struct g0q_oled_cmd {
	u8 type;
	u8 length;
	u8 data[3];
	u8 post_wait_ms;
};

/*
 * claim_existing() is the platform boundary. It may succeed only for the
 * live, quiescent FYG8 command link after the lit and service witnesses; it
 * must hold exclusive ownership through release(). Failure leaves no lease.
 * The leased MSM host must be single-link with a valid command DMA mapping.
 */
struct g0q_panel_link {
	int (*claim_existing)(void *ctx, struct mipi_dsi_device **leased_dsi);
	void (*release)(void *ctx);
	void *ctx;
};

struct g0q_panel_attempt {
	atomic_t consumed;
	unsigned int packets_started;
	unsigned int packets_completed;
};

static int g0q_oled_off_once(struct g0q_panel_attempt *attempt,
			     const struct g0q_panel_link *link)
{
	static const struct g0q_oled_cmd cmds[] = {
		{ 0x29, 3, { 0x9f, 0xa5, 0xa5 }, 0 },
		{ 0x05, 2, { 0x28, 0x00 }, 20 },
		{ 0x05, 2, { 0x10, 0x00 }, 0 },
		{ 0x29, 3, { 0x9f, 0x5a, 0x5a }, 120 },
	};
	struct mipi_dsi_device *dsi = NULL;
	unsigned int i;
	int ret;

	if (!link || !link->claim_existing || !link->release || !attempt)
		return -EINVAL;
	if (atomic_cmpxchg(&attempt->consumed, 0, 1))
		return -EALREADY;
	ret = link->claim_existing(link->ctx, &dsi);
	if (ret)
		return ret;
	if (!dsi || !dsi->attached || !dsi->host || !dsi->host->ops ||
	    !dsi->host->ops->transfer || dsi->channel || dsi->lanes != 4 ||
	    dsi->mode_flags & (MIPI_DSI_MODE_VIDEO | MIPI_DSI_MODE_LPM)) {
		ret = -ENOLINK;
		goto out;
	}
	for (i = 0; i < ARRAY_SIZE(cmds); i++) {
		const struct mipi_dsi_msg msg = {
			.channel = 0, .type = cmds[i].type, .flags = 0,
			.tx_len = cmds[i].length, .tx_buf = cmds[i].data,
		};
		/* MSM 7.2.11 returns the aligned DMA packet length, including
		 * the header. The bonded non-trigger shortcut returns tx_len.
		 */
		ssize_t expected = cmds[i].type == MIPI_DSI_GENERIC_LONG_WRITE ?
			ALIGN(4 + cmds[i].length, 4) : 4;
		ssize_t sent;

		attempt->packets_started++;
		sent = dsi->host->ops->transfer(dsi->host, &msg);
		if (sent != expected) {
			ret = sent < 0 ? (int)sent : -EIO;
			break;
		}
		attempt->packets_completed++;
		if (cmds[i].post_wait_ms)
			msleep(cmds[i].post_wait_ms);
	}
out:
	link->release(link->ctx);
	return ret;
}
#endif
