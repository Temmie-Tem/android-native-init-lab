// SPDX-License-Identifier: GPL-2.0
/* Diskless ARM64 VM only. Both sides of the USB link live in dummy_hcd.
 * No host route, IP configuration, client identity or production payload.
 */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <net/if.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

static long ms(void)
{
	struct timespec t;
	clock_gettime(CLOCK_BOOTTIME, &t);
	return t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static void check(const char *name, long value, long expected)
{
	if (value == expected)
		return;
	dprintf(2, "VM_FAIL check=%s value=%ld expected=%ld errno=%d ms=%ld\n",
		name, value, expected, errno, ms());
	reboot(RB_POWER_OFF);
	_exit(1);
}

static int open_file(const char *path, int flags)
{
	int fd = open(path, flags);
	if (fd < 0)
		check(path, fd, 0);
	return fd;
}

static void put(const char *name, const char *text)
{
	int fd = open_file(name, O_WRONLY);
	check(name, write(fd, text, strlen(text)), strlen(text));
	close(fd);
}

static long number(const char *path)
{
	char buf[48] = {};
	int fd = open_file(path, O_RDONLY);
	ssize_t n = read(fd, buf, sizeof(buf) - 1);
	close(fd);
	if (n <= 0)
		check(path, n, 1);
	return strtol(buf, NULL, 10);
}

static void insert(const char *file, const char *options)
{
	int fd = open_file(file, O_RDONLY);
	check(file, syscall(SYS_finit_module, fd, options, 0), 0);
	close(fd);
}

static void up(const char *name)
{
	int fd = socket(AF_INET, SOCK_DGRAM, 0);
	struct ifreq req = {};
	snprintf(req.ifr_name, sizeof(req.ifr_name), "%s", name);
	check("get_flags", ioctl(fd, SIOCGIFFLAGS, &req), 0);
	req.ifr_flags |= IFF_UP;
	check("if_up", ioctl(fd, SIOCSIFFLAGS, &req), 0);
	close(fd);
}

static int find_host(char *name)
{
	DIR *dir = opendir("/sys/class/net");
	struct dirent *e;
	if (!dir)
		check("netdir", -errno, 0);
	while ((e = readdir(dir))) {
		char path[320], drv[512] = {};
		snprintf(path, sizeof(path), "/sys/class/net/%s/device/driver", e->d_name);
		if (readlink(path, drv, sizeof(drv)-1) < 0 || !strstr(drv, "/cdc_ncm"))
			continue;
		if (strlen(e->d_name) < IFNAMSIZ)
			strcpy(name, e->d_name);
		break;
	}
	closedir(dir);
	return name[0] != 0;
}

#define PARAM "/sys/module/cdc_ncm/parameters/"
int main(void)
{
	if (getpid() != 1)
		return 2;
	if (mount("devtmpfs", "/dev", "devtmpfs", 0, NULL))
		return 3;
	int console = open("/dev/ttyAMA0", O_WRONLY | O_NOCTTY);
	if (console < 0 || dup2(console, 2) < 0)
		return 4;
	check("proc", mount("proc", "/proc", "proc", 0, NULL), 0);
	check("sys", mount("sysfs", "/sys", "sysfs", 0, NULL), 0);
	check("config", mount("configfs", "/config", "configfs", 0, NULL), 0);
	int lose = number("/loss");
	int late = !access("/late", F_OK), early = !access("/unbind", F_OK);
	char option[32];
	snprintf(option, sizeof(option), "lose=%d", lose);
	insert("/mii.ko", "");
	insert("/usbnet.ko", "");
	insert("/cdc_ether.ko", "");
	insert("/cdc_ncm.ko", option);
	insert("/cdc-acm.ko", "");
	insert("/trial.ko", "");
	insert("/dummy_hcd.ko", "is_high_speed=1");
	check("udc", access("/sys/class/udc/dummy_udc.0", F_OK), 0);
	check("create", mkdir("/config/usb_gadget/lab", 0700), 0);
	check("gadget", chdir("/config/usb_gadget/lab"), 0);
	put("idVendor", "0x1d6b");
	put("idProduct", "0x0104");
	put("bcdUSB", "0x0200");
	put("bDeviceClass", "0xef");
	put("bDeviceSubClass", "0x02");
	put("bDeviceProtocol", "0x01");
	put("max_speed", "high-speed");
	check("configuration", mkdir("configs/c.1", 0700), 0);
	check("function", mkdir("functions/trial.usb0", 0700), 0);
	check("acm", mkdir("functions/acm.console", 0700), 0);
	check("link_ncm", symlink("functions/trial.usb0", "configs/c.1/ncm"), 0);
	check("link_acm", symlink("functions/acm.console", "configs/c.1/acm"), 0);
	put("UDC", "dummy_udc.0");
	char name[IFNAMSIZ] = {}, path[64];
	long start = ms();
	while (!find_host(name) && ms()-start < 8000)
		usleep(20000);
	if (!name[0])
		check("enumeration_ms", ms()-start, 8000);
	snprintf(path, sizeof(path), "/sys/class/net/%s/carrier", name);
	if (!late)
		up(name);
	int tty = open_file("/dev/ttyACM0", O_RDWR | O_NONBLOCK | O_NOCTTY);
	usleep(700000);
	/* An enumerated composite can wait for the Wi-Fi route indefinitely
	 * with carrier off. No positive CONNECT is due before guest IFF_UP. */
	if (!late)
		check("before_guest_up", number(path), 0);
	check("before_guest_positive", number(PARAM "positive"), 0);
	dprintf(2, "VM_WAIT host_up=%d acm_open=1 positive=0\n", !late);
	start = ms();
	up("usb0");
	if (late) {
		/* Leave the interrupt endpoint unpolled across refresh #1. */
		usleep(2600000);
		check("unpolled_positive", number(PARAM "positive"), 0);
		up(name);
	}
	long first = -1;
	while (ms()-start < (early ? 500 : 8100)) {
		if (number(path) && first < 0)
			first = ms()-start;
		usleep(25000);
	}
	dprintf(2, "VM_LINK first_ms=%ld carrier=%ld positive=%ld speed=%ld dropped=%ld\n",
		first, number(path), number(PARAM "positive"), number(PARAM "speed_seen"),
		number(PARAM "dropped"));
	close(tty);
	put("UDC", "\n");
	check("unlink", unlink("configs/c.1/ncm"), 0);
	check("release", rmdir("functions/trial.usb0"), 0);
	if (early)
		usleep(2600000);
	dprintf(2, "VM_END\n");
	reboot(RB_POWER_OFF);
	return 1;
}
