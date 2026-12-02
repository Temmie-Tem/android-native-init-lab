/* AArch64 fixture. Redirect only the inputs observed by the rendered proof. */
#define main observer_main
#include "observer.c"
#undef main

static const char *fixture;
static long processor_count;
static unsigned clocks;
static uint64_t clock_base;
static const char *online;

static const char *local_path(const char *path, char relative[512]) {
    if (!strcmp(path, SMP_CPU_ROOT "/online")) path = online;
    snprintf(relative, 512, "%s%s", fixture, path);
    return relative;
}

int __real_open(const char *path, int flags, ...);
int __wrap_open(const char *path, int flags, ...) {
    char relative[512];
    if ((flags & O_ACCMODE) != O_RDONLY) abort();
    return __real_open(local_path(path, relative), flags);
}

DIR *__real_opendir(const char *path);
DIR *__wrap_opendir(const char *path) {
    char relative[512];
    return __real_opendir(local_path(path, relative));
}

int __real_stat(const char *path, struct stat *value);
int __wrap_stat(const char *path, struct stat *value) {
    char relative[512];
    return __real_stat(local_path(path, relative), value);
}

long __wrap_sysconf(int attribute) {
    if (attribute != _SC_NPROCESSORS_ONLN) abort();
    return processor_count;
}

pid_t __wrap_getpid(void) { return 2; }
pid_t __wrap_getppid(void) { return 1; }

int __wrap_clock_gettime(clockid_t id, struct timespec *ts) {
    if (id != CLOCK_BOOTTIME) abort();
    uint64_t ms = clock_base + 20 * clocks++;
    ts->tv_sec = ms / 1000;
    ts->tv_nsec = (ms % 1000) * 1000000;
    return 0;
}

int __wrap_uname(struct utsname *value) {
    memset(value, 0, sizeof(*value));
    strcpy(value->release, "fixture-smp");
    return 0;
}

static void emit(const void *data, size_t size) {
    if (fwrite(data, 1, size, stdout) != size) abort();
}

int main(int argc, char **argv) {
    if (argc != 4) return 64;
    fixture = argv[1];
    setenv("RUNLEVEL", "2", 1);
    setenv("PREVLEVEL", "N", 1);
    uint8_t nonce[32] = {3}, later[32] = {4};
    uint8_t first[G0Q_RESPONSE_SIZE], second[G0Q_RESPONSE_SIZE];
    clock_base = 1000;
    processor_count = strtol(argv[2], NULL, 10);
    online = "/first";
    int error = proof(nonce, first);
    if (error) return error;
    emit(first, sizeof(first));
    emit(fdt, fdt_size);
#ifdef SMP_FIXTURE
    clock_base = 60000;
    processor_count = strtol(argv[3], NULL, 10);
    online = "/late";
    error = proof(later, second);
    if (error) return error;
    uint8_t witness[168] = {0};
    memcpy(witness, "G030WIT1", 8);
    memcpy(witness + 8, canary_id, 32);
    memcpy(witness + 40, nonce, 32);
    memcpy(witness + 72, later, 32);
    memcpy(witness + 104, first + 72, 16);
    memcpy(witness + 120, first + 216, 8);
    memcpy(witness + 128, second + 216, 8);
    g_tag(witness + 136, canary_key, canary_id, 17, witness, 136);
    emit(witness, sizeof(witness));
    uint8_t sidecar[SMP_LATE_BODY + 32];
    smp_late_record(sidecar, first, witness, second);
    emit(sidecar, sizeof(sidecar));
    uint8_t digest[32] = {5};
    smp_bind_return(digest);
    emit(digest, sizeof(digest));
#endif
    return 0;
}
