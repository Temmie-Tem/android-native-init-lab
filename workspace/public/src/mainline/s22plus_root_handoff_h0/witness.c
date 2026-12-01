/* Built separately from the observer. This fixed RAM child has no transport key. */
#define _GNU_SOURCE
#include <poll.h>
#include <stddef.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include "witness_socket.h"

int main(void)
{
    struct sockaddr_un address;
    socklen_t len = witness_address(&address);
    int fd = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    if (getpid() == 1 || getppid() != 1 || fd < 0 ||
        connect(fd, (struct sockaddr *)&address, len)) return 1;
    if (send(fd, "W", 1, MSG_NOSIGNAL) != 1) return 1;
    /* Stay alive while the original observer checks this very process. */
    struct pollfd wait = { .fd = fd, .events = POLLIN };
    char reply;
    return poll(&wait, 1, 10000) == 1 && recv(fd, &reply, 1, 0) == 1 && reply == 'K' ? 0 : 1;
}
