// SPDX-License-Identifier: MIT
/* IYC2 max77705: one CONTROL1_W on the connector's dedicated GENI I2C bus. */
#include <linux/i2c.h>
#include <linux/i2c-dev.h>
#include <sys/ioctl.h>
#include <stdlib.h>
#include <stdint.h>
#include <limits.h>
#include <time.h>

#define Y2Q_ADAPTER "/sys/firmware/devicetree/base/soc@0/geniqup@9c0000/i2c@980000"
#define UDC_STATE "/sys/class/udc/" UDC "/state"
#define Y2Q_USBC 0x25
#define Y2Q_PMIC 0x66

static long long clock_ms(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now)) park("CLOCK", errno);
    return (long long)now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

static int udc_is(const char *state)
{
    char value[32];
    int fd = open(UDC_STATE, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return 0;
    ssize_t n = read(fd, value, sizeof(value));
    close(fd);
    return n == (ssize_t)strlen(state) && !memcmp(state, value, (size_t)n);
}

static int transfer(int fd, struct i2c_msg *messages, unsigned count)
{
    struct i2c_rdwr_ioctl_data args = {.msgs=messages, .nmsgs=count};
    return ioctl(fd, I2C_RDWR, &args) == (int)count;
}

static int read_regs(int fd, unsigned addr, unsigned char reg, unsigned char *data, unsigned len)
{
    struct i2c_msg messages[] = {{addr, 0, 1, &reg}, {addr, I2C_M_RD, len, data}};
    return transfer(fd, messages, 2);
}

static int sink(int fd, unsigned char data[2])
{
    return read_regs(fd, Y2Q_USBC, 8, data, 1) && read_regs(fd, Y2Q_USBC, 10, data+1, 1)
        && (data[0] & 0x80) && ((data[0] & 3) == 1 || (data[0] & 3) == 2)
        && (data[1] & 7) == 1;
}

static int may_switch(int fd, const unsigned char expected[2], long long deadline)
{
    unsigned char now[2], cc, uic;
    return clock_ms()<deadline && udc_is("not attached\n") && sink(fd,now) &&
        !memcmp(now,expected,2) && read_regs(fd,Y2Q_USBC,3,&cc,1) && !cc &&
        read_regs(fd,Y2Q_USBC,2,&uic,1) && !uic && udc_is("not attached\n") &&
        clock_ms()<deadline;
}

static int command(int fd, int write_usb, unsigned char *value, const unsigned char expected[2], long long deadline)
{
    unsigned char opcode = write_usb ? 6 : 5;
    unsigned char bytes[] = {0x21, opcode, 0x09};
    unsigned char trigger[] = {0x41, 0};
    struct i2c_msg msg = {Y2Q_USBC, 0, write_usb ? 3 : 2, bytes};
    unsigned char pending;
    if (!read_regs(fd, Y2Q_USBC, 2, &pending, 1) || (pending & ~0x80)) return 0;
    if (write_usb && !may_switch(fd,expected,deadline)) return 0;
    if (!transfer(fd, &msg, 1)) return 0;
    msg.buf = trigger;
    msg.len = sizeof(trigger);
    if (write_usb && !may_switch(fd,expected,deadline)) return 0;
    if (!transfer(fd, &msg, 1)) return 0;
    for (int attempt=0; attempt<100; attempt++) {
        unsigned char irq, reply[2];
        if (!read_regs(fd, Y2Q_USBC, 2, &irq, 1) || (irq & ~0x80)) return 0;
        if (irq & 0x80) {
            if (!read_regs(fd, Y2Q_USBC, 0x51, reply, 2) || reply[0] != opcode) return 0;
            *value = reply[1];
            return 1;
        }
        usleep(1500);
    }
    return 0;
}

static const char *try_usb_route(int fd)
{
    unsigned char id[2], prior[2], now[2], value, cc;
    if (!read_regs(fd, Y2Q_PMIC, 0, id, 2)) return "no-id";
    if (!((id[0] == 0x15 && (id[1]&7) == 2) ||
          (id[0] == 5 && ((id[1]&7) == 3 || (id[1]&7) == 4)))) return "unknown-id";
    if (!udc_is("not attached\n") || !sink(fd,prior)) return "skip";
    if (!read_regs(fd,Y2Q_USBC,3,&cc,1)) return "no-cc";
    for (int i=0;i<15;i++) {
        usleep(200000);
        if (!udc_is("not attached\n") || !sink(fd,now) || memcmp(now,prior,2) ||
            !read_regs(fd,Y2Q_USBC,3,&cc,1) || cc) return "changed";
    }
    if (!command(fd,0,&value,NULL,0)) return "no-mailbox";
    if (value != 0x3f) return value == 9 ? "already-usb" : "not-open";
    long long sampled = clock_ms();
    if (!udc_is("not attached\n") || !sink(fd,now) || memcmp(now,prior,2) ||
        !read_regs(fd,Y2Q_USBC,3,&cc,1) || cc || !udc_is("not attached\n") ||
        clock_ms()-sampled >= 50) return "changed";
    if (!command(fd,1,&value,prior,sampled+50)) return "write-uncertain";
    usleep(1000000);
    return command(fd,0,&value,NULL,0) && value == 9 ? "usb-readback" : "readback-unproved";
}

static const char *route_once(void)
{
    char resolved[PATH_MAX];
    if (!realpath("/sys/class/i2c-dev/i2c-0/device/of_node",resolved) ||
        strcmp(resolved,Y2Q_ADAPTER)) return "no-adapter";
    int fd = open("/dev/i2c-0", O_RDWR | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return "no-adapter";
    const char *outcome = try_usb_route(fd);
    close(fd);
    return outcome;
}
