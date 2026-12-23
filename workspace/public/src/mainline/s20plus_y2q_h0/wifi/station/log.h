// SPDX-License-Identifier: MIT
/* The broker publishes only fixed verbs and numeric aggregates. No raw
 * kernel text, iw output or credentials reach the ACM function. */
static void await_result(char *out, int size)
{
    strcpy(out, "idle");
    while (boot_ms() < 505000) {
        set_slot();
        supervise();
        char status[256];
        int n = read_attr("/run/status", status, sizeof status);
        if (n > 0 && n < size && n < (int)sizeof status &&
            !memchr(status, '\n', n) && !memchr(status, 0, n)) {
            memcpy(out, status, n);
            out[n] = 0;
            if ((!strncmp(out, "off ", 4) && !strstr(out, "retry=1")) ||
                (!strncmp(out, "attach failed", 13) && !strstr(out, "code=13"))) break;
        }
        usleep(100000);
    }
}
