#include "role.h"

#include <assert.h>
#include <linux/i2c.h>
#include <linux/i2c-dev.h>
#include <stdarg.h>
#include <stdio.h>
#include <time.h>

static const unsigned address_reg[] = {
    0x6600, 0x6601, 0x2508, 0x250a, 0x250b, 0x250c, 0x250d, 0x69b2, 0x69b3, 0x69b7, 0x69c3
};
static const uint8_t good[] = {0x15, 0x02, 0x80, 0x61, 0, 1, 0x97, 0x40, 0x60, 0x15, 0x68};
static int reads, clocks, change = -1, fail = -1, return_count, clock_fail;
static unsigned cases;

int __wrap_ioctl(int fd, unsigned long request, ...)
{
    va_list args;
    va_start(args, request);
    struct i2c_rdwr_ioctl_data *x = va_arg(args, struct i2c_rdwr_ioctl_data *);
    va_end(args);
    assert(fd == 17 && request == I2C_RDWR && x->nmsgs == 2 && reads < 20);
    struct i2c_msg *m = x->msgs;
    int n = reads++, i = n < 11 ? n : n - 9;
    assert(!m[0].flags && m[1].flags == I2C_M_RD && m[0].len == 1 && m[1].len == 1);
    assert(m[0].addr == m[1].addr && (m[0].addr * 256u + *m[0].buf) == address_reg[i]);
    if (n == fail)
        return return_count;
    *m[1].buf = good[i] ^ (n == change);
    return 2;
}

int __wrap_clock_gettime(clockid_t id, struct timespec *t)
{
    assert(id == CLOCK_BOOTTIME);
    *t = (struct timespec){.tv_sec = 1, .tv_nsec = clocks * 10000000};
    return ++clocks == clock_fail ? -1 : 0;
}

static struct role_sample sample(void)
{
    reads = clocks = 0;
    return observe_role(17);
}

static const struct power_evidence proof = {999, 1020, true, true, true};

static void check(const struct role_sample *s, const struct power_evidence *p,
                  uint64_t now, enum data_role expected)
{
    assert(decide_role(s, p, now) == expected);
    ++cases;
}

#define EXPECT(s, result) check(&(s), &proof, 1020, result)

int main(void)
{
    struct role_sample base = sample(), s;
    struct role_status d = decode_role(&base);
    assert(reads == 20 && clocks == 2 && base.start_ms == 1000 && base.end_ms == 1010);
    assert(d.cc == 1 && d.pin == 1 && d.ps_rdy && d.dfp && d.vbus && d.chgin_ok &&
           d.chgin_selected && d.chgin_detail == 3 && !d.wcin_ok && d.mode == 5);
    EXPECT(base, HOST);
    check(NULL, &proof, 1020, PERIPHERAL);
    check(&base, NULL, 1020, PERIPHERAL); /* readings alone never establish direction */
    struct power_evidence missing[] = {
        {999,1020,false,true,true}, {999,1020,true,false,true}, {999,1020,true,true,false},
        {0,1020,true,true,true}, {1001,1020,true,true,true},
        {999,1019,true,true,true}, {999,1021,true,true,true}
    };
    for (unsigned i = 0; i < sizeof(missing)/sizeof(*missing); i++)
        check(&base, &missing[i], 1020, PERIPHERAL);
    for (unsigned age = 49; age <= 51; age++) {
        struct power_evidence p = proof;
        p.through_ms = 1000 + age;
        check(&base, &p, p.through_ms, age <= 50 ? HOST : PERIPHERAL);
    }
    s = base; s.end_ms = 1021; EXPECT(s, PERIPHERAL);
    s = base; s.end_ms = 999; EXPECT(s, PERIPHERAL);
    s = base; s.start_ms = 0; EXPECT(s, PERIPHERAL);

    for (clock_fail = 1; clock_fail <= 2; clock_fail++) {
        s = sample(); EXPECT(s, PERIPHERAL);
    }
    clock_fail = 0;
    for (return_count = -1; return_count <= 1; return_count++)
        for (fail = 0; fail < 20; fail++) {
            s = sample(); EXPECT(s, PERIPHERAL);
            assert(reads == fail + 1 && decode_role(&s).output == OUTPUT_UNKNOWN);
        }
    fail = -1;
    for (change = 0; change < 20; change++) {
        s = sample(); EXPECT(s, PERIPHERAL); /* wrong ID or torn sample */
        assert(!s.stable);
    }
    change = -1;

    for (unsigned i = 0; i < 256; i++) {
        /* Every CC state and pin, including detached, source and accessories. */
        s = base; s.raw.cc_status0 = i;
        EXPECT(s, (i & 0xcf) == 0x41 || (i & 0xcf) == 0x81 ? HOST : PERIPHERAL);
        s = base; s.raw.cc_status1 = i; EXPECT(s, i == 0 ? HOST : PERIPHERAL);
        s = base; s.raw.pd_status0 = i; EXPECT(s, i == 1 ? HOST : PERIPHERAL);
        s = base; s.raw.pd_status1 = i; EXPECT(s, i == 0x97 ? HOST : PERIPHERAL);
        s = base; s.raw.bc = i; EXPECT(s, i >= 128 && i != 255 ? HOST : PERIPHERAL);
        s = base; s.raw.int_ok = i; EXPECT(s, (i & 0x60) == 0x40 ? HOST : PERIPHERAL);
        s = base; s.raw.details_00 = i;
        EXPECT(s, (i & 0x78) == 0x60 ? HOST : PERIPHERAL);
        s = base; s.raw.cnfg_12 = i;
        EXPECT(s, i != 255 && (i & 0x20) ? HOST : PERIPHERAL);
        s = base; s.raw.cnfg_00 = i;
        unsigned m = i % 16;
        EXPECT(s, m == 4 || m == 5 ? HOST : PERIPHERAL);
        enum output_state modes[] = {
            OUTPUT_OFF, OUTPUT_OFF, OUTPUT_OFF, OUTPUT_OFF, OUTPUT_OFF, OUTPUT_OFF,
            OUTPUT_OFF, OUTPUT_OFF, BOOST, BOOST, BOOST_OTG, OUTPUT_UNKNOWN,
            BOOST, BOOST, BOOST_OTG, BOOST_OTG
        };
        assert(decode_role(&s).output == (i == 255 ? OUTPUT_UNKNOWN : modes[m]));
    }
    s = base; s.raw.bc = 0; EXPECT(s, PERIPHERAL);
    s.raw.int_ok = s.raw.pd_status0 = s.raw.pd_status1 = 0; /* unpowered adapter */
    EXPECT(s, PERIPHERAL);

    s = base; s.raw.pd_status1 = 0x17; EXPECT(s, PERIPHERAL); /* sink/UFP */
    s.raw.pd_status1 = 0x97; EXPECT(s, HOST);
    check(&s, &missing[0], 1020, PERIPHERAL); /* PD lost before the chip updates */
    s.raw.pd_status1 = 0x87; EXPECT(s, PERIPHERAL); /* PS_RDY loss with VBUS */
    s = base; EXPECT(s, HOST);
    s.raw.cc_status0 = 0; EXPECT(s, PERIPHERAL); /* detach with stale PD */
    s.raw.cc_status0 = 0x42; EXPECT(s, PERIPHERAL); /* source/DFP */
    printf("%u decisions passed\n", cases);
}
