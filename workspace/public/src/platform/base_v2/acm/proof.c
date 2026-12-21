/* QEMU-only host proxy and PID1 witness. No board includes this file. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>
#include "boot.inc"

#define CHECK(expr) do { if (!(expr)) { dprintf(2,"ACM failure line=%d errno=%d\n",__LINE__,errno); exit(1); } } while (0)

/* Only this child opens the simulated PC tty. Copy bytes unmodified to the
 * outside reader. Stdin and PL011 are never copied to the data channel. */
static void relay(int stop)
{
    int out = open("/dev/vport0p1", O_WRONLY | O_CLOEXEC);
    int fd = open("/dev/ttyACM0", O_RDONLY | O_NONBLOCK | O_NOCTTY | O_CLOEXEC);
    struct termios t;
    CHECK(out >= 0 && fd >= 0 && tcgetattr(fd, &t) == 0);
    cfmakeraw(&t);
    CHECK(cfsetspeed(&t, B115200) == 0 && tcsetattr(fd, TCSANOW, &t) == 0);
    /* Discard only possible line-discipline echo, never received printk. */
    CHECK(tcflush(fd, TCOFLUSH) == 0);
    printf("ACM open\n");
    struct pollfd p[] = {{fd, POLLIN, 0}, {stop, POLLIN, 0}};
    for (;;) {
        CHECK(poll(p, 2, 35000) > 0);
        if (p[1].revents == POLLHUP)
            break;
        char bytes[4096];
        ssize_t n = read(fd, bytes, sizeof bytes);
        if (n < 0 && errno == EAGAIN)
            continue;
        CHECK(n > 0);
        for (ssize_t pos = 0; pos < n;) {
            ssize_t sent = write(out, bytes + pos, n - pos);
            CHECK(sent > 0);
            pos += sent;
        }
    }
    CHECK(close(fd) == 0 && close(out) == 0);
    _exit(0);
}

static void command(const char *expected)
{
    char line[16];
    CHECK(fgets(line, sizeof line, stdin) && !strcmp(line, expected));
}

static void round_trip(const char *boot, int phase)
{
    int stop[2], status;
    command("open\n");
    CHECK(pipe(stop) == 0);
    pid_t peer = fork();
    CHECK(peer >= 0);
    if (!peer) {
        close(stop[1]);
        relay(stop[0]);
    }
    close(stop[0]);
    command("send\n");
    acm_note("service", phase);
    acm_note(boot, phase);
    command("close\n");
    close(stop[1]);
    CHECK(waitpid(peer, &status, 0) == peer && status == 0);
    printf("ACM closed %d\n", phase);
}

int main(int argc, char **argv)
{
    setbuf(stdout, NULL);
    if (argc == 2 && !strcmp(argv[1], "relay"))
        relay(-1);
    CHECK(argc == 3 && getpid() == 1 && strlen(argv[2]) == 36);
    int stream = !strcmp(argv[1], "stream");
    printf("ACM begin %s\n", argv[1]);
    if (stream)
        round_trip(argv[2], 1);
    /* Progress without a host, without an opener, or between real closes.
     * Exceed the 8 KiB queue even if it was empty on entry. */
    char line[768];
    memset(line, 'x', sizeof line);
    memcpy(line, "<6>BV2 pressure ", 16);
    line[sizeof line - 1] = '\n';
    for (int i = 0; i < 48; ++i) {
        int fd = open("/dev/kmsg", O_WRONLY | O_NONBLOCK | O_CLOEXEC);
        CHECK(fd >= 0 && write(fd, line, sizeof line) == sizeof line && close(fd) == 0);
    }
    printf("ACM progress 36864\n");
    sleep(6);
    if (stream)
        round_trip(argv[2], 2);
    char boot[40];
    FILE *f = fopen("/proc/sys/kernel/random/boot_id", "r");
    CHECK(f && fscanf(f, "%36s", boot) == 1 && !strcmp(boot, argv[2]));
    printf("ACM complete %s %s\n", argv[1], boot);
    execl("/network/busybox", "busybox", "poweroff", "-f", NULL);
    return 1;
}
