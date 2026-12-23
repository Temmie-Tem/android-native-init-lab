// SPDX-License-Identifier: MIT
/* Native test. All file, time and I2C operations below are synthetic. */
#define _DEFAULT_SOURCE
#include <assert.h>
#include <fcntl.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <time.h>
#include <unistd.h>

enum fault { NORMAL, NO_RECORD, PASS3_SDP, PASS4, STOCK_FLAGS, LATCHED, RP_MOVES, MIXED,
    CC_EDGE, POST_EDGE, DELAY, BAD_WORD, WRONG_PATH, SWAPPED, WRONG_ID,
    ATTACHED, NO_VBUS, DCP, SOURCE, NO_PIN, WET, SHORT, WET_LATER, STALE,
    TIMEOUT, LATE, MOVED, CHANGED_ROLE, BAD_READ, BAD_WRITE, BAD_POST,
    WRITE_TIMEOUT, POST_TIMEOUT };
static struct {
    enum fault fault;
    int at, partial, calls, stages, triggers, polls, phase, staged, pending, irqs;
    unsigned char ctrl[3];
    long ms;
} bus;
static unsigned cases;
static int dump;

static int fake_open(const char *path, int flags)
{
    static const char *const params[] = {"creation", "matching", "binding", "pd", "state"};
    if (!strcmp(path, "/sys/kernel/y2q_route_receipt")) return bus.fault == NO_RECORD ? -1 : 10;
    if (!strcmp(path, "/dev/i2c-0")) {
        assert(flags == (O_RDWR | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC));
        return 11;
    }
    if (!strcmp(path, "/sys/class/udc/a600000.usb/state")) return 12;
    const char *prefix = "/sys/module/i2c_qcom_geni/parameters/se0_";
    assert(!strncmp(path, prefix, strlen(prefix)));
    for (int i = 0; i < 5; i++) if (!strcmp(path + strlen(prefix), params[i])) return i;
    abort();
}

static int fake_read(int fd, char *dst, size_t len)
{
    static const unsigned facts[] = {0x09010000, 2, 0x0c000000, 0x03000000, 0x0c030000};
    if (fd == 12) return snprintf(dst, len, "%s\n",
        bus.fault == ATTACHED || (bus.stages && bus.fault == MOVED) ? "configured" : "not attached");
    assert(fd >= 0 && fd < 5);
    return snprintf(dst, len, "%u\n", bus.fault == BAD_WORD && fd == 4 ? 0 : facts[fd]);
}

static int fake_write(int fd, const unsigned char *bytes, size_t size)
{
    assert(fd == 10 && size == 8);
    if (dump) {
        for (size_t i = 0; i < size; i++) printf("%02x", bytes[i]);
        puts("");
    }
    return size;
}

static int fake_stat(struct stat *s, int held)
{
    *s = (struct stat){.st_mode=S_IFCHR, .st_rdev=makedev(89, 0),
                       .st_ino=held && bus.fault == SWAPPED};
    return 0;
}

static int fake_ioctl(int fd, unsigned long req, struct i2c_rdwr_ioctl_data *arg)
{
    struct i2c_msg *m = arg->msgs;
    unsigned char *b = m->buf;
    assert(fd == 11 && req == I2C_RDWR && !m->flags);
    assert(!bus.at || bus.calls < bus.at); /* never follow an uncertain transfer */
    if (++bus.calls == bus.at) return bus.partial ? (int)arg->nmsgs - 1 : -1;
    if (arg->nmsgs == 1) {
        assert(m->addr == 0x25 && !bus.pending);
        if (b[0] == 0x21) {
            assert(!bus.staged && bus.phase < 4);
            if (bus.phase == 2) {
                assert(m->len == 3 && b[1] == 6 && b[2] == 9 && bus.stages == 0);
                bus.stages++;
                assert(bus.ms >= 3000 && bus.ctrl[0] == 63 && bus.ctrl[1] == 63);
                if (bus.fault == LATE) bus.ms += 50;
            } else assert(m->len == 2 && b[1] == 5);
            bus.staged = b[1];
        } else {
            assert(m->len == 2 && b[0] == 0x41 && !b[1] && bus.staged);
            if (bus.staged == 6) bus.triggers++;
            assert(bus.triggers <= 1);
            bus.pending = bus.staged;
            bus.staged = 0;
        }
        return 1;
    }
    assert(arg->nmsgs == 2 && m->len == 1 && m[1].addr == m->addr && m[1].flags == I2C_M_RD);
    unsigned char *r = m[1].buf;
    if (m->addr == 0x66) {
        assert(!*b && m[1].len == 2);
        r[0] = bus.fault == PASS3_SDP || bus.fault == PASS4 ? 5 : 0x15;
        r[1] = bus.fault == PASS4 ? 4 : bus.fault == PASS3_SDP || bus.fault == WRONG_ID ? 3 : 2;
        return 2;
    }
    assert(m->addr == 0x25);
    switch (*b) {
    case 2:
        *r = bus.fault == STALE || (bus.fault == LATCHED && !bus.irqs) ? 0xff : 0;
        bus.irqs++;
        if (m[1].len == 2) r[1] = (bus.fault == CC_EDGE && bus.ms >= 200) ||
                                  (bus.fault == POST_EDGE && bus.phase == 3);
        else assert(m[1].len == 1);
        if (bus.pending) {
            bus.polls++;
            *r = bus.fault == MIXED ? 0x81 : 0x80;
            if (bus.fault == TIMEOUT || (bus.fault == DELAY && bus.polls < 100) ||
                (bus.fault == WRITE_TIMEOUT && bus.phase == 2) ||
                (bus.fault == POST_TIMEOUT && bus.phase == 3)) *r = 0;
        }
        break;
    case 8:
        assert(m[1].len == 1);
        *r = bus.fault == NO_VBUS ? 2 : bus.fault == DCP ? 0x83 : 0x82;
        if (bus.fault == PASS3_SDP) *r = 0x81;
        break;
    case 10:
        assert(m[1].len == 2);
        *r = bus.fault == SOURCE || (bus.fault == CHANGED_ROLE && bus.stages)
             ? 0xa2 : bus.fault == NO_PIN ? 1 : 0xa1;
        if (bus.fault == PASS3_SDP) *r = 0x41;
        if (bus.fault == RP_MOVES && bus.ms % 400) *r ^= 0x30;
        r[1] = bus.fault == WET || (bus.fault == WET_LATER && bus.ms >= 1000) ? 2 :
               bus.fault == SHORT ? 0x49 : bus.fault == STOCK_FLAGS ? 9 : 0;
        break;
    case 0x51:
        assert(m[1].len == 2 && bus.pending);
        r[0] = bus.pending;
        if ((bus.fault == BAD_READ && !bus.phase) || (bus.fault == BAD_WRITE && bus.phase == 2) ||
            (bus.fault == BAD_POST && bus.phase == 3)) r[0] ^= 1;
        r[1] = bus.phase == 2 ? 0x55 : bus.ctrl[bus.phase == 3 ? 2 : bus.phase];
        bus.pending = 0;
        bus.phase++;
        break;
    default: abort();
    }
    return 2;
}

#define UDC "a600000.usb"
#define open fake_open
#define read fake_read
#define write(fd, p, n) fake_write(fd, (const unsigned char *)(p), n)
#define close(fd) ((void)(fd))
#define getpid() 1
#define ioctl fake_ioctl
#define clock_gettime(id, t) (*(t) = (struct timespec){bus.ms/1000, (bus.ms%1000)*1000000}, 0)
#define usleep(us) (bus.ms += (us)/1000, 0)
#define lstat(path, s) fake_stat(s, 0)
#define fstat(fd, s) fake_stat(s, 1)
#define realpath(link, p) strcpy(p, bus.fault == WRONG_PATH ? "/wrong" : \
    "/sys/firmware/devicetree/base/soc@0/geniqup@9c0000/i2c@980000")
#include "mux.h"

static int run(enum fault fault, int at, int partial, int first, int fresh, int after)
{
    memset(&bus, 0, sizeof bus);
    bus.fault = fault;
    bus.at = at;
    bus.partial = partial;
    bus.ctrl[0] = first;
    bus.ctrl[1] = fresh;
    bus.ctrl[2] = after;
    attempted = 0;
    memset(initial, 0, sizeof initial);
    first_route = 0x100;
    sample = (struct route_receipt){0};
    mux_once();
    int calls = bus.calls;
    mux_once();
    assert(calls == bus.calls && sample.stage == FINISHED);
    cases++;
    return sample.result;
}

int main(int argc, char **argv)
{
    dump = argc == 2 && !strcmp(argv[1], "--samples");
    assert(run(NORMAL, 0, 0, 63, 63, 9) == VERIFIED && bus.triggers == 1);
    assert(sample.reply == 0x55 && sample.after == 9 && bus.phase == 4);
    int calls = bus.calls;
    for (int i = 1; i <= calls; i++)
        for (int partial = 0; partial <= 1; partial++) {
            assert(run(NORMAL, i, partial, 63, 63, 9) != VERIFIED && bus.calls == i);
            assert(bus.triggers <= 1);
        }
    for (int value = 0; value <= 255; value++) {
        if (value != 63) {
            int expect = value == 9 ? ALREADY_USB : NOT_OPEN;
            assert(run(NORMAL, 0, 0, value, 63, 9) == expect && !bus.stages && bus.phase == 1);
            assert(run(NORMAL, 0, 0, 63, value, 9) == expect && !bus.stages && bus.phase == 2);
            assert(first_route == 63 && sample.before == value);
        }
        if (value != 9)
            assert(run(NORMAL, 0, 0, 63, 63, value) == UNPROVED && bus.triggers == 1);
    }
    for (enum fault f = NO_RECORD; f <= DELAY; f++)
        assert(run(f, 0, 0, 63, 63, 9) == VERIFIED && bus.triggers == 1);
    for (enum fault f = BAD_WORD; f <= POST_TIMEOUT; f++) {
        assert(run(f, 0, 0, 63, 63, 9) != VERIFIED);
        assert(bus.triggers == (f >= BAD_WRITE));
        if (f <= SWAPPED) assert(!bus.calls);
        if (f == TIMEOUT) assert(bus.polls == 100);
        if (f == LATE || f == MOVED || f == CHANGED_ROLE) assert(sample.tx == STAGED);
        if (f == BAD_WRITE || f == WRITE_TIMEOUT)
            assert(sample.result == WRITE_UNCERTAIN && !sample.have_after);
        if (f == WET || f == SHORT) assert(sample.result == SKIP && !bus.phase);
        if (f == WET_LATER) assert(sample.result == CHANGED);
        if (f == BAD_POST || f == POST_TIMEOUT)
            assert(sample.result == UNPROVED && !sample.have_after);
    }
    fprintf(stderr, "%u cases passed, including %d error/short transfer cases\n", cases, 2*calls);
}
