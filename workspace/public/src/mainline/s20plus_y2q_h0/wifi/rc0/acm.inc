// SPDX-License-Identifier: MIT
/* Private build of the y2q RAM witness. Only the RC0 parameter crosses ACM. */
static char result[448];

static void read_rc0(void)
{
    const char path[] = "/sys/module/pcie_qcom/parameters/y2q_result";
    for (int attempt = 0; attempt < 24; ++attempt) {
        int fd = open(path, O_RDONLY | O_CLOEXEC);
        if (fd < 0) {
            snprintf(result, sizeof(result), "Y2Q_RC0 unavailable=%d\n", errno);
            return;
        }
        ssize_t n = read(fd, result, sizeof(result)-1);
        close(fd);
        if (n == 8 && !memcmp(result, "pending\n", 8)) {
            sleep(1);
            continue;
        }
        if (n > 8 && n < (ssize_t)sizeof(result)-1 && result[n-1] == '\n' &&
            !memcmp(result, "Y2Q_RC0 ", 8) && !memchr(result, '\n', n-1) &&
            !memchr(result, 0, n)) {
            result[n] = 0;
            if (strstr(result, " end="))
                return;
        }
        strcpy(result, "Y2Q_RC0 invalid_result\n");
        return;
    }
    strcpy(result, "Y2Q_RC0 no_terminal_result\n");
}
