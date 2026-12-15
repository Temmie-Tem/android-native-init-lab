/* Linux virt PID 1. Serial evidence only. No access to host disks, USB or LAN. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/reboot.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>
#include "lab.h"

uint64_t ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_BOOTTIME, &t)) _exit(90);
    return (uint64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static int terminate(pid_t pid)
{
    int status;
    if (pid <= 1 || kill(pid, SIGKILL)) return 0;
    return waitpid(pid, &status, 0) == pid && WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL;
}

int main(void)
{
    if (getpid() != 1) return 91;
    int out = open("/serial", O_WRONLY | O_NOFOLLOW);
    FILE *input = fopen("/study", "r");
    char token[33];
    unsigned kind, duty, seconds, halt;
    if (out < 0 || !input ||
        fscanf(input, "LAB2 %32[0-9a-f] %u %u %u %u", token, &kind, &duty, &seconds, &halt) != 5 ||
        strlen(token) != 32 || fgetc(input) != '\n' || fgetc(input) != EOF ||
        (kind != 1 && kind != 2) || (duty != 25 && duty != 75) ||
        seconds < 5 || seconds > LAB_MAX_SECONDS || halt > 1) return 92;
    fclose(input);
    struct progress *p = mmap(NULL, sizeof *p, PROT_READ | PROT_WRITE,
                              MAP_ANONYMOUS | MAP_SHARED, -1, 0);
    if (p == MAP_FAILED) return 93;
    atomic_init(&p->units, 0);
    int pipefd[2];
    if (pipe2(pipefd, O_NONBLOCK | O_CLOEXEC)) return 94;
    uint64_t start = ms();
    pid_t worker = fork();
    if (!worker) {
        close(out);
        close(pipefd[0]);
        close(pipefd[1]);
        work(p, kind, duty, start);
        _exit(1);
    }
    if (worker < 0) return 95;
    pid_t meter = fork();
    if (!meter) {
        close(out);
        close(pipefd[0]);
        /* Simulated meter liveness, not a physical temperature sensor. */
        for (;;) {
            uint64_t now = ms();
            if (halt && now-start >= 2000) {
                uint64_t marker = now | (UINT64_C(1) << 63);
                if (write(pipefd[1], &marker, sizeof marker) != sizeof marker) _exit(3);
                for (;;) pause();
            }
            if (write(pipefd[1], &now, sizeof now) != sizeof now) _exit(2);
            if (usleep(100000)) _exit(4);
        }
    }
    if (meter < 0) return 96;
    close(pipefd[1]);
    dprintf(out, "LAB2 START %s %u %u %u %u\n", token, kind, duty, seconds, halt);
    unsigned samples = 0, tick = 0;
    uint64_t last = start, before = 0, finish = 0, age = 0, trigger = 0, poll = start;
    const char *reason = "INVALID";
    for (;;) {
        uint64_t stamp, now = ms();
        if (now-poll >= 1250) break;
        poll = now;
        while (read(pipefd[0], &stamp, sizeof stamp) == sizeof stamp) {
            int marker = (int)(stamp >> 63);
            stamp &= UINT64_MAX >> 1;
            if (trigger || stamp < last || stamp > ms() || stamp-last >= 1250 ||
                (samples && stamp-last < 100)) return 97;
            if (marker) {
                if (!halt || !samples || stamp-start < 2000 || stamp-start >= 2250) return 98;
                trigger = stamp-start;
                continue;
            }
            if (halt && stamp-start >= 2000) return 99;
            last = stamp;
            ++samples;
        }
        now = ms();
        finish = now-start;
        age = now-last;
        if (age >= 1250) {
            reason = trigger ? "STALE" : "INVALID";
            break;
        }
        if (finish >= (tick+1)*1000u) {
            uint64_t n = atomic_load(&p->units);
            if (n <= before || !samples || finish >= (tick+1)*1000u+500) break;
            before = n;
            ++tick;
            dprintf(out, "LAB2 SAMPLE %u %lu %lu %u %lu\n", tick, finish, n, samples, age);
            if (tick == seconds) {
                reason = "DONE";
                break;
            }
        }
        usleep(10000);
    }
    int stopped = terminate(worker);
    stopped &= terminate(meter);
    dprintf(out, "LAB2 END %s %s %u %lu %u %lu %lu %d\n", token, reason, tick, finish, samples, age, trigger, stopped);
    tcdrain(out);
    usleep(100000);
    reboot(RB_POWER_OFF);
    for (;;) pause();
}
