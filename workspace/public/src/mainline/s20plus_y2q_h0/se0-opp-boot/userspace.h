/* SPDX-License-Identifier: MIT */
#include "stages.h"
#include <time.h>

static void mark_stage(enum y2q_opp_stage stage, int result)
{
	const unsigned int rc = (unsigned int)result;
	const unsigned char frame[] = { stage, rc & 255, (rc >> 8) & 255 };
	int fd = open("/sys/kernel/y2q_opp_boot", O_WRONLY | O_NOFOLLOW | O_CLOEXEC);

	if (fd < 0)
		return;
	if (write(fd, frame, sizeof(frame)) != sizeof(frame))
		dprintf(STDERR_FILENO, WITNESS " stage=RECEIPT_WRITE_FAILED\n");
	close(fd);
}

static int sampled_usb_state(void)
{
	char state[32];
	int fd = open("/sys/class/udc/" UDC "/state", O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
	ssize_t size;

	if (fd < 0)
		return -errno;
	size = read(fd, state, sizeof(state));
	int result = size < 0 ? -errno : -EAGAIN;
	if (size == 13 && !memcmp(state, "not attached\n", 13))
		result = -ENOLINK;
	if (size == 11 && !memcmp(state, "configured\n", 11))
		result = 0;
	close(fd);
	return result;
}

static _Noreturn void observe_gadget(void)
{
	struct timespec epoch, now;
	int five = 0, twenty_five = 0, configured = 0;

	if (clock_gettime(CLOCK_MONOTONIC, &epoch))
		park("CLOCK", errno);
	dprintf(STDERR_FILENO, WITNESS " stage=GADGET_BOUND\n");
	for (;;) {
		if (clock_gettime(CLOCK_MONOTONIC, &now))
			park("CLOCK", errno);
		long long ms = (now.tv_sec - epoch.tv_sec) * 1000LL +
			(now.tv_nsec - epoch.tv_nsec) / 1000000;
		int rc = sampled_usb_state();
		if (!rc && !configured) {
			configured = 1;
			mark_stage(Y2Q_CONFIGURED, 0);
		}
		if (ms >= 5000 && !five) {
			five = 1;
			mark_stage(Y2Q_STATE_5S, rc);
		}
		if (ms >= 25000 && !twenty_five) {
			twenty_five = 1;
			mark_stage(Y2Q_STATE_25S, rc);
		}
		if (ms >= 90000)
			park("USB_OBSERVATION_ENDED", 0);
		usleep(250000);
	}
}
