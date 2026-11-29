/* Optional read-only PCIe capability observations for the RC0 report. */
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <linux/pci_regs.h>

static bool read_bytes(int fd, unsigned int offset, uint8_t *data, size_t length)
{
	return pread(fd, data, length, offset) == (ssize_t)length;
}

static bool matches_id(int fd, const char *expected)
{
	uint8_t id[4];
	char actual[10];

	if (!read_bytes(fd, PCI_VENDOR_ID, id, sizeof(id)) ||
	    (id[0] == 255 && id[1] == 255))
		return false;
	snprintf(actual, sizeof(actual), "%02x%02x:%02x%02x", id[1], id[0], id[3], id[2]);
	return !strcmp(actual, expected);
}

static bool read_cap_field(int fd, const char *expected, bool root, unsigned int field,
			   uint8_t *data, size_t len)
{
	bool visited[PCI_CFG_SPACE_SIZE / 4] = { false };
	uint8_t header_type, status, offset, cap[4];

	if (!matches_id(fd, expected) ||
	    !read_bytes(fd, PCI_HEADER_TYPE, &header_type, 1) ||
	    (header_type & 0x7f) != (root ? PCI_HEADER_TYPE_BRIDGE : PCI_HEADER_TYPE_NORMAL) ||
	    !read_bytes(fd, PCI_STATUS, &status, 1) || !(status & PCI_STATUS_CAP_LIST) ||
	    !read_bytes(fd, PCI_CAPABILITY_LIST, &offset, 1))
		return false;

	while (offset >= PCI_STD_HEADER_SIZEOF && !(offset & 3) && !visited[offset / 4]) {
		visited[offset / 4] = true;
		if (!read_bytes(fd, offset, cap, sizeof(cap)))
			break;
		if (cap[0] == PCI_CAP_ID_EXP) {
			unsigned int version = cap[PCI_EXP_FLAGS] & PCI_EXP_FLAGS_VERS;
			unsigned int type = (cap[PCI_EXP_FLAGS] & PCI_EXP_FLAGS_TYPE) >> 4;
			unsigned int next = cap[PCI_CAP_LIST_NEXT];
			unsigned int start = offset + field;
			bool endpoint = type == PCI_EXP_TYPE_ENDPOINT || type == PCI_EXP_TYPE_LEG_END;

			if ((version != 1 && version != 2) ||
			    (root ? type != PCI_EXP_TYPE_ROOT_PORT : !endpoint) ||
			    start + len > PCI_CFG_SPACE_SIZE ||
			    (next > offset && next < start + len))
				break;
			return read_bytes(fd, start, data, len) && matches_id(fd, expected);
		}
		offset = cap[PCI_CAP_LIST_NEXT];
	}
	return false;
}

static const char *observe_flr(int fd)
{
	uint8_t devcap[4];

	if (!read_cap_field(fd, "14e4:4441", false, PCI_EXP_DEVCAP, devcap, sizeof(devcap)) ||
	    (devcap[0] == 255 && devcap[1] == 255 && devcap[2] == 255 && devcap[3] == 255))
		return "unmeasured";
	return (devcap[3] & (PCI_EXP_DEVCAP_FLR >> 24)) ? "present" : "absent";
}

static void print_link_status(int fd, const char *expected, bool root)
{
	uint8_t bytes[2];
	unsigned int word;

	if (fd < 0 || !read_cap_field(fd, expected, root, PCI_EXP_LNKSTA, bytes, sizeof(bytes)) ||
	    (bytes[0] == 255 && bytes[1] == 255)) {
		puts("unmeasured");
		return;
	}
	word = bytes[0] | ((unsigned int)bytes[1] << 8);
	printf("word=0x%04x speed_code=%u width=%u", word, word & PCI_EXP_LNKSTA_CLS,
	       (word & PCI_EXP_LNKSTA_NLW) >> PCI_EXP_LNKSTA_NLW_SHIFT);
	if (root)
		printf(" training_bit=%u", !!(word & PCI_EXP_LNKSTA_LT));
	putchar('\n');
}

static void print_link_power(int fd, const char *expected, bool root)
{
	uint8_t bytes[4];
	unsigned int ctl, status;

	if (fd < 0 || !read_cap_field(fd, expected, root, PCI_EXP_LNKCTL, bytes, sizeof(bytes))) {
		puts("unmeasured");
		return;
	}
	ctl = bytes[0] | ((unsigned int)bytes[1] << 8);
	status = bytes[2] | ((unsigned int)bytes[3] << 8);
	if (ctl == 0xffff || status == 0xffff) {
		puts("unmeasured");
		return;
	}
	printf("control=0x%04x status=0x%04x aspm=%u common_clock=%u slot_clock=%u\n",
	       ctl, status, ctl & PCI_EXP_LNKCTL_ASPMC,
	       !!(ctl & PCI_EXP_LNKCTL_CCC), !!(status & PCI_EXP_LNKSTA_SLC));
}

int main(int argc, char **argv)
{
	bool root = argc == 4;
	bool power = (argc == 3 && !strcmp(argv[1], "--link-power")) ||
		     (root && !strcmp(argv[1], "--root-link-power"));
	bool status = (argc == 3 && !strcmp(argv[1], "--link-status")) ||
		      (root && !strcmp(argv[1], "--root-link-status"));
	int fd;

	if (argc != 2 && !power && !status)
		return 2;
	fd = open(argv[argc - 1], O_RDONLY | O_CLOEXEC);
	if (power)
		print_link_power(fd, root ? argv[2] : "14e4:4441", root);
	else if (status)
		print_link_status(fd, root ? argv[2] : "14e4:4441", root);
	else
		puts(fd >= 0 ? observe_flr(fd) : "unmeasured");
	if (fd >= 0)
		close(fd);
	return 0;
}
