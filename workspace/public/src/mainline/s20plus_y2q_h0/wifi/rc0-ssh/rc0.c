// SPDX-License-Identifier: MIT
/* A single non-retrying write for each explicitly requested transition. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#define CONTROL "/sys/kernel/y2q_rc0"

static int show(char *s)
{
    int fd = open(CONTROL, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return -1;
    int n = read(fd, s, 384);
    close(fd);
    if (n <= 0 || n >= 384 || s[n-1] != '\n') return -1;
    s[n] = 0;
    return 0;
}

static int request(const char *cmd, const char *expect)
{
    char line[384];
    int fd = open(CONTROL, O_WRONLY | O_CLOEXEC);
    if (fd < 0) return 2;
    int n = write(fd, cmd, strlen(cmd)), err = errno;
    close(fd);
    if (n != (int)strlen(cmd)) {
        fprintf(stderr, "rc0 refused or uncertain (%d)\n", n < 0 ? err : EIO);
        return 3;
    }
    for (int i = 0; i < 250; ++i) {
        if (show(line)) return 2;
        if (!strncmp(line, "done ", 5)) {
            fputs(line, stdout);
            return strcmp(expect, "done ") || !strstr(line, " end=0\n");
        }
        if (!strncmp(line, expect, strlen(expect))) {
            fputs(line, stdout);
            return 0;
        }
        usleep(20000);
    }
    fprintf(stderr, "rc0 pending, inspect status\n");
    return 4;
}

int main(int argc, char **argv)
{
    const char *cmd = argc == 1 ? "all" : argv[1];
    char s[384];
    if (argc > 2) return 2;
    if (!strcmp(cmd, "status")) {
        if (show(s)) return 2;
        fputs(s, stdout);
        return 0;
    }
    if (!strcmp(cmd, "suppliers")) return request("suppliers\n", "ready ");
    if (!strcmp(cmd, "link")) return request("link\n", "linked ");
    if (!strcmp(cmd, "id")) return request("id\n", "done ");
    if (strcmp(cmd, "all")) return 2;
    int rc = request("suppliers\n", "ready ");
    if (!rc) rc = request("link\n", "linked ");
    if (!rc) rc = request("id\n", "done ");
    return rc;
}
