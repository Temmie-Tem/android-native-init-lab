/* H0 wire v2, little-endian ARM64. All time fields fit in 12 hours. */
#include <stdint.h>
#define SLOTS 32
#define PROCESSES 16
#define ZONES 17
enum stop { OK, HOT, LEASE, KEEPALIVE, SENSOR, LOST_LINK };
struct rss { uint32_t pid, kib; };
struct sample {
    uint32_t seq, elapsed_ms, boot_ms, uptime_s;
    int32_t battery_mc, skin_mc, cpu_mc, soc, current_ua, charging;
    uint32_t available_kib, slab_kib, load_milli;
    int32_t link, rssi_dbm, rate_kbps, lease_s;
    uint32_t renew, dhcp_fail, supplicant, disconnect, gtk, rekey_fail;
    uint32_t brcm_errors, kernel_errors, dmesg_delta, overruns;
    uint32_t kicks, kick_ok, reason, processes, omitted;
    struct rss rss[PROCESSES];
    uint32_t zones_mc[ZONES]; /* FYG8 V2 meter label order */
};
_Static_assert(sizeof(struct sample) == 324, "wire v2");
struct meter {
    uint32_t expiry, last_kick, last_seq;
    uint32_t binding[4]; /* station tuple stays local, never transmitted */
    struct sample current;
};
uint32_t clock_ms(void);
void message(struct meter *m, const char *line);
void lease(struct meter *m, unsigned now, unsigned seconds, const uint32_t tuple[4], int renew);
void radio(struct meter *m, const char *iw);
void power(struct meter *m, int battery_mc, int skin_mc, int soc, int current_ua,
           int charging, const uint32_t zones[ZONES]);
void watchdog(struct meter *m, unsigned now, int active, int ack);
void snapshot(struct meter *m, unsigned elapsed, struct sample *out);
