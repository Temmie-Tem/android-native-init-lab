/* Offline arithmetic fixture. A synthetic clock generates counts, never work
 * requests, device commands or real measurements. Also runs as a QEMU init. */
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#include "../s22plus_wdt_h0/session/sustain_packet.inc"

enum {
    SECOND = 1000, WINDOW = 32400 * SECOND, WORK = WINDOW + 10000,
    BEGIN = 16000, END = BEGIN + WORK, EXIT_AT = END + 16000,
    FIRST = BEGIN + 5000, LAST = FIRST + WINDOW,
};
_Static_assert(sizeof(((struct cpu_trace *)0)->scans) == 2, "revisit old scan limit");
_Static_assert(sizeof(((struct cpu_trace *)0)->rows) / sizeof(struct long_sample) == 62,
               "revisit old sample count");

enum issue {
    NORMAL, LATE_START, HOT_START, HOT_BATTERY_START, NO_LEASE, CPU_HOT,
    BATTERY_HOT, MISSED_METER, FROZEN_SCANNER, USB_LOSS, HTTP_LOSS,
    BOOT_CHANGED, STEP_WRAP, LOG_FULL, SEAL_LATE, SENSOR_INVALID, LATEST_START
};

static const char *exercise(enum issue fault)
{
    const uint32_t origin = fault == LATE_START ? 105000 :
                            fault == LATEST_START ? 104950 : 64000;
    const uint32_t lease_ms = fault == NO_LEASE ? 32624999 : 32625000;
    const uint32_t boot = 41;
    uint32_t acks = 0, scans = 0, gauges = 0, samples = 0, gets = 0, checks = 0;
    uint32_t last_meter = 0, last_ack = 0, permission_end = 0;
    uint64_t bytes = 0;
    if (origin >= 105000 || lease_ms < 32625000)
        return "ADMISSION";
    /* Times relative to the service window. No real pacing or GPIO. */
    for (uint32_t t = 0; t <= EXIT_AT; t += 50) {
        uint32_t observed_boot = (fault == BOOT_CHANGED && t >= LAST-1000) ? 42 : boot;
        if (boot != observed_boot)
            return "NEW_BOOT";
        if (t % 5000 == 0 && !(fault == USB_LOSS && t >= LAST-15000)) {
            uint32_t seq = fault == STEP_WRAP ? (uint8_t)acks : acks;
            if (seq != acks)
                return "STEP";
            ++acks;
            last_ack = t;
        }
        if (t - last_ack >= 8000)
            return "CONTROL_LOST";
        if (t % 60000 == 0 && !(fault == MISSED_METER && t >= 32340000)) {
            unsigned battery = fault == HOT_BATTERY_START && !t ? 350 :
                               fault == BATTERY_HOT && t == 32400000 ? 380 : 300;
            if ((!t && battery >= 350) || battery >= 380)
                return "BATTERY";
            last_meter = t;
            ++gauges;
        }
        if (t >= BEGIN && t < END && t % SECOND == 0) {
            if (!gauges || t - last_meter >= 65000)
                return "STALE_METER";
            ++checks;
        }
        if (t > BEGIN && t < END && t >= permission_end)
            return "WORKER_EXPIRED";
        if (t >= 10000 && t <= END && t % 200 == 0 &&
            !(fault == FROZEN_SCANNER && t >= END-2000)) {
            for (int sensor = 0; sensor < 17; ++sensor) {
                unsigned temp = 36500;
                if (sensor == 16) {
                    if (fault == HOT_START && t == BEGIN) temp = 45000;
                    if (fault == CPU_HOT && t == END-200) temp = 70000;
                    if (fault == SENSOR_INVALID && t == END-200) temp = 0;
                }
                if (!temp || temp >= 70000 || (t <= BEGIN && temp >= 45000))
                    return "SENSOR";
            }
            ++scans;
            permission_end = t+700 < END ? t+700 : END;
        }
        if (t >= BEGIN && t <= END && (t-BEGIN) % 10000 == 0)
            ++samples;
        if (t >= FIRST && t < LAST && (t-FIRST) % 250 == 0) {
            if (fault == HTTP_LOSS && t == LAST-250)
                return "HTTP";
            if (fault == LOG_FULL && gets == 65536)
                return "LOG_FULL";
            ++gets;
            bytes += UINT64_C(65536);
        }
        if (fault == NORMAL && (t % 60000 == 0 || t == EXIT_AT))
            printf("N9 point %u %u %u %u %u %u %u %u %u %llu\n",
                   boot, origin+t, t, acks, scans, gauges, samples, checks, gets,
                   (unsigned long long)bytes);
    }
    const uint32_t seal = fault == SEAL_LATE ? 32605000 : origin+EXIT_AT+16000;
    if (seal >= 32605000 || seal >= origin+last_meter+90000)
        return "UNSEALED";
    return "MODEL_COMPLETE";
}

int main(void)
{
    if (getpid() == 1) {
        int serial = open("/fixture-console", O_RDWR | O_NOCTTY);
        if (serial < 0 || dup2(serial, STDOUT_FILENO) < 0)
            for (;;) pause();
    }
    setvbuf(stdout, NULL, _IONBF, 0);
    for (int i = NORMAL; i <= LATEST_START; ++i)
        printf("N9 case %d %s\n", i, exercise(i));
    puts("N9 end");
    if (getpid() == 1)
        for (;;) pause(); /* the host terminates only its disposable VM */
    return 0;
}
