/* Deterministic model tests shared by the PC and the diskless ARM64 VM. */
#include "model.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void exact(const char *check, long long actual, long long limit)
{
    if (actual != limit) {
        fprintf(stderr, "FAIL check=%s value=%lld limit=%lld\n", check, actual, limit);
        exit(1);
    }
}

static void want(struct result r, enum decision action)
{
    if (r.action != action || !r.check) {
        fprintf(stderr, "FAIL check=%s value=%lld limit=%lld action=%d expected=%d\n",
                r.check, (long long)r.value, (long long)r.limit, r.action, action);
        exit(1);
    }
}

static void boots(void)
{
    struct medium m = {0}, saved;
    struct boot one = {0}, two = {0}, next = {0};
    struct attempt a;
    want(admit(&m, BLOCK, true, true, &next), RESCUE);
    sample_medium(&m);
    want(admit(&m, BLOCK, true, true, &one), OK);
    /* Simulate a hang with no callback at all. Recreate only volatile owner. */
    want(admit(&m, BLOCK, true, true, &two), OK);
    exact("second_debit", two.ticket.used, 2);
    saved = m;
    next = (struct boot){0};
    want(admit(&m, BLOCK, true, true, &next), RESCUE);
    want(close_clean(&m, one.ticket, DWELL_S, true, true, true), RESCUE);
    want(close_clean(&m, two.ticket, DWELL_S-1, true, true, true), RESCUE);
    want(close_clean(&m, two.ticket, DWELL_S, false, true, true), RESCUE);
    want(close_clean(&m, two.ticket, DWELL_S, true, false, true), RESCUE);
    want(close_clean(&m, two.ticket, DWELL_S, true, true, false), RESCUE);
    exact("refusals_do_not_write", memcmp(&m, &saved, sizeof m), 0);
    /* Independent successful clean shutdown from the second launch. */
    want(close_clean(&m, two.ticket, DWELL_S, true, true, true), OK);
    want(close_clean(&m, two.ticket, DWELL_S, true, true, true), RESCUE);
    next = (struct boot){0};
    want(admit(&m, BLOCK, true, true, &next), OK);
    exact("refill", next.ticket.used, 1);
    for (int page = 0; page < 2; page++) {
        saved = m;
        saved.page[page][100] ^= 1;
        want(inspect(&saved, &a), RESCUE);
    }
    /* Every short prefix of a second debit. The last acknowledged debit
     * must survive, or the entire pair must be rejected. */
    for (unsigned n = 0; n < BLOCK; ++n) {
        saved = m;
        struct boot owner = {0};
        want(admit(&saved, n, true, true, &owner), RESCUE);
        want(admit(&saved, BLOCK, true, true, &owner), RESCUE);
        struct result r = inspect(&saved, &a);
        if (r.action == OK)
            exact("never_recover_spent_credit", a.used >= 1 && a.used <= TRIES, 1);
        else want(r, RESCUE);
    }
    for (unsigned i = 0; i < 2; i++) {
        saved = m;
        struct boot owner = {0}, restarted = {0};
        want(admit(&saved, BLOCK, i == 0, i != 0, &owner), RESCUE);
        want(admit(&saved, BLOCK, true, true, &owner), RESCUE);
        want(admit(&saved, BLOCK, true, true, &restarted), RESCUE);
    }
    puts("H0 boots two hangs, untrusted media, torn prefixes=4096, sync/readback faults PASS");
}

static void power(void)
{
    struct reading r = {.mode=5, .detail=0x31, .cpu_mc=41000, .battery_mc=30000,
                        .wired=true, .protected_path_verified=true, .voltage_uv=4000000};
    for (int raw = 0; raw <= 65535; ++raw) {
        r.soc256 = raw;
        r.mode = 5;
        r.detail = 0x31;
        want(window(r), raw/256 <= 35 ? OBSERVE : raw >= 80*256 ? WOULD_STOP : KEEP);
        r.mode = 4;
        r.detail = 0x38;
        r.owned_stop = true;
        want(window(r), raw/256 <= 35 ? OBSERVE : raw <= 60*256 ? WOULD_RESUME : KEEP);
    }
    r.soc256 = 60*256;
    r.owned_stop = false;
    want(window(r), OBSERVE);
    r.owned_stop = true;
    r.uncertain = true;
    want(window(r), OBSERVE);
    r.uncertain = false;
    r.age_ms = 5000;
    want(window(r), OBSERVE);
    r.age_ms = 0;
    r.battery_mc = 42000;
    want(window(r), OBSERVE);
    r.battery_mc = 30000;
    r.wired = false;
    want(window(r), OBSERVE);
    r.wired = true;
    r.detail = 0x3b;
    want(window(r), OBSERVE);
    r.detail = 0x38;
    r.protected_path_verified = false;
    want(window(r), OBSERVE);

    struct health h = {.sensors_ok=true, .displayed_soc=80, .battery_mc=29000,
                       .cpu_mc=46000, .probe_age_ms=4999};
    want(supervise(h), LOCAL);
    h.unit_fault = true;
    for (unsigned i = 0; i <= 3; ++i) {
        h.restarts = i;
        want(supervise(h), i < 3 ? RESTART_UNIT : REBOOT);
    }
    h.unit_fault = false;
    h.probe_age_ms = 5000;
    want(supervise(h), REBOOT);
    h.rescue = true;
    want(supervise(h), POWER_DOWN);
    h.storage_fault = true;
    want(supervise(h), POWER_DOWN);
    h.probe_age_ms = 4999;
    want(supervise(h), HUMAN);
    h.rescue = false;
    h.probe_age_ms = 5000;
    want(supervise(h), RESCUE);
    h.battery_age_ms = 35000;
    want(supervise(h), POWER_DOWN);
    h.battery_age_ms = 100;
    h.cpu_age_ms = 750;
    want(supervise(h), POWER_DOWN);
    h.cpu_age_ms = 100;
    h.displayed_soc = 35;
    want(supervise(h), POWER_DOWN);
    h.displayed_soc = 36;
    h.battery_mc = 45000;
    want(supervise(h), POWER_DOWN);
    h.battery_mc = 44999;
    h.cpu_mc = 65000;
    want(supervise(h), POWER_DOWN);
    h.cpu_mc = 64999;
    h.sensors_ok = false;
    want(supervise(h), POWER_DOWN);
    puts("H0 all 65536 SOC words in both modes, safety and restart edges PASS");
}

static void replay(const char *path)
{
    FILE *file = fopen(path, "r");
    exact("fixture_readable", !!file, 1);
    int pct, age, temp, cpu, uv, detail, current;
    unsigned n=0, off=0, low=0, refused=0;
    while (!feof(file)) {
        int fields = fscanf(file, "%d%d%d%d%d%d%d", &pct, &age, &temp, &cpu, &uv, &detail, &current);
        if (fields == EOF) break;
        exact("columns", fields, 7);
        ++n;
        struct reading r = {.soc256=pct*256, .age_ms=age, .battery_mc=temp, .cpu_mc=cpu,
                            .voltage_uv=uv, .detail=detail, .mode=-1};
        struct result observed = window(r);
        want(observed, OBSERVE);
        if (strcmp(observed.check, "mode_4_or_5")) {
            printf("check=%s value=%lld limit=%lld row=%u\n", observed.check,
                   (long long)observed.value, (long long)observed.limit, n);
            ++refused;
            continue;
        }
        /* Counterfactual only. BV21 did not measure the mode. Evaluate both
         * edges of the possible raw range to avoid inventing fractional SOC. */
        r.mode=5;
        r.wired=r.protected_path_verified=true;
        enum decision lo = window(r).action;
        r.soc256 = pct == 100 ? 65535 : pct*256+255;
        if (lo == WOULD_STOP && window(r).action == WOULD_STOP) ++off;
        if (current < 0) ++low;
    }
    exact("fixture_read_error", ferror(file), 0);
    fclose(file);
    exact("fixture_nonempty", n > 0, 1);
    printf("H0 replay rows=%u missing_readbacks=%u projected_stop=%u negative_current=%u other_holds=%u\n",
           n, n-refused, off, low, refused);
}
int main(int argc, char **argv)
{
    exact("argc", argc, 2);
    boots();
    power();
    replay(argv[1]);
    puts("H0 model PASS");
}
