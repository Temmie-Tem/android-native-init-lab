/* Fixed RAM copy from the reopened BOOT, made before entering installed Debian. */
#include "g0q_dsi0_panel_off_blob.h"

static void stage_panel_off(void)
{
	store_file("/newroot/run/trial/display-off", "PENDING\n", 8, 0444);
	store_file("/newroot/run/trial/display-off.ko", panel_off_ko, sizeof(panel_off_ko), 0400);
}

/* One synchronous attempt after the first accepted HTTP, SSH and battery sample. */
static void record_panel_off_once(void)
{
	char line[1024];
	int fd, size, err;
	ssize_t n;
	char tail;

	fd = open("/run/trial/display-off.ko", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
	must(fd, "open sealed panel-off module");
	err = syscall(SYS_finit_module, fd, "", 0) < 0 ? errno : 0;
	must(close(fd), "close sealed panel-off module");
	if (err) {
		size = snprintf(line, sizeof(line), "LOAD-ERROR %d\n", -err);
	} else {
		fd = open("/sys/module/g0q_dsi0_panel_off/parameters/result",
			  O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
		if (fd < 0) {
			size = snprintf(line, sizeof(line), "READ-ERROR %d\n", -errno);
		} else {
			n = read(fd, line, sizeof(line)-1);
			err = n < 0 ? errno : 0;
			if (!err && (n == 0 || line[n-1] != '\n' || read(fd, &tail, 1) != 0))
				err = EPROTO;
			must(close(fd), "close cached panel-off result");
			size = err ? snprintf(line, sizeof(line), "READ-ERROR %d\n", -err) : (int)n;
		}
	}
	if (size <= 0 || size >= (int)sizeof(line))
		fail("invalid panel-off result size");
	store_file("/run/trial/display-off.next", line, size, 0444);
	must(rename("/run/trial/display-off.next", "/run/trial/display-off"), "publish panel-off result");
}
