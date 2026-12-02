/* SPDX-License-Identifier: MIT */
#include "receipt.h"

static struct route_receipt sample;

/* A failed diagnostic write never changes the normal USB or recovery path. */
static void publish(enum receipt_stage stage)
{
	sample.stage = stage;
	int fd = open("/sys/kernel/y2q_route_receipt", O_WRONLY | O_CLOEXEC);
	if (fd >= 0) {
		ssize_t written = write(fd, &sample, sizeof(sample));
		(void)written;
		close(fd);
	}
}

static const char *finish_route(enum route_result result, const char *wire)
{
	sample.result = result;
	publish(FINISHED);
	return wire;
}
