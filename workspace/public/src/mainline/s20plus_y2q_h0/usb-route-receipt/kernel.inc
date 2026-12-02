/* SPDX-License-Identifier: GPL-2.0-only */
#include "receipt.h"

static unsigned int receipt_count;
static bool receipt_pid1;

static void route_record(const struct route_receipt *sample)
{
	u8 frame[40] = "Y2QUSBR1";
	static_assert(sizeof(*sample) == 8);
	if (!smp_load_acquire(&recording) || receipt_count >= 8 || sequence[0] >= 32)
		return;
	memcpy(frame + 8, instance, 8);
	memcpy(frame + 16, sample, sizeof(*sample));
	blake2s(frame + 24, frame, y2q_nonce, 16, 24, 16);
	/* PID1 owns these two offsets. The worker has its own disjoint pair. */
	++sequence[0];
	y2q_write_slot(80 + 40 * (receipt_count++ & 1), frame);
}

static void route_pid1_enter(void)
{
	const struct route_receipt sample = { .stage = PID1 };

	receipt_pid1 = true;
	route_record(&sample);
}

ssize_t y2q_record_route(const char *buf, size_t count)
{
	const struct route_receipt *sample = (const void *)buf;
	if (!global_thread_one() || !receipt_pid1 || count != sizeof(*sample) ||
	    sample->stage < UDC_WAIT || sample->stage > FINISHED ||
	    sample->result > UNPROVED || sample->tx > REPLIED ||
	    sample->have_before > 1 || sample->have_after > 1)
		return -EINVAL;
	route_record(sample);
	return count;
}
