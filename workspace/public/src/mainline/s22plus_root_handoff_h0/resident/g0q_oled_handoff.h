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

/* Read under the same lease that will be used for the transfer. */
struct g0q_dsi0_state {
	u32 ctl_intf_active[6];
	u32 intf1_autorefresh;
	u32 dsi_ctrl;
	u32 dsi_status;
	u32 lane_status;
};

static bool g0q_dsi0_matches(const struct g0q_dsi0_state *state)
{
	unsigned int routes = 0, i;

	/* On SM8450 INTF1 drives DSI0. Reject a split or competing route. */
	for (i = 0; i < ARRAY_SIZE(state->ctl_intf_active); i++) {
		if (!state->ctl_intf_active[i])
			continue;
		if (state->ctl_intf_active[i] != BIT(1))
			return false;
		routes++;
	}

	return routes == 1 && !(state->intf1_autorefresh & BIT(31)) &&
		/* Controller and command engine on, video off, four lanes and clock. */
		(state->dsi_ctrl & (GENMASK(8, 4) | GENMASK(2, 0))) ==
			(GENMASK(8, 4) | BIT(2) | BIT(0)) &&
		/* No engine busy or interleave contention. All lanes out of ULPS. */
		!(state->dsi_status & (BIT(31) | GENMASK(4, 0))) &&
		state->lane_status != ~0U &&
		(state->lane_status & GENMASK(12, 8)) == GENMASK(12, 8);
}

/*
 * Only a platform provider that holds the live resources, excludes competing
 * issuers and supplies a reset-free command/error path may grant the lease.
 * Register values are necessary observations and cannot grant ownership.
 * Failure leaves no lease. Keep a valid single-link command mapping through
 * release(). An omitted observation is initialized to an invalid value.
 */
struct g0q_panel_link {
	int (*claim_existing)(void *ctx, struct mipi_dsi_device **leased_dsi,
			      struct g0q_dsi0_state *state);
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
	struct g0q_dsi0_state state;
	unsigned int i;
	int ret;

	if (!link || !link->claim_existing || !link->release || !attempt)
		return -EINVAL;
	if (atomic_cmpxchg(&attempt->consumed, 0, 1))
		return -EALREADY;
	memset(&state, 0xff, sizeof(state));
	ret = link->claim_existing(link->ctx, &dsi, &state);
	if (ret)
		return ret;
	if (!g0q_dsi0_matches(&state)) {
		ret = -EBUSY;
		goto out;
	}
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
