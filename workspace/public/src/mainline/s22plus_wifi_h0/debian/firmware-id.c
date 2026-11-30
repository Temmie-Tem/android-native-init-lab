/* Read brcmfmac's cached firmware ID for the g0q station report. */
#include <linux/ethtool.h>
#include <linux/sockios.h>
#include <net/if.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <unistd.h>

int main(int argc, char **argv)
{
	struct ethtool_drvinfo info = { .cmd = ETHTOOL_GDRVINFO };
	struct ifreq request = { .ifr_data = (void *)&info };
	const char *status = "unobserved";

	if (argc != 2 || !argv[1][0] || strlen(argv[1]) >= IFNAMSIZ)
		return 1;
	strcpy(request.ifr_name, argv[1]);
	int fd = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
	if (fd < 0)
		return 1;
	if (ioctl(fd, SIOCETHTOOL, &request) == 0 &&
	    strncmp(info.driver, "brcmfmac", sizeof(info.driver)) == 0 &&
	    strncmp(info.bus_info, "0000:01:00.0", sizeof(info.bus_info)) == 0) {
		const char *id = info.fw_version;
		if (strnlen(id, sizeof(info.fw_version)) == 11 &&
		    strncmp(id, "01-", 3) == 0 &&
		    strspn(id + 3, "0123456789abcdef") == 8)
			status = strcmp(id, "01-bb38c163") == 0 ? "matches_fyg8" : "different_id";
	}
	close(fd);
	puts(status);
	return 0;
}
