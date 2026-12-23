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
    int n = snprintf(line, sizeof line, WITNESS " timer=1 route=%02x%02x debian1\n",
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
    publish(UDC_WAIT);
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
