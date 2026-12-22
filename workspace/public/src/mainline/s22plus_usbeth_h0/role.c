#include "role.h"

#include <linux/i2c.h>
#include <linux/i2c-dev.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>

static uint64_t boottime_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_BOOTTIME, &t))
        return 0;
    return (uint64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

/* Combined register-pointer + one-byte read. No payload, interrupt register,
 * CONTROL1 command, mailbox access, role request or retry. */
static bool read_byte(int fd, uint8_t addr, uint8_t reg, uint8_t *byte)
{
    struct i2c_msg msgs[] = {{addr, 0, 1, &reg}, {addr, I2C_M_RD, 1, byte}};
    struct i2c_rdwr_ioctl_data xfer = {msgs, 2};
    return ioctl(fd, I2C_RDWR, &xfer) == 2;
}

static bool read_status(int fd, struct max_status *s)
{
    return read_byte(fd, 0x25, 0x08, &s->bc) &&
           read_byte(fd, 0x25, 0x0a, &s->cc_status0) &&
           read_byte(fd, 0x25, 0x0b, &s->cc_status1) &&
           read_byte(fd, 0x25, 0x0c, &s->pd_status0) &&
           read_byte(fd, 0x25, 0x0d, &s->pd_status1) &&
           read_byte(fd, 0x69, 0xb2, &s->int_ok) &&
           read_byte(fd, 0x69, 0xb3, &s->details_00) &&
           read_byte(fd, 0x69, 0xb7, &s->cnfg_00) &&
           read_byte(fd, 0x69, 0xc3, &s->cnfg_12);
}

struct role_sample observe_role(int fd)
{
    struct role_sample s = {.start_ms = boottime_ms()};
    struct max_status first = {0};
    uint8_t id, rev;

    if (!s.start_ms || !read_byte(fd, 0x66, 0, &id) || id != 0x15 ||
        !read_byte(fd, 0x66, 1, &rev) || (rev & 7) != 2 ||
        !read_status(fd, &first) || !read_status(fd, &s.raw))
        return (struct role_sample){0};

    s.end_ms = boottime_ms();
    s.stable = s.end_ms >= s.start_ms && !memcmp(&first, &s.raw, sizeof(first));
    return s;
}

struct role_status decode_role(const struct role_sample *s)
{
    if (!s || !s->stable || memchr(&s->raw, 0xff, sizeof(s->raw)))
        return (struct role_status){.output = OUTPUT_UNKNOWN};
    struct max_status r = s->raw;
    /* Vendor mode table. In particular E/F can enable buck AND OTG. */
    unsigned mode = r.cnfg_00 & 15;
    enum output_state output = mode == 0xb ? OUTPUT_UNKNOWN :
        mode == 0xa || mode >= 0xe ? BOOST_OTG : mode >= 8 ? BOOST : OUTPUT_OFF;
    return (struct role_status){
        .cc = r.cc_status0 & 7, .pin = r.cc_status0 >> 6,
        .dfp = r.pd_status1 & 0x80, .ps_rdy = r.pd_status1 & 0x10,
        .vbus = r.bc & 0x80, .chgin_ok = r.int_ok & 0x40,
        .chgin_selected = r.cnfg_12 & 0x20, .wcin_ok = r.int_ok & 0x20,
        .chgin_detail = (r.details_00 >> 5) & 3, .wcin_detail = (r.details_00 >> 3) & 3,
        .mode = mode, .output = output,
    };
}

/* Advisory only. Never carry a previous HOST verdict into the next poll. */
enum data_role decide_role(const struct role_sample *s,
                           const struct power_evidence *p, uint64_t now_ms)
{
    if (!s || !s->stable || !s->start_ms || s->start_ms > s->end_ms ||
        s->end_ms > now_ms || now_ms - s->start_ms > 50 ||
        !p || !p->since_ms || p->since_ms > s->start_ms || p->through_ms != now_ms ||
        !p->inward_pd || !p->boost_off || !p->source_inhibited)
        return PERIPHERAL;

    struct max_status r = s->raw;
    struct role_status d = decode_role(s);
    /* Require one active pin, sink without VCONN, clear CC faults, the
     * sink PS_RDY message, DFP + PS_RDY + FCT_OPEN without alternate mode. */
    if (d.cc != 1 || (d.pin != 1 && d.pin != 2) ||
        (r.cc_status0 & 8) || r.cc_status1 || r.pd_status0 != 1 ||
        !d.dfp || !d.ps_rdy || (r.pd_status1 & 0x6f) != 7 ||
        !d.vbus || !d.chgin_selected || !d.chgin_ok || d.chgin_detail != 3 ||
        d.wcin_ok || d.wcin_detail || d.output != OUTPUT_OFF || (d.mode != 4 && d.mode != 5))
        return PERIPHERAL;
    return HOST;
}
