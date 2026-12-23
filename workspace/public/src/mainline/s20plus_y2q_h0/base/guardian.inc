/* Splice into the retained return thread before open_store. Keep calls here
 * independent of I2C, Dropbear, mounts on the service side and hardware. */
    struct timespec next;
    unsigned int due = RETURN_S - 10, frozen = 0, live = 0;
    const char *why;
    int early = 1;

    (void)unused;
    if (clock_gettime(CLOCK_MONOTONIC, &next)) goto stop;
    time_t grace = next.tv_sec + 4;
    for (;;) {
        char status[8];
        int health = open("/sys/kernel/y2q_health", O_RDONLY | O_CLOEXEC);
        ssize_t n = -1;
        if (health >= 0) {
            n = read(health, status, sizeof status);
            close(health);
        }
        if (n == 3 && !memcmp(status, "ok\n", 3)) {
            live = 1;
            __atomic_store_n(thermal_state, 1, __ATOMIC_RELEASE);
        } else if (live || next.tv_sec >= grace ||
                 (n > 0 && (n != 5 || memcmp(status, "wait\n", 5)))) {
            goto stop;
        }

        if (next.tv_sec >= due) {
            if (frozen) break;
            unsigned slot = return_slot;
            if (__atomic_load_n(&configured, __ATOMIC_ACQUIRE)) slot = 33;
            due = RETURN_S + SLOT_S * (slot < 34 ? slot : 0);
            frozen = 1;
        }
        if (clock_gettime(CLOCK_MONOTONIC, &next)) goto stop;
        next.tv_nsec += 200000000;
        if (next.tv_nsec >= 1000000000) {
            next.tv_sec++;
            next.tv_nsec -= 1000000000;
        }
        if (next.tv_sec >= due) next = (struct timespec){due, 0};
        int err;
        while ((err = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL)) == EINTR)
            ;
        if (err) goto stop;
    }
    early = 0;
stop:
    /* This RAM namespace has only init and its disposable service tree.
     * Stop new forks first, then stop all userspace descendants even if
     * the following one-shot PON request cannot be verified. */
    __atomic_store_n(thermal_state, 2, __ATOMIC_RELEASE);
    syscall(SYS_kill, -1, SIGKILL);
    return_note(early ? "THERMAL_STOP" : "TIMER_STOP");
