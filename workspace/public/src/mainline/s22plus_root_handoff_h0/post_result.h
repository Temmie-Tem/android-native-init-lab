/* Same producer after the selected media backend on VM and handset. */
static int handoff_result(int client, const uint8_t *witness, int (*mount_root)(void), const char handoff_magic[8],
                          int (*verify_media)(dev_t))
{
    uint8_t record[136 + 48 + 32] = {0};
    memcpy(record, witness, 136);
    memcpy(record, handoff_magic, 8);
    int rc = mount_root();
    struct stat root, init, actual_root, actual_init;
    if (!rc && (stat("/newroot", &root) || stat("/newroot/usr/sbin/init", &init))) rc = errno;
    if (!rc) {
        pid_t pid = fork();
        if (pid == 0) {
            char *const args[] = {"/handoff/coordinator", NULL};
            char *const env[] = {"PATH=/usr/sbin", NULL};
            execve(args[0], args, env);
            _exit(127);
        }
        if (pid < 0) rc = errno;
        else {
            int status = 0;
            pid_t got;
            do { got = waitpid(pid, &status, 0); } while (got < 0 && errno == EINTR);
            if (got != pid || !WIFEXITED(status) || WEXITSTATUS(status)) {
                rc = ECANCELED;
                dprintf(2, "G0Q_HANDOFF_REFUSED status=%d\n", status);
            }
        }
    }
    struct statvfs flags;
    unsigned long required = ST_NODEV | ST_RDONLY | ST_NOSUID | ST_NOEXEC;
    if (!rc && (stat("/proc/1/root", &actual_root) || stat("/proc/1/exe", &actual_init) ||
        statvfs("/proc/1/root", &flags) || (flags.f_flag & required) != required ||
        root.st_dev != actual_root.st_dev || root.st_ino != actual_root.st_ino ||
        init.st_dev != actual_init.st_dev || init.st_ino != actual_init.st_ino ||
        root.st_dev != init.st_dev)) rc = ESTALE;
    if (!rc && verify_media) rc = verify_media(actual_root.st_dev);
    uint64_t finished = now_ms();
    if (finished >= 510000 && !rc) rc = ETIMEDOUT;
    g_put64(record + 136, finished);
    g_put32(record + 144, rc);
    if (!rc) {
#ifdef G0Q_INSTALLED_NETWORK
        network_root_dev = actual_root.st_dev;
#endif
        g_put32(record + 148, 1);
        g_put64(record + 152, actual_root.st_dev);
        g_put64(record + 160, actual_root.st_ino);
        g_put64(record + 168, actual_init.st_ino);
        g_put64(record + 176, flags.f_flag & required);
    }
    g_tag(record+184, canary_key, canary_id, 30, record, 184);
    if (now_ms() >= deadline) return ETIMEDOUT;
    int e = transfer(client, record, sizeof(record), 1);
    if (!e) g_hash(record, sizeof(record), ml030_result_digest);
    return e;
}
