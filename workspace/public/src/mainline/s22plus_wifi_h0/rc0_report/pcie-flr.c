/* Optional read-only BCM4389 PCIe capability observation for the RC0 report. */
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#include <linux/pci_regs.h>

static bool read_bytes(int fd, unsigned int offset, uint8_t *data, size_t length)
{
	return pread(fd, data, length, offset) == (ssize_t)length;
}

static bool is_bcm4389(int fd)
{
	uint8_t id[4];

	return read_bytes(fd, PCI_VENDOR_ID, id, sizeof(id)) &&
	       id[0] == 0xe4 && id[1] == 0x14 && id[2] == 0x41 && id[3] == 0x44;
}

static const char *observe_flr(int fd)
{
	bool visited[PCI_CFG_SPACE_SIZE / 4] = { false };
	uint8_t header_type, status, offset;
	uint8_t cap[4], devcap[4];

	if (!is_bcm4389(fd) ||
	    !read_bytes(fd, PCI_HEADER_TYPE, &header_type, 1) ||
	    (header_type & 0x7f) != PCI_HEADER_TYPE_NORMAL ||
	    !read_bytes(fd, PCI_STATUS, &status, 1) || !(status & PCI_STATUS_CAP_LIST) ||
	    !read_bytes(fd, PCI_CAPABILITY_LIST, &offset, 1))
		return "unmeasured";

	while (offset >= PCI_STD_HEADER_SIZEOF && !(offset & 3) && !visited[offset / 4]) {
		visited[offset / 4] = true;
		if (!read_bytes(fd, offset, cap, sizeof(cap)))
			break;
		if (cap[0] == PCI_CAP_ID_EXP) {
			unsigned int version = cap[PCI_EXP_FLAGS] & PCI_EXP_FLAGS_VERS;
			unsigned int type = (cap[PCI_EXP_FLAGS] & PCI_EXP_FLAGS_TYPE) >> 4;

			if ((version != 1 && version != 2) ||
			    (type != PCI_EXP_TYPE_ENDPOINT && type != PCI_EXP_TYPE_LEG_END) ||
			    offset + PCI_EXP_DEVCAP + sizeof(devcap) > PCI_CFG_SPACE_SIZE ||
			    !read_bytes(fd, offset + PCI_EXP_DEVCAP, devcap, sizeof(devcap)) ||
			    (devcap[0] == 255 && devcap[1] == 255 && devcap[2] == 255 && devcap[3] == 255) ||
			    !is_bcm4389(fd))
				break;
			return (devcap[3] & (PCI_EXP_DEVCAP_FLR >> 24)) ? "present" : "absent";
		}
		offset = cap[PCI_CAP_LIST_NEXT];
	}
	return "unmeasured";
}

int main(int argc, char **argv)
{
	const char *result = "unmeasured";
	int fd;

	if (argc != 2)
		return 2;
	fd = open(argv[1], O_RDONLY | O_CLOEXEC);
	if (fd >= 0) {
		result = observe_flr(fd);
		close(fd);
	}
	puts(result);
	return 0;
}
