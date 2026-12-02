/* Successor only. All reads are fixed, bounded sysfs observations. */
#define SMP_CPU_ROOT "/sys/devices/system/cpu"
#define SMP_THERMAL_ROOT "/sys/class/thermal"
#define SMP_DIAG_SIZE (3U * 52U + 17U * 8U)
#define SMP_LATE_BODY (136U + 32U + 8U + SMP_DIAG_SIZE)

static int smp_cpu_list(const char *text, size_t size, char separator, uint32_t *result) {
    uint32_t mask = 0;
    size_t i = 0;
    if (!size || text[--size] != '\n') return EINVAL;
    while (i < size) {
        if (text[i] < '0' || text[i] > '7') return EINVAL;
        unsigned first = (unsigned)(text[i++] - '0'), last = first;
        if (i < size && text[i] == '-') {
            if (++i == size || text[i] < '0' || text[i] > '7') return EINVAL;
            last = (unsigned)(text[i++] - '0');
            if (last < first) return EINVAL;
        }
        uint32_t bits = ((2U << last) - 1U) ^ ((1U << first) - 1U);
        if (mask & bits) return EINVAL;
        mask |= bits;
        if (i == size) break;
        if (text[i++] != separator || i == size) return EINVAL;
    }
    if (!mask) return EINVAL;
    *result = mask;
    return 0;
}

static int smp_online(uint32_t *count, uint32_t *mask) {
    char text[32];
    size_t size;
    int error = read_small(SMP_CPU_ROOT "/online", text, sizeof(text), &size);
    if (error) return error;
    if ((error = smp_cpu_list(text, size, ',', mask))) return error;
    errno = 0;
    long cpus = sysconf(_SC_NPROCESSORS_ONLN);
    if (cpus < 0) return errno ? errno : EIO;
    if (!(*mask & 1U) || cpus < 1 || cpus > 8 || cpus != __builtin_popcount(*mask)) return EINVAL;
    *count = (uint32_t)cpus;
    return 0;
}

static int smp_text(const char *path, char *text, size_t capacity, size_t *size) {
    int error = read_small(path, text, capacity, size);
    if (error) return error;
    if (*size < 2 || text[*size - 1] != '\n' || memchr(text, 0, *size)) return EINVAL;
    text[--*size] = 0;
    return 0;
}

static int smp_number(const char *path, int temperature, uint32_t *value) {
    char text[32], *end;
    size_t size;
    int error = smp_text(path, text, sizeof(text), &size);
    if (error) return error;
    const char *digits = text + (temperature && text[0] == '-');
    if (!*digits || digits[strspn(digits, "0123456789")]) return EINVAL;
    errno = 0;
    long number = strtol(text, &end, 10);
    if (errno || end != text + size ||
        (temperature ? number < INT32_MIN || number > INT32_MAX : number <= 0 || number > UINT32_MAX))
        return ERANGE;
    *value = (uint32_t)number;
    return 0;
}

static void smp_policy(unsigned cpu, uint8_t *out) {
    char path[128], text[33];
    size_t size;
    uint32_t value = 0;
    /* The policy directory is numbered after whichever CPU initialized it.
     * The per-CPU alias still leads to the domain if that CPU differs. */
    const char *format = SMP_CPU_ROOT "/cpu%u/cpufreq/%s";
    snprintf(path, sizeof(path), format, cpu, "related_cpus");
    int error = read_small(path, text, sizeof(text), &size);
    if (!error) error = smp_cpu_list(text, size, ' ', &value);
    g_put32(out, (uint32_t)error);
    g_put32(out + 4, value);
    snprintf(path, sizeof(path), format, cpu, "scaling_driver");
    error = smp_text(path, text, sizeof(text), &size);
    if (!error && (size > 32 || strspn(text, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") != size))
        error = EINVAL;
    g_put32(out + 8, (uint32_t)error);
    if (!error) memcpy(out + 12, text, size);
    value = 0;
    snprintf(path, sizeof(path), format, cpu, "scaling_cur_freq");
    error = smp_number(path, 0, &value);
    g_put32(out + 44, (uint32_t)error);
    g_put32(out + 48, value);
}

static const char *const smp_zones[] = {
    "cpu0-thermal", "cpu1-thermal", "cpu2-thermal", "cpu3-thermal",
    "cpu4-top-thermal", "cpu4-bottom-thermal", "cpu5-top-thermal", "cpu5-bottom-thermal",
    "cpu6-top-thermal", "cpu6-bottom-thermal", "cpu7-top-thermal", "cpu7-middle-thermal", "cpu7-bottom-thermal",
    "cpuss0-thermal", "cpuss1-thermal", "cpuss3-thermal", "cpuss4-thermal",
};

static void smp_diagnostics(uint8_t out[SMP_DIAG_SIZE], uint32_t mask) {
    smp_policy(0, out); /* CPU0 is required. */
    uint32_t middle = mask & 0x70;
    smp_policy(middle ? (unsigned)__builtin_ctz(middle) : 4U, out + 52);
    smp_policy(7, out + 104);
    uint8_t *thermal = out + 156;
    const size_t zones = sizeof(smp_zones) / sizeof(smp_zones[0]);
    _Static_assert(SMP_DIAG_SIZE == 156 + sizeof(smp_zones) / sizeof(smp_zones[0]) * 8, "diagnostics size");
    for (size_t i = 0; i < zones; ++i) g_put32(thermal + i * 8, ENOENT);
    DIR *dir = opendir(SMP_THERMAL_ROOT);
    if (!dir) {
        int error = errno;
        for (size_t i = 0; i < zones; ++i) g_put32(thermal + i * 8, (uint32_t)error);
        return;
    }
    uint32_t seen = 0;
    /* Limit enumeration independently of which zone numbers sysfs assigns. */
    int scan_error = EOVERFLOW;
    for (unsigned entry = 0; entry < 256; ++entry) {
        errno = 0;
        struct dirent *item = readdir(dir);
        if (!item) { scan_error = errno; break; }
        const char *name = item->d_name;
        const size_t prefix = sizeof("thermal_zone") - 1;
        if (strncmp(name, "thermal_zone", prefix)) continue;
        const char *number = name + prefix;
        size_t digits = strspn(number, "0123456789");
        if (!digits || digits > 10 || number[digits]) continue;
        char path[128], type[64];
        size_t size;
        snprintf(path, sizeof(path), SMP_THERMAL_ROOT "/thermal_zone%.10s/type", number);
        int error = smp_text(path, type, sizeof(type), &size);
        if (error) continue;
        for (size_t i = 0; i < zones; ++i) {
            if (strcmp(type, smp_zones[i])) continue;
            uint32_t bit = 1U << i;
            uint32_t value = 0;
            if (seen & bit) {
                error = EEXIST;
            } else {
                snprintf(path, sizeof(path), SMP_THERMAL_ROOT "/thermal_zone%.10s/temp", number);
                error = smp_number(path, 1, &value);
            }
            seen |= bit;
            g_put32(thermal + i * 8, (uint32_t)error);
            g_put32(thermal + i * 8 + 4, value);
            break;
        }
    }
    if (closedir(dir) && !scan_error) scan_error = errno;
    if (scan_error) {
        for (size_t i = 0; i < zones; ++i)
            if (!(seen & (1U << i))) g_put32(thermal + i * 8, (uint32_t)scan_error);
    }
}

static uint8_t smp_witness_chain[64];

static void smp_late_record(uint8_t record[SMP_LATE_BODY + 32U], const uint8_t *base,
                            const uint8_t *witness, const uint8_t *next) {
    memset(record, 0, SMP_LATE_BODY + 32U);
    memcpy(record, "G0QCPU01", 8);
    memcpy(record + 8, witness + 8, 128);
    g_hash(base, G0Q_RESPONSE_SIZE, record + 136);
    memcpy(record + 168, next + 228, 4);
    memcpy(record + 172, next + 352, 4);
    smp_diagnostics(record + 176, g_u32(next + 352));
    g_tag(record + SMP_LATE_BODY, canary_key, canary_id, 23, record, SMP_LATE_BODY);
    memcpy(smp_witness_chain, record + 136, 32);
    g_hash(record, SMP_LATE_BODY + 32U, smp_witness_chain + 32);
}

static int smp_send_late(int fd, const uint8_t *base, const uint8_t *witness, const uint8_t *next) {
    uint8_t record[SMP_LATE_BODY + 32U];
    smp_late_record(record, base, witness, next);
    return transfer(fd, record, sizeof(record), 1);
}

static void smp_bind_return(uint8_t digest[32]) {
    uint8_t chain[96];
    memcpy(chain, digest, 32);
    memcpy(chain + 32, smp_witness_chain, 64);
    g_hash(chain, sizeof(chain), digest);
}
