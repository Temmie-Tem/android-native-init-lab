/* Offline ARM64 trace generator. Only the bus, clock and poll inputs are
 * simulated. The owner poll guard, MX policy and snapshot come from the build. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <assert.h>
#include <errno.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

enum stimulus {
    QUIET, EDGE, BEGIN_EDGE, GAP, DEPART, UNREADABLE,
    READ_ERROR, NOT_OPEN, NO_VBUS, DCP, SOURCE, FINAL_GAP,
    CLOCK_FAULT, STROBE_FAULT, WRITE_OK, TIMEOUT, WRONG_ECHO, WRITE_ERROR
};
static enum stimulus input;
static unsigned tick, limit, sample, udc_reads;
static uint64_t elapsed, ready;
static uint8_t command;
static int clock_fault;

static uint64_t now_ms(void) { return elapsed; }
static uint64_t mx_now(void) {
    if (!clock_fault) return now_ms();
    clock_fault = 0;
    return UINT64_MAX;
}
static uint8_t mx_udc_state(void);
static int mx_raw_read(uint8_t, uint8_t, uint8_t *, uint16_t);
static int mx_raw_write(uint8_t, const uint8_t *, uint16_t);
/* The mailbox ignores the return of nanosleep. Exercise interrupted waits. */
static int interrupted(const struct timespec *delay, struct timespec *left) {
    (void)delay; (void)left; errno = EINTR; return -1;
}
#define nanosleep interrupted
#define MX_FAKE 1
#include "route.inc"
#undef nanosleep

static uint8_t mx_udc_state(void) {
    ++udc_reads;
    if (input <= GAP) return sample;
    if (input == DEPART) return tick == 1 ? MX_UDC_ATTACHED : sample;
    if (input == UNREADABLE) return tick == 1 ? MX_UDC_ERROR : sample;
    if (tick == 2 && udc_reads == 3) {
        if (input == FINAL_GAP) return sample;
        if (input == CLOCK_FAULT) clock_fault = 1;
    }
    return tick == 3 ? sample : MX_UDC_NOT_ATTACHED;
}

static int mx_raw_read(uint8_t addr, uint8_t reg, uint8_t *buf, uint16_t len) {
    memset(buf, 0, len);
    if (addr == MX_PMIC_ADDR) {
        *buf = reg ? MX_PMIC_REV_LOW3 : MX_PMIC_ID_EXPECTED;
        return 0;
    }
    if (addr != MX_USBC_ADDR) return 0;
    switch (reg) {
    case MX_UIC_INT:
        if (command) {
            if (command == MX_CTRL1_WRITE && input == TIMEOUT) return 0;
            *buf = MX_APCMDRES | (tick == 0 && input == BEGIN_EDGE ? 1 : 0);
        } else if (tick == 1 && input == EDGE) *buf = 1;
        else if ((tick == 1 && input == GAP) ||
                 (tick == 2 && udc_reads == 2 && input == FINAL_GAP)) return -1;
        break;
    case MX_BC_STATUS:
        /* A slow read can finish after tick admission has closed. */
        if (tick == 2 && input >= READ_ERROR && elapsed < ready) elapsed = ready;
        *buf = input == NO_VBUS ? 0 : MX_BC_VBUSDET | (input == DCP ? 3 : MX_CHGTYP_CDP);
        break;
    case MX_CC_STATUS0:
        *buf = input == SOURCE ? 2 : MX_CC_STAT_SINK;
        break;
    case MX_AP_DATAIN0:
        assert(len == 2);
        buf[0] = command == MX_CTRL1_WRITE && input == WRONG_ECHO ? 0 : command;
        buf[1] = input == NOT_OPEN ? 0 : MX_COM_OPEN;
        command = 0;
        break;
    }
    return 0;
}

static int mx_raw_write(uint8_t addr, const uint8_t *buf, uint16_t len) {
    assert(addr == MX_USBC_ADDR && (len == 2 || len == 3));
    if (buf[0] == MX_AP_DATAOUT0) {
        if (tick == 2 && input == READ_ERROR) return -1;
        if (len == 3 && input == WRITE_ERROR) return -1;
        if (len == 3 && input == STROBE_FAULT) clock_fault = 1;
        command = buf[1];
    }
    return 0;
}

static int timeout_or_stop(struct pollfd *fds, int count, int wait) {
    assert(count == 1 && fds->events == POLLIN && wait == 200);
    if (tick == limit) { errno = EIO; return -1; }
    ++tick;
    udc_reads = 0;
    elapsed += wait;
    return 0;
}
#define poll timeout_or_stop
#include "owner.inc"
#undef poll

static void trial(unsigned start, enum stimulus event, unsigned value, unsigned polls) {
    memset(&mx, 0, sizeof(mx));
    tick = udc_reads = command = clock_fault = 0;
    input = event;
    limit = polls;
    sample = value;
    elapsed = start;
    begin_and_poll();
    snapshot(12, 0);
}

int main(void) {
    unsigned start, delay_until;
    const uint8_t states[] = {1,2,3,4,5,6,7,8,9,254,255};
    while (scanf("%u%u", &start, &delay_until) == 2) {
        ready = delay_until;
        trial(start, QUIET, 1, 0);
        for (unsigned i = 0; i < sizeof(states); ++i) {
            for (int mode = QUIET; mode <= UNREADABLE; ++mode)
                for (unsigned n = 1; n <= 2; ++n) trial(start, mode, states[i], n);
            for (int mode = READ_ERROR; mode <= WRITE_ERROR; ++mode)
                for (unsigned n = 2; n <= 3; ++n) trial(start, mode, states[i], n);
        }
    }
    return ferror(stdin) || ferror(stdout);
}
