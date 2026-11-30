/* A bounded, read-only snapshot of PCI core messages. The PCI address in a
 * setup message cannot identify the platform driver that produced it. */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

struct identity {
    const char *name, *prefix;
    unsigned count;
    uint64_t first, last;
};

/* Resolve the platform device name from its board OF node. A driver link is
 * a snapshot. A log record has its own timestamp and device metadata. */
struct platform_node {
    const char *role, *path;
    struct stat node;
    unsigned matches;
    char name[NAME_MAX + 1], driver[NAME_MAX + 1];
};

static void platform_snapshot(struct platform_node *nodes, size_t count)
{
    DIR *bus = opendir("/sys/bus/platform/devices");
    for (size_t i = 0; i < count; i++) {
        strcpy(nodes[i].driver, "unknown");
        if (stat(nodes[i].path, &nodes[i].node) < 0)
            nodes[i].node.st_ino = 0;
    }
    if (!bus)
        return;

    struct dirent *entry;
    for (;;) {
        errno = 0;
        entry = readdir(bus);
        if (!entry)
            break;
        char path[NAME_MAX + 16];
        struct stat target;
        snprintf(path, sizeof(path), "%s/of_node", entry->d_name);
        if (fstatat(dirfd(bus), path, &target, 0) < 0)
            continue;
        for (size_t i = 0; i < count; i++) {
            if (!nodes[i].node.st_ino || target.st_ino != nodes[i].node.st_ino ||
                target.st_dev != nodes[i].node.st_dev)
                continue;
            nodes[i].matches++;
            strcpy(nodes[i].name, entry->d_name);
            snprintf(path, sizeof(path), "%s/driver", entry->d_name);
            char link[PATH_MAX];
            ssize_t len = readlinkat(dirfd(bus), path, link, sizeof(link));
            if (len < 0 && errno == ENOENT) {
                strcpy(nodes[i].driver, "none");
            } else if (len > 0 && (size_t)len < sizeof(link)) {
                link[len] = 0;
                const char *base = strrchr(link, '/');
                if (base && strlen(base + 1) <= NAME_MAX)
                    strcpy(nodes[i].driver, base + 1);
            }
        }
    }
    if (errno)
        for (size_t i = 0; i < count; i++)
            nodes[i].matches = 0;
    closedir(bus);
}

static const char *platform_message(const struct platform_node *node, const char *msg,
                                    const char *metadata)
{
    if (node->matches != 1 || !metadata)
        return NULL;
    char device[NAME_MAX + 32];
    snprintf(device, sizeof(device), "\n DEVICE=+platform:%s\n", node->name);
    if (!strstr(metadata, device) || !strstr(metadata, "\n SUBSYSTEM=platform\n"))
        return NULL;
    const char *space = strchr(msg, ' ');
    size_t len = strlen(node->name);
    if (!space || strncmp(space + 1, node->name, len) || strncmp(space + 1 + len, ": ", 2))
        return NULL;
    return space + 1 + len + 2;
}

static void record_time(struct identity *row, uint64_t us)
{
    if (!row->count++)
        row->first = us;
    row->last = us;
}

static const char *sm8450_resource(const char *name)
{
    static const char *const names[] = {
        "cx.lvl", "ebi.lvl", "gfx.lvl", "lcx.lvl", "lmx.lvl", "mmcx.lvl",
        "mx.lvl", "mxc.lvl", "mss.lvl"
    };
    for (size_t i = 0; i < sizeof(names)/sizeof(names[0]); i++)
        if (!strcmp(name, names[i]))
            return names[i];
    return "other";
}

int main(void)
{
    struct identity rows[] = {
        { "root", "pci 0000:00:00.0: [17cb:0110] type 01 class 0x060400", 0, 0, 0 },
        { "endpoint", "pci 0000:01:00.0: [14e4:4441] type 00 class 0x028000", 0, 0, 0 }
    };
#define NODE(role_name, of_path) { .role = role_name, .path = "/sys/firmware/devicetree/base" of_path }
    struct platform_node nodes[] = {
        NODE("rc0", "/soc@0/pcie@1c00000"),
        NODE("rpmhpd", "/soc@0/rsc@17a00000/power-controller"),
        NODE("qmp", "/soc@0/phy@1c06000")
    };
#undef NODE
    struct identity errors[] = {
        { "required_opp_missing", "Missing OPP table, unable to set the required devs", 0, 0, 0 },
        { "rpmh_address_missing", "Could not find RPMh address for resource ", 0, 0, 0 },
        { "rpmh_slave_mismatch", "RPMh slave ID mismatch", 0, 0, 0 }
    };
    platform_snapshot(nodes, sizeof(nodes)/sizeof(nodes[0]));
    for (size_t i = 0; i < sizeof(nodes)/sizeof(nodes[0]); i++)
        printf("PLATFORM_NODE role=%s matches=%u driver_link=%s\n", nodes[i].role,
               nodes[i].matches, nodes[i].matches == 1 ? nodes[i].driver : "unknown");

    int fd = open("/dev/kmsg", O_RDONLY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) {
        printf("PCI_LOG status=unavailable errno=%d\n", errno);
        return 0;
    }
    const char *last_resource = "unobserved";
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
        char *newline = strchr(msg, '\n');
        const char *host = platform_message(&nodes[0], msg, newline);
        const char *power = platform_message(&nodes[1], msg, newline);
        if (newline)
            *newline = 0;
        if (host && !strcmp(host, errors[0].prefix))
            record_time(&errors[0], us);
        size_t prefix_len = strlen(errors[1].prefix);
        if (power && !strncmp(power, errors[1].prefix, prefix_len) && power[prefix_len]) {
            last_resource = sm8450_resource(power + prefix_len);
            record_time(&errors[1], us);
        }
        if (power && !strcmp(power, errors[2].prefix))
            record_time(&errors[2], us);
        for (size_t i = 0; i < sizeof(rows)/sizeof(rows[0]); i++) {
            size_t length = strlen(rows[i].prefix);
            if (!strncmp(msg, rows[i].prefix, length) && (!msg[length] || msg[length]==' ')) {
                record_time(&rows[i], us);
            }
        }
    }
    close(fd);
    printf("PCI_LOG status=%s records=%u leading_gap=%d overruns=%u\n",status,records,leading_loss,gaps);
    for (size_t i = 0; i < sizeof(rows)/sizeof(rows[0]); i++)
        printf("PCI_SETUP role=%s count=%u first_us=%"PRIu64" last_us=%"PRIu64"\n",
               rows[i].name, rows[i].count, rows[i].first, rows[i].last);
    bool complete = records && !strcmp(status, "end") && !leading_loss && !gaps;
    for (size_t i = 0; i < sizeof(errors)/sizeof(errors[0]); i++) {
        if (nodes[i == 0 ? 0 : 1].matches != 1) {
            printf("PLATFORM_ERROR event=%s coverage=unidentified\n", errors[i].name);
            continue;
        }
        printf("PLATFORM_ERROR event=%s seen=%u first_us=%"PRIu64" last_us=%"PRIu64
               " coverage=%s", errors[i].name, errors[i].count, errors[i].first, errors[i].last,
               complete ? "retained" : "partial");
        if (i == 1)
            printf(" last_resource=%s", last_resource);
        putchar('\n');
    }
    return 0;
}
