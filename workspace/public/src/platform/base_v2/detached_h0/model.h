/* H0: value and byte-array models. No hardware, device or filesystem handles. */
#pragma once
#include <stdbool.h>
#include <stdint.h>

enum decision { OK, LOCAL, RESTART_UNIT, REBOOT, RESCUE, HUMAN, POWER_DOWN,
                KEEP, WOULD_STOP, WOULD_RESUME, OBSERVE };
struct result {
    enum decision action;
    const char *check;
    int64_t value, limit;
};

struct health {
    int battery_mc, cpu_mc, displayed_soc;
    int64_t battery_age_ms, cpu_age_ms, probe_age_ms;
    bool sensors_ok, storage_fault, rescue, unit_fault;
    unsigned restarts; /* starts already spent within the rate-limit interval */
};
struct result supervise(struct health h);

struct reading {
    int soc256, battery_mc, cpu_mc, voltage_uv, detail;
    int64_t age_ms;
    int mode; /* -1 = not measured */
    bool wired, protected_path_verified, owned_stop, uncertain;
};
struct result window(struct reading s);

enum { BLOCK = 4096, TRIES = 2, DWELL_S = 600 };
struct medium { uint8_t page[2][BLOCK]; };
struct attempt { uint64_t generation; unsigned used; };
struct boot { bool decided; struct attempt ticket; };
/* Fixture provisioning only. An empty medium must never self-initialize. */
void sample_medium(struct medium *m);
struct result inspect(const struct medium *m, struct attempt *out);
struct result admit(struct medium *m, unsigned persisted_prefix, bool synced,
                    bool readback, struct boot *owner);
struct result close_clean(struct medium *m, struct attempt ticket, unsigned seconds,
                          bool local_health, bool quiesced, bool approved);
