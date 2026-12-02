// SPDX-License-Identifier: MIT
/* The relay observes its own VM's PID 1 at syscall stops. Only the fixed
 * first-reply write is held while dummy_hcd disconnects. No registers change. */
#include <sys/ptrace.h>
#include <linux/ptrace.h>
#include <sys/syscall.h>
#include <sys/wait.h>

static void stopped(int expected)
{
    int status;
    if (waitpid(1, &status, 0) != 1 || !WIFSTOPPED(status) || WSTOPSIG(status) != expected)
        fail("VM-syscall-stop");
}

static void start_observer(void)
{
    if (ptrace(PTRACE_SEIZE, 1, 0, PTRACE_O_TRACESYSGOOD) ||
        ptrace(PTRACE_INTERRUPT, 1, 0, 0))
        fail("VM-observer-start");
    stopped(SIGTRAP);
}

static struct ptrace_syscall_info next_syscall(void)
{
    struct ptrace_syscall_info info = {0};
    if (ptrace(PTRACE_SYSCALL, 1, 0, 0))
        fail("VM-syscall-resume");
    stopped(SIGTRAP | 0x80);
    if (ptrace(PTRACE_GET_SYSCALL_INFO, 1, sizeof(info), &info) < 0)
        fail("VM-syscall-info");
    return info;
}

static void first_reply_start(void)
{
    for (;;) {
        struct ptrace_syscall_info info = next_syscall();
        if (info.op != PTRACE_SYSCALL_INFO_ENTRY || info.entry.nr != __NR_write ||
            info.entry.args[0] <= 2 || info.entry.args[2] < 8 || info.entry.args[2] > 192)
            continue;
        errno = 0;
        long word = ptrace(PTRACE_PEEKDATA, 1, info.entry.args[1], 0);
        if (errno)
            fail("VM-reply-prefix");
        if (!memcmp(&word, "\nY2Q7 R ", 8))
            return;
    }
}

static void first_reply_end(void)
{
    struct ptrace_syscall_info info = next_syscall();
    if (info.op != PTRACE_SYSCALL_INFO_EXIT || !info.exit.is_error || info.exit.rval != -EIO)
        fail("VM-first-write-did-not-fail-with-EIO");
    dprintf(2, "H0_FIRST_WRITE_EIO\n");
    if (ptrace(PTRACE_DETACH, 1, 0, 0))
        fail("VM-observer-end");
}
