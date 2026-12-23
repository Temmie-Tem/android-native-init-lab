// SPDX-License-Identifier: MIT
/* The return thread is already armed. Nothing here owns a reboot or the mux. */
#include <arpa/inet.h>
#include <linux/capability.h>
#include <net/if.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include "link.h"

#define NCM GADGET "/functions/ncm.usb0"
static pid_t service;
static int started;

static void add_ncm(void)
{
    /* Link ACM first. Bind the pair once, without a second gadget. */
    if (mkdir(NCM, 0700) ||
        write_attribute(NCM "/dev_addr", DEVICE_MAC) ||
        write_attribute(NCM "/host_addr", HOST_MAC) ||
        symlink(NCM, CONFIGURATION "/ncm.usb0"))
        park("NCM_FAILED", 0);
}

static int address(const char *name, const char *ip)
{
    struct ifreq ifr = {0};
    struct sockaddr_in *sa = (void *)&ifr.ifr_addr;
    int fd = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    if (fd < 0 || strlen(name) >= IFNAMSIZ) return -1;
    strcpy(ifr.ifr_name, name);
    sa->sin_family = AF_INET;
    if (inet_pton(AF_INET, ip, &sa->sin_addr) != 1 || ioctl(fd, SIOCSIFADDR, &ifr))
        return -1;
    sa->sin_addr.s_addr = htonl(0xfffffffcU);
    if (ioctl(fd, SIOCSIFNETMASK, &ifr) || ioctl(fd, SIOCGIFFLAGS, &ifr)) return -1;
    ifr.ifr_flags |= IFF_UP;
    if (ioctl(fd, SIOCSIFFLAGS, &ifr)) return -1;
    return close(fd);
}

static int limit(int resource, rlim_t value)
{
    struct rlimit both = {value, value};
    return setrlimit(resource, &both);
}

static _Noreturn void serve(void)
{
    /* No shared VM, files or signal dispositions with PID 1. Drop reboot
     * from the bounding set before exec. The PON store also enforces TGID. */
    if (setsid() < 0 || prctl(PR_CAPBSET_DROP, CAP_SYS_BOOT, 0, 0, 0) ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) ||
        limit(RLIMIT_CORE, 0) || limit(RLIMIT_NPROC, 32) ||
        limit(RLIMIT_DATA, 64U << 20) || limit(RLIMIT_NOFILE, 128) ||
        mount("proc", "/proc", "proc", MS_NODEV|MS_NOEXEC|MS_NOSUID, NULL) ||
        mkdir("/dev/pts", 0755) ||
        mount("devpts", "/dev/pts", "devpts", MS_NOEXEC|MS_NOSUID, "mode=620,ptmxmode=0666") ||
        chown("/dev/kmsg", 0, 1000) || chmod("/dev/kmsg", 0440) ||
        address("usb0", DEVICE_IP))
        _exit(120);
    char *args[] = {"/bin/dropbear", "-F", "-E", "-s", "-w", "-j", "-k",
                    "-p", DEVICE_IP ":22", "-r", "/etc/host", "-P", "/run/sshd.pid", NULL};
    char *env[] = {"PATH=/bin", NULL};
    execve(args[0], args, env);
    _exit(121);
}

static void reap(int flags)
{
    pid_t pid;
    int status;
    while ((pid = waitpid(-1, &status, flags)) > 0) {
        if (pid == service) {
            service = 0;
            dprintf(2, "Y2Q_SERVICE exit=%d\n", status);
        }
    }
}

static void supervise(void)
{
    /* A configured UDC has the fixed deadline even after disconnect. Only
     * start once, and only on the two proven switch outcomes. */
    if (!started && (sample.result == VERIFIED || sample.result == ALREADY_USB) &&
        udc_slot() == 1) {
        started = 1;
        __atomic_store_n(&configured, 1, __ATOMIC_RELEASE);
        service = fork();
        if (service == 0) serve();
        if (service < 0) return_note("SERVICE_FORK_FAILED");
    }
    reap(WNOHANG);
}
