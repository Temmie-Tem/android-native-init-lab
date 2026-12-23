// SPDX-License-Identifier: GPL-2.0-only
/* Diskless QEMU /init. Observe the kernel's own linux,dummy-virt self-test. */
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/klog.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <unistd.h>

int main(void)
{
	static char buf[1 << 20];
	int fd, n;
	const char *attrs[] = { "status", "bandwidth", "dram" };

	if (getpid() != 1 || mount("devtmpfs", "/dev", "devtmpfs", 0, NULL))
		return 1;
	fd = open("/dev/ttyAMA0", O_WRONLY | O_NOCTTY);
	if (fd < 0 || dup2(fd, 2) < 0)
		return 2;
	n = klogctl(3, buf, sizeof(buf) - 1);
	if (n > 0 && strstr(buf, "S4_MODEL missing silent demand floor cooling release PASS"))
		dprintf(2, "S4_MODEL PASS\n");
	else
		dprintf(2, "check=S4_MODEL value=missing limit=PASS log_bytes=%d\n", n);
	if (mount("sysfs", "/sys", "sysfs", 0, NULL) || chdir("/sys/devices/server3")) {
		perror("sysfs");
	} else {
		for (unsigned int i = 0; i < sizeof(attrs)/sizeof(*attrs); i++) {
			fd = open(attrs[i], O_RDONLY);
			n = read(fd, buf, sizeof(buf) - 1);
			if (n > 0)
				dprintf(2, "%s %.*s\n", attrs[i], n, buf);
			else
				dprintf(2, "check=%s value=%d limit=>0\n", attrs[i], n);
			close(fd);
		}
	}
	reboot(RB_POWER_OFF);
	return 1;
}
