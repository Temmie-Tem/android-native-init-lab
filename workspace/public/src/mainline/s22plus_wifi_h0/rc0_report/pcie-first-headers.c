/* First userspace header samples on the fixed g0q PCI path. The time window
 * includes the lengthy retry interval of the PCI core. These timestamps bound
 * our individual reads, including when both functions already exist at start. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

struct function {
    const char *name, *bdf, *suffix, *vendor, *device, *class;
    bool sampled;
};

static uint64_t boot_us(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_BOOTTIME, &t))
        exit(2);
    return (uint64_t)t.tv_sec * 1000000 + t.tv_nsec / 1000;
}

static bool same_attr(int dir, const char *key, const char *expected)
{
    char value[24];
    int fd = openat(dir, key, O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return false;
    ssize_t n = read(fd, value, sizeof(value));
    close(fd);
    return n == (ssize_t)strlen(expected) && !memcmp(value, expected, n);
}

static bool same_link(const char *host, const char *link, const char *expected)
{
    char path[PATH_MAX], resolved[PATH_MAX];
    int n = snprintf(path, sizeof(path), "%s/%s", host, link);
    return n >= 0 && n < (int)sizeof(path) &&
           realpath(path, resolved) && !strcmp(resolved, expected);
}

static bool matches(int dir, const struct function *fn, const char *driver)
{
    char fdpath[64], host[PATH_MAX];
    snprintf(fdpath, sizeof(fdpath), "/proc/self/fd/%d", dir);
    ssize_t n = readlink(fdpath, host, sizeof(host) - 1);
    if (n <= 0 || n == (ssize_t)sizeof(host) - 1)
        return false;
    host[n] = 0;
    size_t suffix = strlen(fn->suffix);
    if ((size_t)n <= suffix || strcmp(host + n - suffix, fn->suffix))
        return false;
    host[n - suffix] = 0;
    return same_link(host, "of_node", "/sys/firmware/devicetree/base/soc@0/pcie@1c00000") &&
           same_link(host, "driver", driver) &&
           same_attr(dir, "vendor", fn->vendor) && same_attr(dir, "device", fn->device) &&
           same_attr(dir, "class", fn->class);
}

static void sample(int bus, struct function *fn, const char *driver)
{
    if (fn->sampled)
        return;
    int dir = openat(bus, fn->bdf, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (dir < 0)
        return;
    if (matches(dir, fn, driver)) {
        unsigned char header[4];
        uint64_t before = boot_us();
        int config = openat(dir, "config", O_RDONLY | O_CLOEXEC);
        ssize_t n = config < 0 ? -1 : pread(config, header, sizeof(header), 0);
        uint64_t after = boot_us();
        if (config >= 0)
            close(config);
        char value[16] = "unreadable";
        if (n == sizeof(header))
            snprintf(value, sizeof(value), "%02x%02x:%02x%02x",
                     header[1], header[0], header[3], header[2]);
        else if (n >= 0)
            strcpy(value, "short");
        printf("FIRST role=%s before_us=%" PRIu64 " after_us=%" PRIu64 " header=%s\n",
               fn->name, before, after, value);
        fn->sampled = true;
    }
    close(dir);
}

int main(void)
{
    const char *driver = "/sys/bus/platform/drivers/qcom-pcie";
    struct function root = { "root", "0000:00:00.0", "/pci0000:00/0000:00:00.0",
                             "0x17cb\n", "0x0110\n", "0x060400\n", false };
    struct function endpoint = { "endpoint", "0000:01:00.0",
        "/pci0000:00/0000:00:00.0/0000:01:00.0", "0x14e4\n", "0x4441\n", "0x028000\n", false };
    int bus = open("/sys/bus/pci/devices", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (bus < 0)
        return 2;
    uint64_t start = boot_us(), deadline = start + 90000000;
    printf("WINDOW start_us=%" PRIu64 " deadline_us=%" PRIu64 "\n", start, deadline);
    unsigned scans = 0;
    while (boot_us() < deadline) {
        scans++;
        sample(bus, &root, driver);
        sample(bus, &endpoint, driver);
        if (root.sampled && endpoint.sampled)
            break;
        uint64_t next = boot_us() + 200000;
        if (next > deadline)
            next = deadline;
        struct timespec wake = { .tv_sec = next / 1000000, .tv_nsec = (next % 1000000) * 1000 };
        int rc;
        do {
            rc = clock_nanosleep(CLOCK_BOOTTIME, TIMER_ABSTIME, &wake, NULL);
        } while (rc == EINTR);
        if (rc)
            return 3;
    }
    printf("WINDOW_END observed_us=%" PRIu64 " scans=%u root=%d endpoint=%d\n",
           boot_us(), scans, root.sampled, endpoint.sampled);
    close(bus);
    return 0;
}
