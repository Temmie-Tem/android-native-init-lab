/* ARM64 VM copies only. Reuse the ready-pair, TLS and PID 1 assertions.
 * Replace its WORK snapshot because the observer now has an extra fd. */
#define __wrap_reboot prior_reboot
#define __wrap_send unused_pre_listener_send
#include "s22plus_v2_readyfd_vm.c"
#undef __wrap_send
#undef __wrap_reboot
#include <sys/stat.h>
#include <sys/un.h>
#include <string.h>

static int listener = -1;
static const char path[] = "/control/session-release";

static void check_listener(void)
{
    int enabled = 0;
    socklen_t n = sizeof enabled;
    struct sockaddr_un address = {0};
    socklen_t size = sizeof address;
    CHECK(listener == 3);
    socket_at(listener, SOCK_SEQPACKET, FD_CLOEXEC);
    CHECK(!getsockopt(listener, SOL_SOCKET, SO_ACCEPTCONN, &enabled, &n) && enabled == 1);
    CHECK(!getsockname(listener, (struct sockaddr *)&address, &size));
    CHECK(address.sun_family == AF_UNIX && !strcmp(address.sun_path, path));
}

int __real_socket(int, int, int);
int __wrap_socket(int domain, int type, int protocol)
{
    if (domain != AF_UNIX || type != (SOCK_SEQPACKET | SOCK_CLOEXEC))
        return __real_socket(domain, type, protocol);
    CHECK(getpid() != 1 && created && listener == -1 && !protocol);
    snapshot(23);
    socket_at(4, SOCK_SEQPACKET, FD_CLOEXEC);
#ifdef FAIL_SOCKET
    dprintf(2, "FD_EMFILE\n");
    errno = EMFILE;
    return -1;
#else
    listener = __real_socket(domain, type, protocol);
    CHECK(listener == 3);
    return listener;
#endif
}

int __real_bind(int, const struct sockaddr *, socklen_t);
int __wrap_bind(int fd, const struct sockaddr *address, socklen_t n)
{
    if (fd != listener) return __real_bind(fd, address, n);
    CHECK(n == sizeof(struct sockaddr_un) && address->sa_family == AF_UNIX);
    CHECK(!strcmp(((const struct sockaddr_un *)address)->sun_path, path));
#ifdef BUSY
    struct stat a, b;
#ifdef REGULAR_FILE
    int file = open(path, O_CREAT|O_EXCL|O_WRONLY|O_CLOEXEC, 0600);
    CHECK(file >= 0 && !close(file));
    CHECK(!lstat(path, &a) && S_ISREG(a.st_mode));
#else
    int occupied = __real_socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    CHECK(occupied >= 0 && !__real_bind(occupied, address, n));
#ifdef STALE_SOCKET
    CHECK(!close(occupied));
#endif
    CHECK(!lstat(path, &a) && S_ISSOCK(a.st_mode));
#endif
    CHECK(__real_bind(fd, address, n) == -1 && errno == EADDRINUSE);
    CHECK(!lstat(path, &b) && a.st_ino == b.st_ino && a.st_dev == b.st_dev);
    dprintf(2, "FD_INUSE\n");
    errno = EADDRINUSE;
    return -1;
#elif defined(NO_DIRECTORY)
    CHECK(__real_bind(fd, address, n) == -1 && errno == ENOENT);
    dprintf(2, "FD_ENOENT\n");
    errno = ENOENT;
    return -1;
#else
    return __real_bind(fd, address, n);
#endif
}

int __real_listen(int, int);
int __wrap_listen(int fd, int backlog)
{
    if (fd != listener) return __real_listen(fd, backlog);
    CHECK(backlog == 1);
#ifdef FAIL_LISTEN
    dprintf(2, "FD_LISTEN_ERROR\n");
    errno = ENOBUFS;
    return -1;
#else
    CHECK(!__real_listen(fd, backlog));
    check_listener();
    dprintf(2, "FD_LISTEN\n");
    return 0;
#endif
}

ssize_t __wrap_send(int fd, const void *data, size_t n, int flags)
{
    if (fd == 7 && n == 1 && *(const char *)data == '+') {
        snapshot(31 | (1u << 7));
        check_listener();
        socket_at(4, SOCK_SEQPACKET, FD_CLOEXEC);
        socket_at(7, SOCK_STREAM, 0);
        dprintf(2, "FD_WORK\n");
    }
    return __real_send(fd, data, n, flags);
}

/* The pathname can remain on the shared RAM filesystem after child exit. */
int __wrap_reboot(int cmd)
{
    struct stat st;
#if defined(FAIL_SOCKET) || defined(NO_DIRECTORY)
    CHECK(lstat(path, &st) == -1 && errno == ENOENT);
#elif defined(REGULAR_FILE)
    CHECK(!lstat(path, &st) && S_ISREG(st.st_mode));
#else
    CHECK(!lstat(path, &st) && S_ISSOCK(st.st_mode));
#endif
    return prior_reboot(cmd);
}
