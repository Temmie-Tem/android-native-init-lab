// SPDX-License-Identifier: GPL-2.0-only
// Read-only RAM guest sampler. No sensor transactions, network setup or device nodes.
#define _GNU_SOURCE
#include <ctype.h>
#include <errno.h>
#include <glob.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define NS 1000000000LL
#define CPU "/sys/devices/system/cpu/"
static FILE *logfile;

static int64_t stamp(clockid_t id)
{
    struct timespec t;
    if (clock_gettime(id, &t)) {
        fprintf(stderr, "check=clock errno=%d limit=0\n", errno);
        exit(1);
    }
    return t.tv_sec * NS + t.tv_nsec;
}

static void until(int64_t ns)
{
    struct timespec t = {ns / NS, ns % NS};
    int e;
    do {
        e = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, NULL);
    } while (e == EINTR);
    if (e) {
        fprintf(stderr, "check=sleep errno=%d limit=0\n", e);
        exit(1);
    }
}

// One section per source. Missing attributes remain visible to the client.
// Do not read debugfs, live PMIC accessors, memory addresses or packet contents.
static void sample(const char *path)
{
    fprintf(logfile, "@file %s\n", path);
    FILE *f = fopen(path, "re");
    if (!f) {
        fprintf(logfile, "@error %d\n", errno);
        return;
    }
    char *line = NULL;
    size_t cap = 0;
    ssize_t n;
    while ((n = getline(&line, &cap, f)) > 0) {
        // Server5 pads unused minute slots with NULs.
        for (ssize_t i = 0; i < n; i++)
            if (!line[i]) line[i] = ' ';
        while (n && isspace((unsigned char)line[n-1])) n--;
        if (n) fprintf(logfile, ":%.*s\n", (int)n, line);
    }
    if (ferror(f)) fprintf(logfile, "@error %d\n", errno);
    free(line);
    fclose(f);
}

static void scan(const char *pattern)
{
    glob_t g = {0};
    int e = glob(pattern, GLOB_BRACE, NULL, &g);
    for (size_t i = 0; i < g.gl_pathc; i++) sample(g.gl_pathv[i]);
    if (e) fprintf(logfile, "@glob %s %d\n", pattern, e);
    globfree(&g);
}

static void snapshot(const char *name)
{
    fprintf(logfile, "@%s %" PRId64 "\n", name, stamp(CLOCK_BOOTTIME));
    sample("/proc/stat");
    sample("/proc/interrupts");
    sample("/proc/softirqs");
    sample("/proc/diskstats");
    sample("/proc/net/dev");
    sample("/proc/vmstat");
    sample("/proc/meminfo");
    sample("/proc/pressure/cpu");
    sample("/proc/pressure/io");
    sample("/proc/pressure/memory");
    sample("/proc/self/schedstat");
    sample(CPU "online");
    scan(CPU "cpu[0-9]*/cpuidle/state*/{name,disable,usage,time,rejected}");
    scan("/sys/class/wakeup/wakeup*/{name,active_count,event_count,wakeup_count}");
    scan(CPU "cpufreq/policy*/{scaling_cur_freq,scaling_max_freq,scaling_governor}");
}

static void power(int g0q)
{
    fprintf(logfile, "@sample %" PRId64 "\n", stamp(CLOCK_BOOTTIME));
    if (g0q) {
        sample("/server4-health");
        sample("/sys/devices/server3/bandwidth");
    } else {
        sample("/sys/kernel/y2q_status");
        sample("/sys/kernel/y2q_panel");
    }
}

// Runnable-to-userspace proxy, independent of the deadline timer. The child
// normally blocks again during the pause. Includes pipe and syscall costs.
static void wake_latency(void)
{
    int req[2], ack[2], status;
    int64_t when, ns[256];
    char c;
    if (pipe(req) || pipe(ack)) {
        printf("@error_wake errno=%d limit=0\n",errno);
        return;
    }
    pid_t pid = fork();
    if (pid == 0) {
        close(req[1]);
        close(ack[0]);
        while (read(req[0], &c, 1) == 1) {
            when = stamp(CLOCK_MONOTONIC);
            if (write(ack[1], &when, sizeof when) != sizeof when) _exit(1);
        }
        _exit(0);
    }
    close(req[0]);
    close(ack[1]);
    size_t n = 0;
    if (pid > 0) {
        for (; n < 256; n++) {
            until(stamp(CLOCK_MONOTONIC) + 5000000);
            int64_t start = stamp(CLOCK_MONOTONIC);
            if (write(req[1],"w",1)!=1 || read(ack[0], &when, sizeof when)!=sizeof when) break;
            ns[n] = when-start;
        }
    }
    close(req[1]);
    close(ack[0]);
    if (pid > 0 && waitpid(pid,&status,0)==pid && status==0 && n==256) {
        for (size_t i=0; i<n; i++) printf("@wake %" PRId64 "\n", ns[i]);
    } else {
        printf("@error_wake samples=%zu limit=256\n",n);
    }
}

int main(int argc, char **argv)
{
    char *end = NULL;
    long sec = argc == 3 ? strtol(argv[2], &end, 10) : -1;
    if (!end || *end || sec < 1 || sec > 1800) {
        fprintf(stderr, "check=seconds value=%s limit=1..1800\n", argc==3 ? argv[2] : "missing");
        return 2;
    }
    int g0q = !strcmp(argv[1], "g0q");
    if (!g0q && strcmp(argv[1], "y2q")) {
        fprintf(stderr, "check=profile value=%s limit=g0q|y2q\n", argv[1]);
        return 2;
    }
    char *data = NULL;
    size_t size = 0;
    logfile = open_memstream(&data, &size);
    if (!logfile) {
        fprintf(stderr,"check=buffer errno=%d limit=0\n", errno);
        return 1;
    }
    struct utsname u = {0};
    uname(&u);
    printf("@hello %s %s %u %ld\n", argv[1], u.release, getuid(), sysconf(_SC_CLK_TCK));
    fflush(stdout);
    // Let upload activity drain. Buffer the entire passive phase off the wire.
    until(stamp(CLOCK_MONOTONIC) + 2*NS);
    snapshot("begin");
    const int64_t finish = stamp(CLOCK_MONOTONIC) + sec*NS;
    for (;;) {
        power(g0q);
        int64_t next = stamp(CLOCK_MONOTONIC) + 3119000000LL;
        if (next >= finish) break;
        until(next);
    }
    until(finish);
    power(g0q);
    snapshot("end");
    if (g0q) sample("/server5-health");
    if (ferror(logfile) || fclose(logfile)) {
        fprintf(stderr,"check=record errno=%d limit=0\n", errno);
        return 1;
    }
    // Active latency phase uses relative-to-now deadlines to avoid catch-up bursts.
    int64_t late[256];
    for (size_t i = 0; i < 256; i++) {
        int64_t due = stamp(CLOCK_MONOTONIC) + 20000000;
        until(due);
        late[i] = stamp(CLOCK_MONOTONIC) - due;
    }
    wake_latency();
    for (size_t i = 0; i < 256; i++) printf("@late %" PRId64 "\n", late[i]);
    printf("@echo 256\n");
    fflush(stdout);
    alarm(60);
    for (int i = 0; i < 256; i++) {
        int got = getchar();
        if (got != 'p') {
            fprintf(stderr,"check=echo_byte value=%d limit=%d\n", got, 'p');
            return 1;
        }
        putchar('p');
        fflush(stdout);
    }
    alarm(0);
    if (fwrite(data, 1, size, stdout) != size) {
        fprintf(stderr,"check=output errno=%d limit=0\n", errno);
        return 1;
    }
    free(data);
    puts("@done");
    return fflush(stdout) == EOF;
}
