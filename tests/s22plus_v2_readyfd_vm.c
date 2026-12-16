/* Link only into isolated ARM64 station test fixtures. Never part of a board image. */
#ifndef STATION_VM
#error VM only
#endif
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <unistd.h>

static void check(int ok, int line)
{
    if (!ok) {
        dprintf(2, "FD_ERROR line=%d\n", line);
        _exit(93);
    }
}
#define CHECK(x) check((x), __LINE__)

static void socket_at(int fd, int kind, int flags)
{
    int value;
    socklen_t size = sizeof(value);
    CHECK(getsockopt(fd, SOL_SOCKET, SO_TYPE, &value, &size) == 0);
    CHECK(value == kind && fcntl(fd, F_GETFD) == flags);
}

/* Exclude the directory fd from the snapshot itself. */
static void snapshot(unsigned expected)
{
    DIR *dir = opendir("/proc/self/fd");
    CHECK(dir != NULL);
    unsigned seen = 0;
    struct dirent *e;
    while ((e = readdir(dir))) {
        if (e->d_name[0] == '.') continue;
        int fd = atoi(e->d_name);
        if (fd == dirfd(dir)) continue;
        CHECK(fd >= 0 && fd < 32);
        seen |= 1u << fd;
    }
    CHECK(closedir(dir) == 0 && seen == expected);
}

static int created;
int __real_socketpair(int, int, int, int *);
int __wrap_socketpair(int domain, int type, int proto, int *fds)
{
    if (getpid() != 1) return __real_socketpair(domain, type, proto, fds);
    snapshot(7);
    CHECK(domain == AF_UNIX && type == (SOCK_SEQPACKET|SOCK_CLOEXEC) && !proto);
#ifdef FAULT_SOCKET
    dprintf(2, "FD_EMFILE\n");
    errno = EMFILE;
    return -1;
#else
    CHECK(__real_socketpair(domain, type, proto, fds) == 0 && fds[0] == 3 && fds[1] == 4);
    socket_at(3, SOCK_SEQPACKET, FD_CLOEXEC);
    socket_at(4, SOCK_SEQPACKET, FD_CLOEXEC);
    created = 1;
    dprintf(2, "FD_PAIR\n");
    return 0;
#endif
}

pid_t __real_fork(void);
pid_t __wrap_fork(void)
{
    if (getpid() == 1) {
#ifdef FAULT_FORK
        dprintf(2, "FD_EAGAIN\n");
        errno = EAGAIN;
        return -1;
#else
        snapshot(31);
#endif
    }
    return __real_fork();
}

int __real_close(int);
int __wrap_close(int fd)
{
    static int first;
    int rc = __real_close(fd);
    if (created && !first && (fd == 3 || fd == 4)) {
        first = 1;
        if (getpid() == 1) {
            snapshot(15);
            socket_at(3, SOCK_SEQPACKET, FD_CLOEXEC);
            dprintf(2, "FD_PARENT\n");
        } else {
            snapshot(23);
            socket_at(4, SOCK_SEQPACKET, FD_CLOEXEC);
            dprintf(2, "FD_OBSERVER\n");
        }
    }
    return rc;
}

int __real_close_range(unsigned, unsigned, int);
int __wrap_close_range(unsigned low, unsigned high, int flags)
{
    int rc = __real_close_range(low, high, flags);
    if (low == 5) {
        snapshot(31);
        socket_at(3, SOCK_STREAM, 0);
        socket_at(4, SOCK_STREAM, 0);
        dprintf(2, "FD_TLS\n");
    }
    return rc;
}

ssize_t __real_send(int, const void *, size_t, int);
ssize_t __wrap_send(int fd, const void *data, size_t n, int flags)
{
    if (fd == 7 && n == 1 && *(const char *)data == '+') {
        snapshot(23 | (1u << 7));
        socket_at(4, SOCK_SEQPACKET, FD_CLOEXEC);
        socket_at(7, SOCK_STREAM, 0);
        dprintf(2, "FD_WORK\n");
    }
    return __real_send(fd, data, n, flags);
}

int __real_reboot(int);
int __wrap_reboot(int cmd)
{
    CHECK(getpid() == 1);
    snapshot(7);
    dprintf(2, "FD_CLEAN\n");
    return __real_reboot(cmd);
}
