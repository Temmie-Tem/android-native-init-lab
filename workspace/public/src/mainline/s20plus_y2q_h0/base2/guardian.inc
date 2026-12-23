    /* No USB admission dependency on a sample or a sysfs read. */
    struct timespec next = {0};
    unsigned int due = RETURN_S - 10, frozen = 0, alarm_at = 0;
    const char *why;
    char reason = '0';
    struct timespec last_reply = {0};

    (void)unused;
    for (;;) {
        char status[8], code = '0';
        int fd = open("/sys/kernel/y2q_health", O_RDONLY | O_CLOEXEC);
        ssize_t n = -1;
        if (fd >= 0) {
            n = read(fd, status, sizeof status);
            close(fd);
        }
        struct timespec now;
        if (!clock_gettime(CLOCK_MONOTONIC, &now))
            next = now; /* Otherwise retain the previous absolute wakeup. */
        if (n == 4 && status[3] == '\n' &&
            (status[0] == '0' || status[0] == 'H' ||
             status[0] == 'L' || status[0] == 'N')) {
            code = status[0];
            last_reply = next;
            __atomic_store_n(&thermal_flags, ((unsigned)status[1] << 8) | status[2], __ATOMIC_RELEASE);
        } else if (next.tv_sec >= 20 && (next.tv_sec > last_reply.tv_sec + 5 ||
                   (next.tv_sec == last_reply.tv_sec + 5 && next.tv_nsec >= last_reply.tv_nsec))) {
            code = 'G';
        }
        if (code == 'H') {
            reason = 'H';
            break;
        }
        if (!alarm_at && code != '0' && next.tv_sec >= 20) {
            unsigned at = code == 'N' ? 38 : code == 'L' ? 44 : 50;
            while (at <= next.tv_sec) at += 18;
            alarm_at = at;
            reason = code;
            __atomic_store_n(&thermal_reason, code, __ATOMIC_RELEASE);
            __atomic_store_n(thermal_state, 2, __ATOMIC_RELEASE);
            syscall(SYS_kill, -1, SIGKILL);
            return_note("OBSERVATION_LOST");
        }
        if (alarm_at && next.tv_sec >= alarm_at) break;
        if (next.tv_sec >= due) {
            if (frozen) break;
            unsigned slot = return_slot;
            if (__atomic_load_n(&configured, __ATOMIC_ACQUIRE)) slot = 33;
            due = RETURN_S + SLOT_S * (slot < 34 ? slot : 0);
            frozen = 1;
        }
        next.tv_nsec += 200000000;
        if (next.tv_nsec >= 1000000000) {
            next.tv_sec++;
            next.tv_nsec -= 1000000000;
        }
        unsigned wake = alarm_at && alarm_at < due ? alarm_at : due;
        if (next.tv_sec >= wake) next = (struct timespec){wake, 0};
        int err;
        while ((err = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL)) == EINTR)
            ;
        if (err) {
            struct timespec rest = {0, 200000000};
            while (nanosleep(&rest, &rest) && errno == EINTR)
                ;
        }
    }
    __atomic_store_n(&thermal_reason, reason, __ATOMIC_RELEASE);
    __atomic_store_n(thermal_state, 2, __ATOMIC_RELEASE);
    syscall(SYS_kill, -1, SIGKILL);
    return_note(reason == '0' ? "TIMER_STOP" : "THERMAL_STOP");
