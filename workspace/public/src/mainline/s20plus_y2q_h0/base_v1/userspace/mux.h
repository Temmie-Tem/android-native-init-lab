// SPDX-License-Identifier: MIT
/* H0 only. Single-threaded y2q RAM PID 1, after binding the USB2 UDC.
 * Use the existing route record, never the overlapping OPP checkpoint slots. */
#include <limits.h>
#include <linux/i2c.h>
#include <linux/i2c-dev.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/sysmacros.h>
#include <time.h>
#include "receipt.h"
static struct route_receipt sample;
static const char *finish_route(enum route_result result, const char *wire)
{
    sample.result = result;
    return wire;
}

enum { PMIC = 0x66, USBC = 0x25, CONTROL1_R = 5, CONTROL1_W = 6,
       COM_OPEN = 0x3f, COM_USB = 9, CC1_BENIGN = 0x09, REPLY = 0x80 };
static int attempted;
static unsigned se0[5];
static unsigned char initial[5]; /* BC_STATUS, CC_STATUS0/1, UIC_INT, CC_INT */
static unsigned first_route = 0x100; /* outside the byte range means no sample */

static long long boot_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return LLONG_MAX;
    return 1000LL * t.tv_sec + t.tv_nsec / 1000000;
}

static int read_attr(const char *path, char *buf, size_t size)
{
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return -1;
    int n = read(fd, buf, size);
    close(fd);
    return n;
}

static int unattached(void)
{
    char state[32];
    return read_attr("/sys/class/udc/" UDC "/state", state, sizeof state) == 13 &&
           !memcmp(state, "not attached\n", 13);
}

static int on_se0(void)
{
    char path[PATH_MAX];
    return realpath("/sys/class/i2c-dev/i2c-0/device/of_node", path) &&
           !strcmp(path, "/sys/firmware/devicetree/base/soc@0/geniqup@9c0000/i2c@980000");
}

/* Same five registration facts as se0-opp/control.h. Leave a short window
 * for deferred probe. No bus transaction until all five match. */
static int registered(void)
{
#define WORD "/sys/module/i2c_qcom_geni/parameters/se0_"
    static const char *const names[] = {
        WORD "creation", WORD "matching", WORD "binding", WORD "pd", WORD "state"
    };
#undef WORD
    static const unsigned ok[] = {0x09010000, 2, 0x0c000000, 0x03000000, 0x0c030000};
    for (unsigned i = 0; i < 5; i++) {
        char buf[16], *end;
        int n = read_attr(names[i], buf, sizeof buf);
        se0[i] = UINT_MAX;
        if (n < 2 || n >= (int)sizeof buf || buf[n-1] != '\n' || buf[0] < '0' || buf[0] > '9')
            continue;
        buf[n] = 0;
        unsigned long value = strtoul(buf, &end, 10);
        if (end == buf + n - 1 && value < UINT_MAX) se0[i] = value;
    }
    return !memcmp(se0, ok, sizeof ok);
}

static int transfer(int fd, struct i2c_msg *msgs, unsigned n, long long until,
                    enum mailbox_write attempt)
{
    struct i2c_rdwr_ioctl_data arg = { .msgs = msgs, .nmsgs = n };
    if (boot_ms() >= until) return 0;
    if (attempt != IDLE) sample.tx = attempt; /* consumed even on short or uncertain I/O */
    return ioctl(fd, I2C_RDWR, &arg) == (int)n;
}

static int regs(int fd, unsigned addr, unsigned char reg, unsigned char *data, unsigned len)
{
    struct i2c_msg msgs[] = {{addr, 0, 1, &reg}, {addr, I2C_M_RD, len, data}};
    return transfer(fd, msgs, 2, 120000, IDLE);
}

static int stable_sink(int fd, int first)
{
    unsigned char s[5];
    if (!unattached() || !regs(fd, USBC, 8, s, 1) || !regs(fd, USBC, 10, s+1, 2) ||
        !regs(fd, USBC, 2, s+3, 2)) return 0;
    if (first) memcpy(initial, s, sizeof s);
    /* VBUS, SDP/CDP, sink, and no short, VCONN, attach or water fault.
     * Stock Android on this port reads CC_STATUS1 0x09 with working USB, so
     * VSAFE0V and Altmode are allowed. The interrupt bytes are latched until
     * read and only recorded: the levels above already show a cable change. */
    unsigned pin = s[1] >> 6;
    if ((s[0] != 0x81 && s[0] != 0x82) || (s[1] & 7) != 1 ||
        (pin != 1 && pin != 2) || (s[2] & ~CC1_BENIGN)) return 0;
    /* A PD source may move Rp (CC_STATUS0 bits 5:4) at any time. */
    return s[0] == initial[0] && !((s[1] ^ initial[1]) & ~0x30) && unattached();
}

static int mailbox(int fd, int write_usb, unsigned char *value, long long until)
{
    unsigned char opcode = write_usb ? CONTROL1_W : CONTROL1_R;
    unsigned char stage[] = {0x21, opcode, COM_USB}, end[] = {0x41, 0}, irq[2];
    struct i2c_msg msg = {USBC, 0, write_usb ? 3 : 2, stage};
    if (write_usb) {
        if (sample.tx != IDLE || !sample.have_before || sample.before != COM_OPEN ||
            !on_se0() || !stable_sink(fd, 0)) return 0;
    } else if (!regs(fd, USBC, 2, irq, 2) || !regs(fd, USBC, 2, irq, 2) ||
               (irq[0] & REPLY)) return 0; /* the first read clears a stale reply */
    if (!transfer(fd, &msg, 1, until, write_usb ? STAGE_ATTEMPT : IDLE)) return 0;
    if (write_usb) {
        sample.tx = STAGED;
        if (boot_ms() >= until || !on_se0() || !stable_sink(fd, 0)) return 0;
    }
    msg.buf = end;
    msg.len = sizeof end;
    if (!transfer(fd, &msg, 1, until, write_usb ? TRIGGER_ATTEMPT : IDLE)) return 0;
    if (write_usb) sample.tx = TRIGGERED;
    for (int i = 0; i < 100; i++) {
        unsigned char reply[2];
        if (!regs(fd, USBC, 2, irq, 1)) return 0;
        if (irq[0] & REPLY) {
            if (!regs(fd, USBC, 0x51, reply, 2) || reply[0] != opcode) return 0;
            *value = reply[1]; /* opaque on W, never used as proof of routing */
            if (write_usb) sample.tx = REPLIED;
            return 1;
        }
        if (usleep(1500)) break;
    }
    return 0;
}

static enum route_result select_usb(int fd)
{
    unsigned char id[2], value;
    if (!regs(fd, PMIC, 0, id, 2)) return NO_ID;
    unsigned rev = id[1] & 7;
    if (!((id[0] == 0x15 && rev == 2) || (id[0] == 5 && (rev == 3 || rev == 4))))
        return UNKNOWN_ID;
    if (!stable_sink(fd, 1)) return SKIP;
    if (!mailbox(fd, 0, &value, 120000)) return NO_MAILBOX;
    first_route = value;
    if (value == COM_OPEN) {
        for (int i = 0; i < 15; i++)
            if (usleep(200000) || !stable_sink(fd, 0)) return CHANGED;
        if (!mailbox(fd, 0, &value, 120000)) return NO_MAILBOX;
    }
    long long sampled = boot_ms();
    sample.have_before = 1;
    sample.before = value;
    if (value != COM_OPEN) return value == COM_USB ? ALREADY_USB : NOT_OPEN;
    if (sampled >= 119950 || boot_ms() >= sampled + 50) return CHANGED;
    if (!mailbox(fd, 1, &sample.reply, sampled + 50)) return WRITE_UNCERTAIN;
    if (usleep(1000000) || !mailbox(fd, 0, &sample.after, 120000)) return UNPROVED;
    sample.have_after = 1;
    return sample.after == COM_USB ? VERIFIED : UNPROVED;
}

static void mux_once(void)
{
    struct stat named, held;
    if (attempted || getpid() != 1) return;
    attempted = 1;
    for (int i = 0; i < 75 && boot_ms() < 120000; i++) {
        if (registered()) {
            if (!on_se0() || lstat("/dev/i2c-0", &named) ||
                !S_ISCHR(named.st_mode) || named.st_rdev != makedev(89, 0)) break;
            int fd = open("/dev/i2c-0", O_RDWR | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
            if (fd < 0) break;
            enum route_result result = NO_ADAPTER;
            if (!fstat(fd, &held) && S_ISCHR(held.st_mode) && held.st_rdev == named.st_rdev &&
                held.st_dev == named.st_dev && held.st_ino == named.st_ino && on_se0()) {
                result = select_usb(fd);
            }
            close(fd);
            finish_route(result, NULL);
            return;
        }
        if (usleep(200000)) break;
    }
    finish_route(NO_ADAPTER, NULL);
}
