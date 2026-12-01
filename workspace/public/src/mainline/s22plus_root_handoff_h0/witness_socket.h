#ifndef S22PLUS_HANDOFF_WITNESS_ADDRESS_H
#define S22PLUS_HANDOFF_WITNESS_ADDRESS_H
#include <stddef.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>

static socklen_t witness_address(struct sockaddr_un *address)
{
    static const char name[] = "s22plus.ro.pid1.v1";
    memset(address, 0, sizeof(*address));
    address->sun_family = AF_UNIX;
    memcpy(address->sun_path + 1, name, sizeof(name) - 1);
    return offsetof(struct sockaddr_un, sun_path) + sizeof(name);
}
#endif
