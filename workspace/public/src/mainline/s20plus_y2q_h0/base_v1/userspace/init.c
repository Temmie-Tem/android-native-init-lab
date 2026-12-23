// SPDX-License-Identifier: MIT
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <termios.h>
#include <unistd.h>

#include "build-id.h"

#define UDC "a600000.usb"
#define GADGET "/config/usb_gadget/y2q"
#define FUNCTION GADGET "/functions/acm.usb0"
#define CONFIGURATION GADGET "/configs/c.1"
#define WITNESS "S20PLUS_Y2Q_MAINLINE_V1 id=" Y2Q_BUILD_ID " pid=1"

static int write_attribute(const char *path, const char *value)
{
    const int fd = open(path, O_WRONLY | O_CLOEXEC);
    const size_t length = strlen(value);
    int error = 0;

    if (fd < 0)
        return errno;
    const ssize_t written = write(fd, value, length);
    if (written < 0)
        error = errno;
    else if ((size_t)written != length)
        error = EIO;
    if (close(fd) < 0 && !error)
        error = errno;
    return error;
}

#define SLOT "/sys/kernel/y2q_slot"
static unsigned return_slot;
static _Noreturn void park(const char *stage, int error)
{
    dprintf(STDERR_FILENO, WITNESS " stage=%s errno=%d\n", stage, error);
    if (!return_slot) return_slot = 1;
    if (return_slot == 1) (void)write_attribute(SLOT, "1");
    for (;;)
        pause();
}

static void mount_runtime(void)
{
    if (mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID, NULL) < 0)
        park("DEVTMPFS_FAILED", errno);
    if (mount("sysfs", "/sys", "sysfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL) < 0)
        park("SYSFS_FAILED", errno);
    if (mount("configfs", "/config", "configfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL) < 0)
        park("CONFIGFS_FAILED", errno);
}

static void add_ncm(void);

static void create_gadget(void)
{
    const char *const directories[] = {
        GADGET, GADGET "/strings/0x409", CONFIGURATION, FUNCTION,
    };
    for (size_t i = 0; i < sizeof(directories) / sizeof(directories[0]); ++i) {
        if (mkdir(directories[i], 0700) < 0)
            park("GADGET_MKDIR_FAILED", errno);
    }

    const struct {
        const char *path;
        const char *value;
    } attributes[] = {
        { GADGET "/idVendor", "0x1d6b" },
        { GADGET "/idProduct", "0x0104" },
        { GADGET "/strings/0x409/product", "S20+ y2q mainline witness" },
        { GADGET "/strings/0x409/serialnumber", "y2q-" Y2Q_BUILD_ID },
    };
    for (size_t i = 0; i < sizeof(attributes) / sizeof(attributes[0]); ++i) {
        const int error = write_attribute(attributes[i].path, attributes[i].value);
        if (error)
            park("GADGET_ATTRIBUTE_FAILED", error);
    }
    if (symlink(FUNCTION, CONFIGURATION "/acm.usb0") < 0)
        park("ACM_LINK_FAILED", errno);

    add_ncm();
    const int error = write_attribute(GADGET "/UDC", UDC);
    if (error)
        park("UDC_BIND_FAILED", error);
}

#include "mux.h"

static unsigned udc_slot(void)
{
    char state[32];
    int n = read_attr("/sys/class/udc/" UDC "/state", state, sizeof state);
    if (n <= 0) return 3;
    if (n == 13 && !memcmp(state, "not attached\n", 13)) return 0;
    return n == 11 && !memcmp(state, "configured\n", 11) ? 1 : 2;
}

static unsigned skip_slot(void)
{
    static const unsigned char none[sizeof initial];
    const unsigned pin = initial[1] >> 6;
    if (!memcmp(initial, none, sizeof none)) return udc_slot() ? 0 : 1;
    if (initial[0] != 0x81 && initial[0] != 0x82) return 2;
    if ((initial[1] & 7) != 1 || (pin != 1 && pin != 2)) return 3;
    return initial[2] & ~CC1_BENIGN ? 4 : 0;
}

/* Refreshed by the witness loop, so the UDC state is the last one seen. */
static void set_slot(void)
{
    static const unsigned ok[] = {0x09010000, 2, 0x0c000000, 0x03000000, 0x0c030000};
    unsigned slot = 1 + sample.result;
    if (sample.stage != FINISHED) return;
    if (sample.result == VERIFIED) slot = 20 + udc_slot();
    else if (sample.result == ALREADY_USB) slot = 24 + udc_slot();
    else if (sample.result == SKIP) slot = 28 + skip_slot();
    else if (sample.result == NO_ADAPTER) {
        unsigned i = 0;
        while (i < 5 && se0[i] == ok[i]) i++;
        slot = 14 + i;
    }
    return_slot = slot;
    char val[16];
    snprintf(val, sizeof val, "%u", slot);
    (void)write_attribute(SLOT, val);
}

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


// SPDX-License-Identifier: MIT
/* The composite descriptor must bind both functions at once. Publish the
 * ACM line before configuring IP or starting any userspace service. */
static void enter_debian(void)
{
    if (address("usb0", DEVICE_IP) ||
        mount("proc", "/proc", "proc", MS_NOSUID|MS_NODEV|MS_NOEXEC, NULL) ||
        chmod("/dev/kmsg", 0400) ||
        prctl(PR_CAPBSET_DROP, CAP_SYS_BOOT, 0, 0, 0))
        park("SETUP", errno);
    (void)write_attribute("/proc/sys/kernel/dmesg_restrict", "0");
    /* Admission latches the long slot and starts the EPSS/heap workers. */
    while (boot_ms() < 150000 && write_attribute(SLOT, "34"))
        usleep(100000);
    if (boot_ms() >= 150000)
        park("NO_ADMISSION", 0);
    if (write_attribute("/sys/kernel/y2q_power", "muxok"))
        park("POWER", 0);
    for (int i = 0; i < 50; i++) {
        char state[1024];
        int n = read_attr("/sys/kernel/y2q_status", state, sizeof(state)-1);
        if (n > 0) {
            state[n] = 0;
            if (strstr(state, "off_attempt=off_verified ") ||
                strstr(state, "off_attempt=already_off ")) {
                if (close_range(3, UINT_MAX, 0) || clearenv() ||
                    setenv("PATH", "/usr/sbin:/usr/bin:/sbin:/bin", 1))
                    park("EXEC_SETUP", errno);
                execl("/usr/lib/systemd/systemd", "/sbin/init", "--system",
                      "--unit=resident.target", "--crash-action=freeze", NULL);
                park("SYSTEMD", errno);
            }
        }
        usleep(100000);
    }
    park("OFF_UNPROVED", 0);
}

static _Noreturn void witness(void)
{
    char line[256];
    int n = snprintf(line, sizeof line, WITNESS " timer=1 route=%02x%02x base-v1\n",
                     sample.stage, sample.result);
    int fd = open("/dev/ttyGS0", O_WRONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC);
    struct termios mode;
    if (n < 1 || n >= (int)sizeof line || fd < 0 || tcgetattr(fd, &mode))
        park("ACM", errno);
    cfmakeraw(&mode);
    if (tcsetattr(fd, TCSANOW, &mode))
        park("ACM_MODE", errno);
    while (boot_ms() < 344000) {
        set_slot();
        if (boot_ms() < 150000 && (sample.result == VERIFIED || sample.result == ALREADY_USB) &&
            udc_slot() == 1) {
            /* Keep the observer optional. It may open after NCM configuration. */
            if (!fork()) {
                while (boot_ms() < 540000) {
                    (void)!write(fd, line, n);
                    sleep(1);
                }
                _exit(0);
            }
            (void)!write(fd, line, n);
            close(fd);
            enter_debian();
        }
        (void)!write(fd, line, n);
        usleep(250000);
    }
    park("NO_SERVICE", 0);
}

int main(void)
{
    if (getpid() != 1)
        return 1;
    mount_runtime();
    if (write_attribute(SLOT, "0"))
        park("RETURN_NOT_ARMED", 0);
    for (int i = 0; i < 360; ++i) {
        if (!access("/sys/class/udc/" UDC, F_OK)) {
            create_gadget();
            mux_once();
            set_slot();
            witness();
        }
        usleep(250000);
    }
    park("UDC_NOT_PRESENT", ENODEV);
}
