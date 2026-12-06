/* Fixed RAM copy from the reopened BOOT, made before entering installed Debian. */
#include "g0q_oled_supply_blob.h"

static void stage_supply_reader(void)
{
	store_file("/newroot/run/trial/display-supply", "PENDING\n", 8, 0444);
	store_file("/newroot/run/trial/display-reader.ko", supply_ko, sizeof(supply_ko), 0400);
}

static void record_supply_once(void)
{
	char line[144];
	int fd, size, err;
	ssize_t n;
	char tail;

	fd = open("/run/trial/display-reader.ko", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
	must(fd, "open sealed display reader");
	err = syscall(SYS_finit_module, fd, "", 0) < 0 ? errno : 0;
	must(close(fd), "close sealed display reader");
	if (err) {
		size = snprintf(line, sizeof(line), "LOAD-ERROR %d\n", -err);
	} else {
		fd = open("/sys/module/g0q_oled_supply_probe/parameters/snapshot",
			  O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
		if (fd < 0) {
			size = snprintf(line, sizeof(line), "READ-ERROR %d\n", -errno);
		} else {
			n = read(fd, line, sizeof(line)-1);
			err = n < 0 ? errno : 0;
			if (!err && (n == 0 || line[n-1] != '\n' || read(fd, &tail, 1) != 0))
				err = EPROTO;
			must(close(fd), "close cached snapshot");
			size = err ? snprintf(line, sizeof(line), "READ-ERROR %d\n", -err) : (int)n;
		}
	}
	if (size <= 0 || size >= (int)sizeof(line))
		fail("invalid display snapshot size");
	store_file("/run/trial/display-supply.next", line, size, 0444);
	must(rename("/run/trial/display-supply.next", "/run/trial/display-supply"), "publish display observation");
}
