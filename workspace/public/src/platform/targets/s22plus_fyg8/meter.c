/* FYG8 userspace sensor library. Only sysfs reads. No load or power control. */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "meter.h"

#define THERMAL_ROOT "/sys/class/thermal"
#define FREQ_ROOT "/sys/devices/system/cpu"
static const char *const labels[] = {
    "cpu0-thermal", "cpu1-thermal", "cpu2-thermal", "cpu3-thermal",
    "cpu4-top-thermal", "cpu4-bottom-thermal", "cpu5-top-thermal",
    "cpu5-bottom-thermal", "cpu6-top-thermal", "cpu6-bottom-thermal",
    "cpu7-top-thermal", "cpu7-middle-thermal", "cpu7-bottom-thermal",
    "cpuss0-thermal", "cpuss1-thermal", "cpuss3-thermal", "cpuss4-thermal"
};
static uint64_t now(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_BOOTTIME, &t)) return 0;
    return 1000ULL*t.tv_sec + t.tv_nsec/1000000;
}

static int attr(const char *fmt, unsigned index, const char *key, char out[64])
{
    char path[160], extra;
    int n = snprintf(path, sizeof path, fmt, index, key);
    if (n < 0 || n >= (int)sizeof path) return 0;
    int fd = open(path, O_NOFOLLOW|O_CLOEXEC|O_RDONLY);
    if (fd < 0) return 0;
    ssize_t got = read(fd, out, 63);
    int complete = got > 1 && out[got-1] == '\n' && !memchr(out, 0, got)
                   && read(fd, &extra, 1) == 0;
    close(fd);
    if (complete) out[got-1] = 0;
    return complete;
}

static int match(const char *fmt, unsigned index, const char *key, const char *value)
{
    char buf[64];
    return attr(fmt, index, key, buf) && !strcmp(buf, value);
}

static int number(const char *fmt, unsigned index, const char *key,
                  unsigned min, unsigned max, unsigned *v)
{
    char buf[64];
    if (!attr(fmt, index, key, buf) || !*buf || buf[strspn(buf, "0123456789")]) return 0;
    errno = 0;
    unsigned long x = strtoul(buf, NULL, 10);
    if (errno || x < min || x > max) return 0;
    *v = x;
    return 1;
}

#define ZONE THERMAL_ROOT "/thermal_zone%u/%s"
#define POLICY_PATH FREQ_ROOT "/cpu%u/cpufreq/%s"
enum fault discover(struct meter *m)
{
    if (m->seen || m->failed) return m->failed = LATCHED;
    DIR *dir = opendir(THERMAL_ROOT);
    if (!dir) return m->failed = TOPOLOGY;
    for (;;) {
        errno = 0;
        struct dirent *d = readdir(dir);
        if (!d) {
            if (errno) m->failed = TOPOLOGY;
            break;
        }
        if (strncmp(d->d_name, "thermal_zone", 12)) continue;
        const char *suffix = d->d_name+12;
        char buf[64];
        if (!*suffix || strlen(suffix)>3 || suffix[strspn(suffix,"0123456789")] ||
            (suffix[0]=='0' && suffix[1])) { m->failed = TOPOLOGY; break; }
        unsigned id = atoi(suffix);
        if (id>255 || !attr(ZONE,id,"type",buf)) { m->failed = TOPOLOGY; break; }
        for (int i=0; i<17; i++) if (!strcmp(buf,labels[i])) {
            if (m->seen & (1U<<i)) m->failed = TOPOLOGY;
            m->seen |= 1U<<i;
            m->zone[i] = id;
        }
    }
    closedir(dir);
    if (m->failed || m->seen != 0x1ffff) return m->failed = TOPOLOGY;
    return OK;
}

enum fault sample(struct meter *m, struct reading *r, int warming, int policy_due)
{
    if (m->failed || m->seen != 0x1ffff) return m->failed = LATCHED;
    uint64_t start = now();
    *r = (struct reading){0};
    for (int i=0; i<17; i++) {
        if (!match(ZONE,m->zone[i],"type",labels[i]) ||
            !number(ZONE,m->zone[i],"temp",1000,125000,&r->mc[i])) return m->failed = THERMAL;
        if (r->mc[i] >= ((warming || !m->samples) ? 45000U : 70000U)) return m->failed = TOO_HOT;
    }
    if (policy_due || !m->samples) {
        const unsigned base[] = {0,4,7};
        const char *groups[] = {"0 1 2 3","4 5 6","7"};
        const char *keys[] = {"scaling_cur_freq","cpuinfo_cur_freq","scaling_max_freq"};
        for (int i=0; i<3; i++) {
            unsigned p = base[i];
            if (!match(POLICY_PATH,p,"related_cpus",groups[i]) ||
                !match(POLICY_PATH,p,"scaling_driver","qcom-cpufreq-hw") ||
                !match(POLICY_PATH,p,"scaling_governor","schedutil")) return m->failed = POLICY;
            for (int j=0; j<3; j++)
                if (!number(POLICY_PATH,p,keys[j],100000,4000000,&r->khz[i][j]))
                    return m->failed = POLICY;
        }
    }
    r->ms = now();
    if (!start || r->ms-start >= 200 || (m->samples && (r->ms<=m->last || r->ms-m->last>=750)))
        return m->failed = STALE;
    m->last = r->ms;
    m->samples++;
    return OK;
}
