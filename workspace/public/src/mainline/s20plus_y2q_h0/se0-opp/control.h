/* One late, build-bound G4 request. Read the switch state through its read opcode. */
#include <linux/i2c.h>
#include <linux/i2c-dev.h>
#include <sys/ioctl.h>

enum { CONTROL_SKIPPED, ADAPTER_UNAVAILABLE, ID_READ_FAILED, ID_UNSUPPORTED,
       MAILBOX_NOT_IDLE, COMMAND_UNCERTAIN, COMPLETION_UNPROVED, CONTROL_VALUE = 256 };

static int messages(int fd, struct i2c_msg *msgs, unsigned int count)
{
    struct i2c_rdwr_ioctl_data request = { .msgs = msgs, .nmsgs = count };
    check_sample_time();
    return ioctl(fd, I2C_RDWR, &request) == (int)count;
}

static int fixed_read(int fd, unsigned short address, unsigned char reg,
                      unsigned char *data, unsigned short length)
{
    struct i2c_msg msgs[] = {{address,0,1,&reg}, {address,I2C_M_RD,length,data}};
    return messages(fd, msgs, 2);
}

static int on_se0(void)
{
    char resolved[PATH_MAX];
    return realpath(ADAPTER_LINK, resolved) && !strcmp(resolved, SE0_NODE);
}

static unsigned read_chip(int fd)
{
    unsigned char id[2], irq, reply[2];
    if (!fixed_read(fd, 0x66, 0, id, 2)) return ID_READ_FAILED;
    unsigned rev = id[1] & 7;
    if (!((id[0] == 0x15 && rev == 2) || (id[0] == 5 && (rev == 3 || rev == 4))))
        return ID_UNSUPPORTED;
    if (!fixed_read(fd, 0x25, 2, &irq, 1) || irq) return MAILBOX_NOT_IDLE;
    unsigned char opcode[] = {0x21, 5}, strobe[] = {0x41, 0};
    struct i2c_msg msg = {0x25, 0, sizeof(opcode), opcode};
    if (!messages(fd, &msg, 1)) return COMMAND_UNCERTAIN;
    msg.buf = strobe;
    msg.len = sizeof(strobe);
    if (!messages(fd, &msg, 1)) return COMMAND_UNCERTAIN;
    for (unsigned i = 0; i < 100; i++) {
        if (!fixed_read(fd, 0x25, 2, &irq, 1) || (irq & ~0x80)) break;
        if (irq == 0x80) {
            if (!fixed_read(fd, 0x25, 0x51, reply, 2) || reply[0] != 5) break;
            return CONTROL_VALUE + reply[1];
        }
        usleep(1500);
    }
    return COMPLETION_UNPROVED;
}

static unsigned control_after_registration(const struct se0_snapshot *s)
{
    /* device_add at the expected MMIO resource, GENI match, callback success,
     * RPMhPD provider success, and registered adapter with the I2C protocol. */
    if (s->wrapper != 0x09010000 || s->path != 2 || s->driver != 0x0c000000 ||
        s->pd != 0x03000000 || s->adapter != 0x0c030000)
        return CONTROL_SKIPPED;
    struct stat named, held;
    if (!on_se0() || lstat("/dev/i2c-0", &named) ||
        !S_ISCHR(named.st_mode) || named.st_rdev != makedev(89,0)) return ADAPTER_UNAVAILABLE;
    check_sample_time();
    int fd = open("/dev/i2c-0", O_RDWR | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) return ADAPTER_UNAVAILABLE;
    unsigned result = ADAPTER_UNAVAILABLE;
    if (!fstat(fd, &held) && S_ISCHR(held.st_mode) && held.st_rdev == named.st_rdev &&
        held.st_dev == named.st_dev && held.st_ino == named.st_ino && on_se0())
        result = read_chip(fd);
    close(fd);
    return result;
}
