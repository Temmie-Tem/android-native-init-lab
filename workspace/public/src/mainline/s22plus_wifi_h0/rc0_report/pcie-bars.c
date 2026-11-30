/* Read PCI resource metadata without opening the endpoint's MMIO files. */
#include <ctype.h>
#include <errno.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct resource {
	uint64_t start, end, flags;
};

static bool read_number(char **cursor, uint64_t *number)
{
	char *s = *cursor, *end;

	while (*s == ' ' || *s == '\t')
		s++;
	if (strncmp(s, "0x", 2) || !isxdigit((unsigned char)s[2]))
		return false;
	errno = 0;
	*number = strtoull(s, &end, 16);
	if (errno || (*end != ' ' && *end != '\t' && *end != '\n'))
		return false;
	*cursor = end;
	return true;
}

static bool read_row(FILE *file, struct resource *r)
{
	char line[96], *cursor = line;

	return file && fgets(line, sizeof(line), file) &&
	       read_number(&cursor, &r->start) && read_number(&cursor, &r->end) &&
	       read_number(&cursor, &r->flags) && !strcmp(cursor, "\n");
}

static void print_record(const struct resource *r)
{
	/* Linux ioport.h resource type, disabled and unset flags. */
	if (r && !r->start && !r->end && !r->flags)
		fputs("zero_record", stdout);
	else if (r && (r->flags & 0x1f00) == 0x0200 && !(r->flags & 0x30000000) &&
		 r->start && r->end >= r->start)
		printf("memory_%" PRIu64, r->end - r->start + 1);
	else
		fputs("unmeasured", stdout);
}

int main(int argc, char **argv)
{
	struct resource rows[3];
	FILE *file = argc == 2 ? fopen(argv[1], "r") : NULL;
	unsigned int count = 0;

	while (count < 3 && read_row(file, &rows[count]))
		count++;
	if (file)
		fclose(file);
	fputs("PCIE_BARS bar0=", stdout);
	print_record(count >= 1 ? &rows[0] : NULL);
	fputs(" bar2=", stdout);
	print_record(count == 3 ? &rows[2] : NULL);
	putchar('\n');
	return 0;
}
