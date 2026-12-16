/* H0 only. No controller, media access, platform calls or reboot here.
 * Include after the existing handoff.inc command_from credential decoder. */
#ifndef SOAK_RAM_GUARD_H
#define SOAK_RAM_GUARD_H
#include <stdio.h>
#include <string.h>
#include "../../mainline/s22plus_soak_h0/guard.h"

struct ram_owner {
    struct deadline_pair alarms;
    pid_t child;
    int retired;
};

static int ram_open(struct ram_owner *owner)
{
    uint64_t epoch = 0;
#ifdef USER_MODE
    epoch = boot_ns(); /* user emulation inherits the host's boot clock */
#endif
    return !owner->retired && !owner->child &&
        start_pair(&owner->alarms, epoch+820*NS_S, epoch+43420*NS_S);
}

struct ram_ready {
    uint32_t op;
    int32_t pid;
};

struct ram_witness {
    uint64_t battery_ms, cpu_ms, ping_ms;
    int battery_mc, peak_mc;
    int permitted, station, armed, same_boot;
};

/* Positive census in both namespaces. Reject truncation and unknown file
 * systems. This does not attest absence of a raw writer in a candidate.
 * That separately depends on a reviewed no-storage executable and archive. */
static int ram_mounts(FILE *stream)
{
    char line[4096];
    unsigned found = 0;
    while (fgets(line, sizeof line, stream)) {
        char path[256], type[32], *sep = strstr(line, " - ");
        if (!sep || !strchr(line, '\n') ||
            sscanf(line, "%*u %*u %*u:%*u %*s %255s", path) != 1 ||
            sscanf(sep, " - %31s", type) != 1) return 0;
        if (!strcmp(type, "proc")) found |= !strcmp(path, "/proc");
        else if (!strcmp(type, "sysfs")) found |= !strcmp(path, "/sys") ? 2u : 0u;
        else if (!strcmp(type, "configfs") && !strcmp(path, "/config")) continue;
        else if (strcmp(type, "tmpfs") && strcmp(type, "ramfs") &&
                 strcmp(type, "rootfs") && strcmp(type, "devtmpfs") &&
                 strcmp(type, "devpts")) return 0;
    }
    return feof(stream) && !ferror(stream) && found == 3;
}

static int ram_namespace(pid_t pid)
{
    char path[64];
    snprintf(path, sizeof path, "/proc/%d/mountinfo", pid);
    FILE *f = fopen(path, "re");
    if (!f) return 0;
    int ok = ram_mounts(f);
    return fclose(f) == 0 && ok;
}

/* PID 1 names its coordinator exactly once on the private pre-fork
 * seqpacket. No storage-phase opcode is legal. No caller supplies a deadline. */
static int ram_name(struct ram_owner *owner, int fd)
{
    struct ram_ready msg;
    if (owner->retired || owner->child || owner->alarms.phase != SHORT_ARMED ||
        !command_from(fd, &msg, sizeof msg, 1) ||
        msg.op != 'R' || msg.pid <= 1) {
        owner->retired = 1;
        return 0;
    }
    owner->child = msg.pid;
    return 1;
}

static int ram_fresh(const struct ram_witness *w, uint64_t now)
{
    return now >= 60000 && now < 105000 && w->permitted == 1 &&
        w->same_boot == 1 && w->station == 1 && w->armed == 1 &&
        w->battery_mc >= 0 && w->battery_mc < 45000 &&
        w->peak_mc > 0 && w->peak_mc < 70000 &&
        w->battery_ms && w->battery_ms <= now && now - w->battery_ms < 65000 &&
        w->cpu_ms && w->cpu_ms <= now && now - w->cpu_ms < 750 &&
        w->ping_ms && w->ping_ms <= now && now - w->ping_ms < 10000;
}

/* The guardian owns the witness, independently of the one-byte child
 * request. Any false return ends this boot's experiment through its owner. */
static int ram_promote(struct ram_owner *owner, int fd, const struct ram_witness *w)
{
    char op;
    if (owner->retired) return 0;
    owner->retired = 1;
    if (owner->child <= 1 || !command_from(fd, &op, 1, owner->child) ||
        op != 'L' || !ram_namespace(1) || !ram_namespace(owner->child) ||
        !ram_fresh(w, now_ms())) return 0;
    return arm_shadow(&owner->alarms) && verify_shadow(&owner->alarms) &&
        ram_fresh(w, now_ms()) && switch_pair(&owner->alarms) &&
        ram_fresh(w, now_ms());
}
#endif
