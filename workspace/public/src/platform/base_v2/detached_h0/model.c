#include "model.h"
#include <limits.h>
#include <string.h>

#define OUT(action, name, value, limit) ((struct result){action, name, value, limit})

/* Sensor validity comes from an independent reader. No radio or PC liveness input. */
struct result supervise(struct health h)
{
    if (!h.sensors_ok) return OUT(POWER_DOWN, "sensor_valid", 0, 1);
    if (h.cpu_age_ms < 0 || h.battery_age_ms < 0 || h.probe_age_ms < 0)
        return OUT(POWER_DOWN, "age_min_ms", h.cpu_age_ms < 0 ? h.cpu_age_ms :
                   h.battery_age_ms < 0 ? h.battery_age_ms : h.probe_age_ms, 0);
    if (h.cpu_age_ms >= 2000) return OUT(POWER_DOWN, "cpu_age_ms_lt", h.cpu_age_ms, 2000);
    if (h.battery_age_ms >= 35000)
        return OUT(POWER_DOWN, "gauge_age_ms_lt", h.battery_age_ms, 35000);
    if (h.cpu_mc >= 65000) return OUT(POWER_DOWN, "cpu_mc_lt", h.cpu_mc, 65000);
    if (h.battery_mc >= 45000) return OUT(POWER_DOWN, "battery_mc_lt", h.battery_mc, 45000);
    if (h.displayed_soc <= 35) return OUT(POWER_DOWN, "soc_gt", h.displayed_soc, 35);
    if (h.cpu_age_ms >= 750) return OUT(POWER_DOWN, "coordinator_cpu_ms_lt", h.cpu_age_ms, 750);
    /* Rescue often starts because storage is unusable. Never let that
     * persistent fault hide the failure of RAM supervision itself. */
    if (h.rescue && h.probe_age_ms >= 5000)
        return OUT(POWER_DOWN, "local_probe_ms_lt", h.probe_age_ms, 5000);
    if (h.storage_fault) return OUT(h.rescue ? HUMAN : RESCUE, "storage_fault", 1, 0);
    if (h.probe_age_ms >= 5000)
        return OUT(REBOOT, "local_probe_ms_lt", h.probe_age_ms, 5000);
    if (!h.unit_fault) return OUT(LOCAL, "local", 1, 1);
    if (h.restarts < 3) return OUT(RESTART_UNIT, "starts_used", h.restarts, 3);
    return OUT(h.rescue ? HUMAN : REBOOT, "starts_lt", h.restarts, 3);
}

/* Advisory only. Lack of readbacks must not be converted into an assumed mode.
 * No H0 return value authorizes a switch. Only the original owner may manage
 * an OFF interval. A new boot has no implicit right to resume charging. */
struct result window(struct reading s)
{
    if (s.soc256 < 0) return OUT(OBSERVE, "soc256_min", s.soc256, 0);
    if (s.soc256 > UINT16_MAX) return OUT(OBSERVE, "soc256_max", s.soc256, UINT16_MAX);
    if (s.uncertain) return OUT(OBSERVE, "uncertain", 1, 0);
    if (s.age_ms < 0) return OUT(OBSERVE, "age_min_ms", s.age_ms, 0);
    if (s.age_ms >= 5000) return OUT(OBSERVE, "age_ms_lt", s.age_ms, 5000);
    if (s.cpu_mc >= 65000) return OUT(OBSERVE, "cpu_mc_lt", s.cpu_mc, 65000);
    if (s.battery_mc < 18000) return OUT(OBSERVE, "battery_mc_min", s.battery_mc, 18000);
    if (s.battery_mc >= 42000) return OUT(OBSERVE, "battery_mc_lt", s.battery_mc, 42000);
    if (s.voltage_uv < 2000000) return OUT(OBSERVE, "voltage_uv_min", s.voltage_uv, 2000000);
    if (s.voltage_uv > 5000000) return OUT(OBSERVE, "voltage_uv_max", s.voltage_uv, 5000000);
    if (s.mode != 4 && s.mode != 5) return OUT(OBSERVE, "mode_4_or_5", s.mode, 5);
    if (!s.wired) return OUT(OBSERVE, "wired_input", 0, 1);
    if (!s.protected_path_verified) return OUT(OBSERVE, "path_verified", 0, 1);
    if (s.soc256 / 256 <= 35) return OUT(OBSERVE, "soc_gt", s.soc256 / 256, 35);
    if (s.mode == 4) {
        if (s.detail != 0x38) return OUT(OBSERVE, "idle_detail", s.detail, 0x38);
        if (!s.owned_stop) return OUT(OBSERVE, "owned_stop", 0, 1);
        if (s.soc256 <= 60*256) return OUT(WOULD_RESUME, "resume_soc256", s.soc256, 60*256);
    } else {
        if (s.detail < 0x30) return OUT(OBSERVE, "detail_min", s.detail, 0x30);
        if (s.detail > 0x34) return OUT(OBSERVE, "detail_max", s.detail, 0x34);
        if (s.soc256 >= 80*256) return OUT(WOULD_STOP, "stop_soc256", s.soc256, 80*256);
    }
    return OUT(KEEP, "mode", s.mode, s.mode);
}

/* One pair for the entire machine, shared across releases. An additive
 * generation and CRC detect tears. A replayed good pair is undetectable.
 * The real storage protocol, release signatures and barriers are separate. */
struct header {
    uint64_t generation;
    uint32_t used, role;
};
static const uint32_t role = 0x44544830; /* DTH0 synthetic namespace */

static uint32_t crc(const uint8_t *p)
{
    uint32_t v = UINT32_MAX;
    for (unsigned i = 0; i < BLOCK - 4; ++i) {
        v ^= p[i];
        for (int b = 0; b < 8; ++b)
            v = (v >> 1) ^ ((0u - (v & 1)) & 0xedb88320u);
    }
    return ~v;
}

static void encode(uint8_t *page, struct attempt state)
{
    struct header h = {state.generation, state.used, role};
    memset(page, 0, BLOCK);
    memcpy(page, &h, sizeof h);
    uint32_t check = crc(page);
    memcpy(page + BLOCK - 4, &check, 4);
}

void sample_medium(struct medium *m)
{
    encode(m->page[0], (struct attempt){0, 0});
    encode(m->page[1], (struct attempt){1, 0});
}

struct result inspect(const struct medium *m, struct attempt *out)
{
    struct header h[2];
    for (unsigned i = 0; i < 2; ++i) {
        uint32_t stored, actual = crc(m->page[i]);
        memcpy(&stored, m->page[i] + BLOCK - 4, 4);
        memcpy(h+i, m->page[i], sizeof h[i]);
        if (stored != actual) return OUT(RESCUE, "page_crc", stored, actual);
        if (h[i].role != role) return OUT(RESCUE, "role", h[i].role, role);
        if ((h[i].generation & 1) != i)
            return OUT(RESCUE, "page_parity", h[i].generation & 1, i);
        if (h[i].used > TRIES) return OUT(RESCUE, "spent_max", h[i].used, TRIES);
    }
    unsigned n = h[1].generation > h[0].generation;
    struct header latest = h[n], prior = h[1-n];
    uint64_t delta = latest.generation - prior.generation;
    if (delta != 1) return OUT(RESCUE, "generation_delta", delta, 1);
    if (latest.generation >= INT64_MAX)
        return OUT(RESCUE, "generation_lt", latest.generation, INT64_MAX);
    if (latest.used && latest.used != prior.used + 1)
        return OUT(RESCUE, "spent_next", latest.used, prior.used + 1);
    *out = (struct attempt){latest.generation, latest.used};
    return OUT(OK, "spent", latest.used, TRIES);
}

/* One early owner. A complete durable debit and matching reread precede
 * any normal launch. No retry after an uncertain write, even to the other page. */
static struct result publish(struct medium *m, struct attempt next, unsigned prefix,
                             bool synced, bool readback)
{
    uint8_t data[BLOCK];
    struct attempt found;
    if (prefix > BLOCK) return OUT(RESCUE, "bytes_max", prefix, BLOCK);
    if (next.generation >= INT64_MAX)
        return OUT(RESCUE, "generation_lt", next.generation, INT64_MAX);
    encode(data, next);
    memcpy(m->page[next.generation & 1], data, prefix);
    if (prefix != BLOCK) return OUT(RESCUE, "bytes", prefix, BLOCK);
    if (!synced) return OUT(RESCUE, "durable", 0, 1);
    if (!readback) return OUT(RESCUE, "readback", 0, 1);
    struct result r = inspect(m, &found);
    if (r.action != OK) return r;
    if (found.generation != next.generation)
        return OUT(RESCUE, "sequence", found.generation, next.generation);
    if (found.used != next.used) return OUT(RESCUE, "debit", found.used, next.used);
    return r;
}

struct result admit(struct medium *m, unsigned prefix, bool synced,
                    bool readback, struct boot *owner)
{
    if (owner->decided) return OUT(RESCUE, "already_decided", 1, 0);
    owner->decided = true;
    struct attempt s;
    struct result r = inspect(m, &s);
    if (r.action != OK) return r;
    if (s.used >= TRIES) return OUT(RESCUE, "spent_lt", s.used, TRIES);
    ++s.generation;
    ++s.used;
    r = publish(m, s, prefix, synced, readback);
    if (r.action == OK) owner->ticket = s;
    return r;
}

struct result close_clean(struct medium *m, struct attempt t, unsigned seconds,
                          bool local_health, bool quiesced, bool approved)
{
    struct attempt s;
    struct result r = inspect(m, &s);
    if (r.action != OK) return r;
    if (s.generation != t.generation) return OUT(RESCUE, "ticket_gen", t.generation, s.generation);
    if (!s.used || s.used != t.used) return OUT(RESCUE, "ticket_used", t.used, s.used);
    if (seconds < DWELL_S) return OUT(RESCUE, "stable_s_min", seconds, DWELL_S);
    if (!local_health) return OUT(RESCUE, "healthy", 0, 1);
    if (!quiesced) return OUT(RESCUE, "quiesced", 0, 1);
    if (!approved) return OUT(RESCUE, "approved_close", 0, 1);
    return publish(m, (struct attempt){s.generation+1, 0}, BLOCK, true, true);
}
