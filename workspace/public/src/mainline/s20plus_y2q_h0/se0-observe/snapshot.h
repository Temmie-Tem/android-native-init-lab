#include <limits.h>
#include <stdlib.h>
#include <sys/sysmacros.h>

#define SE0_NODE "/sys/firmware/devicetree/base/soc@0/geniqup@9c0000/i2c@980000"
#define ADAPTER_LINK "/sys/class/i2c-dev/i2c-0/device/of_node"
struct se0_snapshot {
    unsigned ms, wrapper, driver, path, error;
};
static struct se0_snapshot early;

static void check_sample_time(void)
{
    if (now_ms()-started >= 120000) park("SAMPLE_DEADLINE",0);
}

static unsigned kernel_word(const char *name)
{
    char text[16], *end;
    check_sample_time();
    int fd = open(name, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return UINT_MAX;
    check_sample_time();
    ssize_t count = read(fd, text, sizeof(text)-1);
    close(fd);
    if (count < 2 || count >= (ssize_t)sizeof(text)-1) return UINT_MAX;
    text[count] = 0;
    errno = 0;
    unsigned long value = strtoul(text, &end, 10);
    if (errno || value >= UINT_MAX || end != text+count-1 || *end != '\n') return UINT_MAX;
    return (unsigned)value;
}

static void snapshot(struct se0_snapshot *s)
{
    char target[PATH_MAX];
    struct stat before, held;
    s->ms = (unsigned)(now_ms()-started);
    s->wrapper = kernel_word("/sys/module/qcom_geni_se/parameters/se0_state");
    s->driver = kernel_word("/sys/module/i2c_qcom_geni/parameters/se0_state");
    s->path = s->error = 0;
    if ((s->driver >> 24) != 12 || (s->driver & 65535) != 0) return;
    if (!realpath(ADAPTER_LINK,target)) { s->path=1; s->error=errno; return; }
    if (strcmp(target,SE0_NODE)) { s->path=2; return; }
    if (lstat("/dev/i2c-0",&before)) { s->path=3; s->error=errno; return; }
    if (!S_ISCHR(before.st_mode) || before.st_rdev!=makedev(89,0)) { s->path=4; return; }
    check_sample_time();
    int fd=open("/dev/i2c-0", O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    if (fd<0) { s->path=5; s->error=errno; return; }
    if (fstat(fd,&held)) { s->path=6; s->error=errno; }
    else if (!S_ISCHR(held.st_mode) || held.st_rdev!=before.st_rdev ||
             held.st_dev!=before.st_dev || held.st_ino!=before.st_ino) s->path=7;
    else s->path=8;
    close(fd);
}

static void observe_tick(void)
{
    if (!early.ms && now_ms()-started >= 5000) snapshot(&early);
}
