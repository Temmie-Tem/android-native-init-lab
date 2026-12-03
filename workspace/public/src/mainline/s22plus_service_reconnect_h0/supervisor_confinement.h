/* The outer SysV child stays in the initial PID namespace. After creating
 * its child it only reports to the observer, releases the pipe, waits, and
 * can stop that child via its original pidfd. No file opens or fd duplication
 * are permitted once the filter is installed, so its fd identities are stable. */
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stddef.h>

#define LOAD_NR BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr))
#define ARG_LOW(n) BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, args[n]))
#define ARG_HIGH(n) BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, args[n]) + 4)
#define MATCH(value, yes, no) BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, (unsigned int)(value), (yes), (no))
#define PERMIT BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW)
#define REFUSE BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EPERM)
#define SIMPLE(nr) MATCH((nr), 0, 1), PERMIT
#define FD_ONLY(nr, fd) MATCH((nr), 0, 4), ARG_LOW(0), MATCH((fd), 0, 1), PERMIT, REFUSE

static int confine_supervisor(int observer_socket, int release_pipe, int child_pidfd)
{
    struct sock_filter rules[] = {
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, arch)),
        MATCH(AUDIT_ARCH_AARCH64, 1, 0), BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),
        LOAD_NR,
        SIMPLE(SYS_wait4), SIMPLE(SYS_close), SIMPLE(SYS_clock_gettime),
        SIMPLE(SYS_clock_nanosleep), SIMPLE(SYS_nanosleep), SIMPLE(SYS_rt_sigreturn),
        SIMPLE(SYS_exit), SIMPLE(SYS_exit_group),
        FD_ONLY(SYS_write, release_pipe), FD_ONLY(SYS_sendto, observer_socket),
        MATCH(SYS_pidfd_send_signal, 1, 0), REFUSE,
        ARG_LOW(0), MATCH(child_pidfd, 1, 0), REFUSE,
        ARG_LOW(1), MATCH(SIGKILL, 1, 0), REFUSE,
        ARG_LOW(2), MATCH(0, 1, 0), REFUSE,
        ARG_HIGH(2), MATCH(0, 1, 0), REFUSE,
        ARG_LOW(3), MATCH(0, 1, 0), REFUSE,
        PERMIT
    };
    struct sock_fprog filter = { .len = sizeof(rules) / sizeof(rules[0]), .filter = rules };
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) return errno;
    return prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &filter) ? errno : 0;
}
#undef FD_ONLY
#undef SIMPLE
#undef REFUSE
#undef PERMIT
#undef MATCH
#undef ARG_HIGH
#undef ARG_LOW
#undef LOAD_NR
