// SPDX-License-Identifier: MIT
/* Reuse the PL011 <-> dummy_hcd CDC-ACM test relay helpers. */
#define relay ordinary_relay
#define main ordinary_main
#include "../../workspace/public/src/mainline/s20plus_y2q_h0/acm-nonce-vm-host.c"
#undef main
#undef relay
#include <sys/ioctl.h>
#if PACKAGED_PID1 && CUT_BEFORE_WRITE
#include "first-write-stop.h"
#else
#include "loss-fixture.h"
#endif

#define TTY "/dev/ttyACM0"
#define SYS_TTY "/sys/class/tty/ttyACM0"
#define GADGET_UDC "/config/usb_gadget/y2q/UDC"

static int attach(void)
{
    for (int i = 0; i < 800; i++) {
        int fd = open(TTY, O_RDWR | O_NOCTTY | O_NONBLOCK);
        if (fd >= 0) {
            char *path = realpath(SYS_TTY "/device/..", NULL);
            if (!path)
                fail("USB-path");
            dprintf(2, "H0_PATH %s\n", path);
            attribute(path, "speed");
            attribute(path, "serial");
            attribute(path, "devnum");
            raw_mode(fd);
            free(path);
            return fd;
        }
        usleep(20000);
    }
    fail("USB-attach");
    return -1;
}

static void bind_udc(const char *value)
{
    int fd = open(GADGET_UDC, O_WRONLY);
    if (fd < 0 || write(fd, value, strlen(value)) != (ssize_t)strlen(value) || close(fd))
        fail("virtual-UDC");
}

static int lose_response(int fd)
{
#if CUT_BEFORE_WRITE
#if PACKAGED_PID1
    first_reply_start();
#else
    await_flag("/dev/nop-cached");
#endif
    int pending = -1;
    if (ioctl(fd, FIONREAD, &pending) < 0 || pending)
        fail("old-ACM-not-empty");
    dprintf(2, "H0_EMPTY_BEFORE_CUT\n");
#else
    int pending = 0;
    for (int i = 0; i < 800 && !pending; i++) {
        if (ioctl(fd, FIONREAD, &pending) < 0)
            fail("ACM-pending");
        if (!pending)
            usleep(10000);
    }
    if (pending <= 0)
        fail("missing-first-response");
    if (tcflush(fd, TCIFLUSH) < 0)
        fail("discard-first-response");
    dprintf(2, "H0_DISCARDED %d\n", pending);
#endif
    close(fd);
    bind_udc("\n");
    for (int i = 0; i < 300 && !access(SYS_TTY, F_OK); i++)
        usleep(10000);
    if (!access(SYS_TTY, F_OK) || errno != ENOENT)
        fail("old-generation-still-present");
    dprintf(2, "H0_TTY_REMOVED\n");
#if CUT_BEFORE_WRITE
#if PACKAGED_PID1
    first_reply_end();
#else
    flag("/dev/old-tty-removed");
    await_flag("/dev/first-write-finished");
#endif
#endif
    bind_udc("a600000.usb");
    return attach();
}

static void reconnect_relay(void)
{
    int fd = attach();
    int console = open("/dev/ttyAMA0", O_RDONLY | O_NOCTTY | O_NONBLOCK);
    if (console < 0)
        fail("PL011");
    raw_mode(console);
    int first = 1;
    for (;;) {
        struct pollfd pair[] = {{fd, POLLIN, 0}, {console, POLLIN, 0}};
        if (poll(pair, 2, 20000) <= 0)
            fail("timeout");
        if (pair[0].revents & POLLIN) {
            unsigned char data[256];
            ssize_t n = read(fd, data, sizeof(data));
            if (n <= 0)
                fail("read");
            char hex[2*sizeof(data)+1];
            for (ssize_t i = 0; i < n; i++)
                snprintf(hex + 2*i, 3, "%02x", data[i]);
            dprintf(2, "H0_USB_RX %s\n", hex);
        }
        if (pair[1].revents & POLLIN) {
            char data[192];
            ssize_t n = read(console, data, sizeof(data));
#if PACKAGED_PID1 && CUT_BEFORE_WRITE
            if (n > 0 && first && data[n-1] == '\n')
                start_observer();
#endif
            if (n <= 0 || write(fd, data, n) != n)
                fail("write");
            dprintf(2, "H0_USB_TX %zd\n", n);
            if (first && data[n-1] == '\n') {
                first = 0;
                fd = lose_response(fd);
                dprintf(2, "H0_REATTACHED\n");
            }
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
    if (!child)
        reconnect_relay();
    execl("/init", "/init", (char *)NULL);
    fail("exec");
    return 1;
}
