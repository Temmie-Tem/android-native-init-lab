/* A bounded, read-only snapshot of PCI core messages. The PCI address in a
 * setup message cannot identify the platform driver that produced it. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

struct identity {
    const char *name, *prefix;
    unsigned count;
    uint64_t first, last;
};

int main(void)
{
    struct identity rows[] = {
        { "root", "pci 0000:00:00.0: [17cb:0110] type 01 class 0x060400", 0, 0, 0 },
        { "endpoint", "pci 0000:01:00.0: [14e4:4441] type 00 class 0x028000", 0, 0, 0 }
    };
    int fd = open("/dev/kmsg", O_RDONLY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) {
        printf("PCI_LOG status=unavailable errno=%d\n", errno);
        return 0;
    }
    char record[16384];
    unsigned records = 0, gaps = 0;
    size_t bytes = 0;
    bool leading_loss = false;
    const char *status = "limit";
    for (unsigned calls = 0; calls < 8192 && bytes < 2U*1024*1024; calls++) {
        ssize_t n = read(fd, record, sizeof(record) - 1);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            if (errno == EPIPE) {
                gaps++;
                continue;
            }
            status = errno == EAGAIN ? "end" : "read_error";
            break;
        }
        if (!n) {
            status = "eof";
            break;
        }
        record[n] = 0;
        bytes += n;
        unsigned priority;
        uint64_t seq, us;
        char *msg = strchr(record, ';');
        if (!msg || sscanf(record, "%u,%"SCNu64",%"SCNu64",", &priority, &seq, &us) != 3) {
            status = "format";
            break;
        }
        if (!records++)
            leading_loss = seq != 0;
        if (priority >> 3)
            continue;
        msg++;
        msg[strcspn(msg, "\n")] = 0;
        for (size_t i = 0; i < sizeof(rows)/sizeof(rows[0]); i++) {
            size_t length = strlen(rows[i].prefix);
            if (!strncmp(msg, rows[i].prefix, length) && (!msg[length] || msg[length]==' ')) {
                if (!rows[i].count++)
                    rows[i].first = us;
                rows[i].last = us;
            }
        }
    }
    close(fd);
    printf("PCI_LOG status=%s records=%u leading_gap=%d overruns=%u\n",status,records,leading_loss,gaps);
    for (size_t i = 0; i < sizeof(rows)/sizeof(rows[0]); i++)
        printf("PCI_SETUP role=%s count=%u first_us=%"PRIu64" last_us=%"PRIu64"\n",
               rows[i].name, rows[i].count, rows[i].first, rows[i].last);
    return 0;
}
