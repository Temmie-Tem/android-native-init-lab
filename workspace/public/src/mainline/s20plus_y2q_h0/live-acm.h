/* SPDX-License-Identifier: MIT */
static size_t live_report(char *out, size_t size)
{
    char state[5];
    int fd = open("/sys/kernel/y2q_live", O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return 0;
    ssize_t n = read(fd, state, sizeof(state));
    close(fd);
    if (n != 4 || state[3] != '\n')
        return 0;
    for (int i = 0; i < 3; ++i)
        if (!((state[i] >= '0' && state[i] <= '9') ||
              (state[i] >= 'a' && state[i] <= 'f')))
            return 0;
    int count = snprintf(out, size, "\nY2Q5 " Y2Q_BUILD_ID " %.3s\n", state);
    return count > 0 && (size_t)count < size ? (size_t)count : 0;
}
