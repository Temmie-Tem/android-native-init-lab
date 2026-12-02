// SPDX-License-Identifier: MIT
/* VM-only synchronization for a reproducible cut before the first tty write.
 * These empty flags carry no receipt, operation nonce or status. */
#if CUT_BEFORE_WRITE
static void flag(const char *path)
{
    int fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (fd < 0 || close(fd) < 0)
        _exit(3);
}

static void await_flag(const char *path)
{
    for (int i = 0; i < 800; i++) {
        if (access(path, F_OK) == 0)
            return;
        usleep(10000);
    }
    dprintf(2, "H0_ERROR fixture-timeout %s\n", path);
    _exit(4);
}
#endif
