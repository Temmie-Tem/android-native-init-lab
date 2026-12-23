    /* The worker owns the bus. PID 1 only requests close and polls cached
     * completion for at most 0.4 s before its single PON attempt. */
    int ctl = open("/sys/kernel/y2q_power", O_WRONLY | O_CLOEXEC);
    if (ctl >= 0) {
        ssize_t sent = write(ctl, reason == '0' ? "exit" : "stop", 4);
        close(ctl);
        if (sent == 4) {
            unsigned i;
            for (i = 0; i < 20; i++) {
                char out[2];
                ctl = open("/sys/kernel/y2q_power", O_RDONLY | O_CLOEXEC);
                if (ctl < 0) break;
                ssize_t got = read(ctl, out, sizeof out);
                close(ctl);
                if (got != 2 || out[0] == '1') break;
                struct timespec pause_time = {0, 20000000};
                nanosleep(&pause_time, NULL);
            }
            if (i == 20) return_note("POWER_CLOSE_TIMEOUT");
        }
    }
