#include "meter.h"
#include <dirent.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/sysinfo.h>
#include <time.h>

uint32_t clock_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_BOOTTIME, &t)) return UINT32_MAX;
    return t.tv_sec * 1000u + t.tv_nsec / 1000000;
}

/* These counters receive only the current interval's events. Never copy
 * SSIDs, kernel text, addresses, keys or process command lines into a frame. */
void message(struct meter *m, const char *line)
{
    struct sample *s = &m->current;
    if (strstr(line, "CTRL-EVENT-") || strstr(line, "WPA: ")) {
        s->supplicant++;
        if (strstr(line, "CTRL-EVENT-DISCONNECTED")) s->disconnect++;
        if (strstr(line, "Group rekeying completed")) s->gtk++;
        if (strstr(line, "Group Key Handshake failed")) s->rekey_fail++;
        return;
    }
    unsigned seq;
    if (sscanf(line, "%*u,%u,", &seq) != 1 || seq <= m->last_seq) return;
    if (m->last_seq && seq > m->last_seq+1) s->overruns += seq-m->last_seq-1;
    m->last_seq = seq;
    s->dmesg_delta++;
    if (strstr(line, "brcmfmac") && (strstr(line, "error") || strstr(line, "timeout")))
        s->brcm_errors++;
    /* /dev/kmsg prefix contains facility * 8 + severity. */
    char *end;
    unsigned long pri = strtoul(line, &end, 10);
    if (end != line && *end == ',' && (pri & 7) <= 3) s->kernel_errors++;
}

void lease(struct meter *m, unsigned now, unsigned seconds, const uint32_t tuple[4], int renew)
{
    if (!tuple || renew != !!m->expiry || seconds < 120 || seconds > 604800 ||
        (renew && (now >= m->expiry || memcmp(m->binding, tuple, sizeof m->binding)))) {
        m->current.dhcp_fail++;
        m->current.reason = LEASE;
        return;
    }
    memcpy(m->binding, tuple, sizeof m->binding);
    if (m->expiry) m->current.renew++;
    m->expiry = now + seconds;
}

/* Observe the calibrated producer's values. A callback cannot pet a
 * watchdog, set a charger state or change a lease on an interface. */
void watchdog(struct meter *m, unsigned now, int active, int ack)
{
    m->current.kick_ok = active && ack;
    if (!m->current.kick_ok) m->current.reason = KEEPALIVE;
    else {
        m->last_kick = now;
        m->current.kicks++;
    }
}

void power(struct meter *m, int battery_mc, int skin_mc, int soc, int current_ua,
           int charging, const uint32_t zones[ZONES])
{
    struct sample *s = &m->current;
    s->battery_mc = battery_mc;
    s->skin_mc = skin_mc;
    s->soc = soc;
    s->current_ua = current_ua;
    s->charging = charging;
    s->cpu_mc = 0;
    for (unsigned i=0; i<ZONES; i++) {
        s->zones_mc[i] = zones[i];
        if (zones[i] < 1000 || zones[i] > 125000) s->reason = SENSOR;
        else if (zones[i] > (unsigned)s->cpu_mc) s->cpu_mc = zones[i];
    }
    if (battery_mc < 0 || soc < 0 || soc > 100 || skin_mc < 0 || charging < 0 || charging > 2)
        s->reason = SENSOR;
    if (battery_mc >= 45000 || s->cpu_mc >= 70000) s->reason = HOT;
}

void radio(struct meter *m, const char *iw)
{
    struct sample *s = &m->current;
    const char *signal = strstr(iw, "signal:");
    const char *rate = strstr(iw, "tx bitrate:");
    s->link = !strncmp(iw, "Connected to ", 13);
    s->rssi_dbm = s->rate_kbps = 0;
    if (!s->link) return;
    int dbm;
    double mbps;
    if (!signal || !rate || sscanf(signal, "signal: %d", &dbm) != 1 ||
        sscanf(rate, "tx bitrate: %lf", &mbps) != 1 || dbm < -127 || dbm > 0 ||
        !(mbps > 0 && mbps <= 100000)) {
        s->reason = SENSOR;
        return;
    }
    s->rssi_dbm = dbm;
    s->rate_kbps = (int)(mbps * 1000 + 0.5);
}

static unsigned field(const char *path, const char *name)
{
    unsigned n = 0;
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    char buf[256];
    while (fgets(buf, sizeof buf, f))
        if (!strncmp(buf, name, strlen(name))) {
            n = strtoul(buf + strlen(name), NULL, 10);
            break;
        }
    fclose(f);
    return n;
}

static void memory(struct sample *s)
{
    s->available_kib = field("/proc/meminfo", "MemAvailable:");
    s->slab_kib = field("/proc/meminfo", "Slab:");
    DIR *d = opendir("/proc");
    if (!d || !s->available_kib || !s->slab_kib) {
        if (d) closedir(d);
        s->reason = SENSOR;
        return;
    }
    struct dirent *e;
    while ((e = readdir(d))) {
        unsigned pid = strtoul(e->d_name, NULL, 10);
        if (!pid) continue;
        char path[64];
        snprintf(path, sizeof path, "/proc/%u/status", pid);
        unsigned kib = field(path, "VmRSS:");
        if (!kib) continue;
        if (s->processes == PROCESSES) s->omitted++;
        else s->rss[s->processes++] = (struct rss){pid, kib};
    }
    closedir(d);
}

void snapshot(struct meter *m, unsigned elapsed, struct sample *out)
{
    struct sample *s = &m->current;
    unsigned now = elapsed / 1000;
    struct sysinfo info;
    if (sysinfo(&info)) {
        *out = *s;
        out->reason = SENSOR;
        return;
    }
    s->seq++;
    s->elapsed_ms = elapsed;
    s->boot_ms = clock_ms();
    s->uptime_s = info.uptime;
    s->load_milli = (info.loads[0] * 1000) >> SI_LOAD_SHIFT;
    s->lease_s = now < m->expiry ? m->expiry - now : 0;
    if (s->battery_mc >= 45000 || s->cpu_mc >= 70000) s->reason = HOT;
    else if (s->battery_mc < 0 || s->soc < 0 || s->soc > 100) s->reason = SENSOR;
    else if (!s->kick_ok || now - m->last_kick > 10) s->reason = KEEPALIVE;
    else if (!s->lease_s && s->reason != LEASE) {
        s->dhcp_fail++;
        s->reason = LEASE;
    } else if (!s->link && !s->reason) s->reason = LOST_LINK;
    *out = *s;
    if (out->boot_ms == UINT32_MAX) out->reason = SENSOR;
    memory(out);
    s->dmesg_delta = 0;
}
