// SPDX-License-Identifier: MIT
/* The reader commits the first nonempty capture. Freeze once, never poll
 * again after cutoff, and never send a preliminary banner on ttyGS0. */
#define RESULT "/sys/module/pcie_qcom/parameters/y2q_result"

static void freeze_rc0(char *out, int size)
{
    if (sample.result != VERIFIED && sample.result != ALREADY_USB) {
        strcpy(out, "skip=mux");
        return;
    }
    while (boot_ms() < 120000 && udc_slot() != 1) {
        set_slot();
        usleep(50000);
    }
    set_slot();
    if (udc_slot() != 1 || boot_ms() >= 20000) {
        strcpy(out, "skip=late");
        return;
    }
    int error = write_attribute(RESULT, "start\n");
    if (error) {
        snprintf(out, size, "trigger=-%d", error);
        return;
    }
    const long long cutoff = boot_ms() + 5000;
    do {
        int n = read_attr(RESULT, out, size);
        if (n <= 1 || n >= size || out[n-1] != '\n' || memchr(out, 0, n) ||
            memchr(out, '\n', n-1)) {
            strcpy(out, "invalid");
            return;
        }
        out[n-1] = 0;
        if (!strncmp(out, "done ", 5)) return;
        usleep(20000);
    } while (boot_ms() < cutoff && boot_ms() < 130000);
}
