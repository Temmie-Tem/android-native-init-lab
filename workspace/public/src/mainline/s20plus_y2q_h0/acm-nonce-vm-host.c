// SPDX-License-Identifier: MIT
/* Test initrd only. Relay PL011 input to the virtual USB host's CDC ACM tty. */
#define _DEFAULT_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <termios.h>
#include <unistd.h>

static void fail(const char *where)
{
    dprintf(2, "H0_ERROR %s errno=%d\n", where, errno);
    _exit(1);
}

static void raw_mode(int fd)
{
    struct termios mode;
    if (tcgetattr(fd, &mode) < 0)
        fail("tcgetattr");
    cfmakeraw(&mode);
    if (tcsetattr(fd, TCSANOW, &mode) < 0)
        fail("tcsetattr");
}

static void attribute(const char *path, const char *name)
{
    char file[512], value[96];
    int n = snprintf(file, sizeof(file), "%s/%s", path, name);
    if (n < 0 || (size_t)n >= sizeof(file))
        fail("attribute-path");
    FILE *fp = fopen(file, "r");
    if (!fp || !fgets(value, sizeof(value), fp))
        fail(name);
    fclose(fp);
    value[strcspn(value, "\r\n")] = 0;
    dprintf(2, "H0_ATTR %s=%s\n", name, value);
}

static void relay(void)
{
    int fd = -1;
    for (int i = 0; i < 160 && fd < 0; ++i) {
        usleep(100000);
        fd = open("/dev/ttyACM0", O_RDWR | O_NOCTTY | O_NONBLOCK);
    }
    if (fd < 0)
        fail("virtual-ACM");
    char *path = realpath("/sys/class/tty/ttyACM0/device/..", NULL);
    if (!path)
        fail("usb-device");
    attribute(path, "speed");
    attribute(path, "product");
    attribute(path, "serial");
    free(path);
    int console = open("/dev/ttyAMA0", O_RDONLY | O_NOCTTY | O_NONBLOCK);
    if (console < 0)
        fail("console");
    raw_mode(console);
    raw_mode(fd);
    struct pollfd channels[] = {{.fd = fd, .events = POLLIN}, {.fd = console, .events = POLLIN}};
    for (;;) {
        if (poll(channels, 2, 15000) <= 0)
            fail("relay-timeout");
        if (channels[0].revents & POLLIN) {
            unsigned char buf[256];
            ssize_t n = read(fd, buf, sizeof(buf));
            if (n <= 0)
                fail("ACM-read");
            char hex[sizeof(buf)*2+1];
            for (ssize_t i = 0; i < n; ++i)
                snprintf(hex+2*i, 3, "%02x", buf[i]);
            dprintf(2, "H0_USB_RX %s\n", hex);
        }
        if (channels[1].revents & POLLIN) {
            char data[128];
            ssize_t n = read(console, data, sizeof(data));
            if (n <= 0 || write(fd, data, (size_t)n) != n)
                fail("ACM-write");
            dprintf(2, "H0_USB_TX %zd\n", n);
        }
    }
}

int main(void)
{
    if (getpid() != 1)
        return 2;
    pid_t child = fork();
    if (child < 0)
        fail("fork");
    if (child == 0)
        relay();
    execl("/init", "/init", (char *)NULL);
    fail("exec");
    return 1;
}
