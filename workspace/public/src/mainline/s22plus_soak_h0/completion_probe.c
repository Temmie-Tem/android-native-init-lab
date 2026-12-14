/* Diskless QEMU PID 1. The real owner loop runs in a child. No real reset. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <linux/reboot.h>
#include <limits.h>
#include <sys/prctl.h>
#include <time.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <sys/timerfd.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>

#define ROOT "/sys/module/pc_service_power/"
#define SNAP ROOT "parameters/snapshot"
#define STAMP ROOT "completed_ms"
#define STATE ROOT "fixture_state"
static int logfd;
static int ready = 1;
static uint64_t bias = 180000;
static uint64_t now_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_BOOTTIME, &t)) return UINT64_MAX;
    return bias + (uint64_t)t.tv_sec*1000 + (uint64_t)t.tv_nsec/1000000;
}
static int recovery_platform_ready(void) { return ready; }
static void intercepted(int number, unsigned a, unsigned b, unsigned cmd, const char *arg)
{
    _exit(number == SYS_reboot && a == LINUX_REBOOT_MAGIC1 && b == LINUX_REBOOT_MAGIC2 &&
          cmd == LINUX_REBOOT_CMD_RESTART2 && arg && !strcmp(arg,"download") ? 93 : 94);
}
#define syscall intercepted
#include "fixture_owner.inc"
#undef syscall

static void fail(int line)
{
    dprintf(logfd,"N9 failure line=%d errno=%d\nN9 end\n",line,errno);
    for (;;) pause();
}
#define REQUIRE(x) do { if (!(x)) fail(__LINE__); } while (0)
static int fetch(const char *path, char buf[32])
{
    int f = open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if (f < 0) return -errno;
    int n = read(f,buf,31);
    int error = errno;
    close(f);
    if (n < 0) return -error;
    buf[n] = 0;
    return n;
}
static uint64_t value(const char *path)
{
    char s[32], *end;
    REQUIRE(fetch(path,s)>0);
    uint64_t v = strtoull(s,&end,10);
    REQUIRE(end != s && !strcmp(end,"\n"));
    return v;
}
static pid_t start(void)
{
    int p[2];
    REQUIRE(!pipe(p));
    pid_t child = fork();
    REQUIRE(child >= 0);
    if (!child) {
        close(p[0]);
        return_owner(p[1]);
        _exit(101);
    }
    close(p[1]);
    char c;
    REQUIRE(read(p[0],&c,1) == 1 && c == 'Y');
    close(p[0]);
    return child;
}
static void result(pid_t child, int code)
{
    int status;
    REQUIRE(waitpid(child,&status,0) == child);
    REQUIRE(WIFEXITED(status) && WEXITSTATUS(status) == code);
    REQUIRE(!unlink(RETURN_SOCKET));
}
static void send_phase(char command)
{
    struct sockaddr_un addr = { .sun_family=AF_UNIX, .sun_path=RETURN_SOCKET };
    int fd = socket(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC,0);
    REQUIRE(fd >= 0 && sendto(fd,&command,1,0,(struct sockaddr *)&addr,sizeof(addr)) == 1);
    close(fd);
}
int main(void)
{
    if (getpid()!=1 || (logfd=open("/fixture-console",O_WRONLY|O_NOFOLLOW))<0) return 1;
    REQUIRE(!mount("sysfs","/sys","sysfs",0,NULL));
    int witness=-1;
    REQUIRE(!sample_current(&witness,-1));
    if (witness>=0) close(witness);
    witness=-1;
    result(start(),93);
    ready = 0;
    result(start(),73);
    ready = 1;
    bias = M4_LAST_RESET_MS;
    result(start(),73);
    bias = 180000;
    int module = open("/fixture.ko",O_RDONLY|O_NOFOLLOW);
    REQUIRE(module >= 0 && !syscall(SYS_finit_module,module,"",0));
    close(module);
    REQUIRE(!value(STAMP) && !sample_current(&witness,-1));
    result(start(),93);
    dprintf(logfd,"N9 missing zero platform cutoff ok\n");

    char data[32];
    REQUIRE(fetch(SNAP,data)==3 && !strcmp(data,"ok\n"));
    uint64_t first = value(STAMP);
    REQUIRE(first>=bias && sample_current(&witness,-1) && value(STATE)==1);
    pid_t normal = start();
    send_phase('B');
    usleep(100000);
    REQUIRE(!waitpid(normal,NULL,WNOHANG));
    send_phase('D');
    result(normal,93);
    dprintf(logfd,"N9 fresh phase ok\n");

    pid_t sensor = fork();
    REQUIRE(sensor>=0);
    if (!sensor) _exit(fetch(SNAP,data)==-EIO ? 0 : 1);
    while (value(STATE)==1 && now_ms()-first<3000) usleep(10000);
    REQUIRE(value(STATE)==2 && value(STAMP)==first && sample_current(&witness,-1));
    pid_t guardian = start();
    send_phase('B');
    dprintf(logfd,"N9 blocked start\n");
    unsigned checks = 0;
    uint64_t worst = 0;
    while (now_ms()-first<89000) {
        uint64_t t = now_ms();
        REQUIRE(value(STATE)==2 && value(STAMP)==first && sample_current(&witness,-1));
        uint64_t span = now_ms()-t;
        if (span>worst) worst=span;
        REQUIRE(!waitpid(guardian,NULL,WNOHANG));
        ++checks;
        usleep(500000);
    }
    result(guardian,93);
    uint64_t elapsed = now_ms()-first;
    REQUIRE(elapsed>=90000 && elapsed<92000 && value(STATE)==2 && checks>=150);
    REQUIRE(!waitpid(sensor,NULL,WNOHANG) && value(STAMP)==first && !sample_current(&witness,-1));
    dprintf(logfd,"N9 stale age_ms=%" PRIu64 " polls=%u max_ms=%" PRIu64 "\n",elapsed,checks,worst);
    int status;
    REQUIRE(waitpid(sensor,&status,0)==sensor && WIFEXITED(status) && !WEXITSTATUS(status));
    REQUIRE(value(STATE)==3 && value(STAMP)==first && !sample_current(&witness,-1));
    close(witness);
    REQUIRE(fetch(SNAP,data)==6 && !strcmp(data,"delay\n") && value(STATE)==4);
    uint64_t started=now_ms();
    result(start(),93);
    uint64_t waited=now_ms()-started;
    REQUIRE(waited>=990 && waited<2000 && value(STATE)==5);
    dprintf(logfd,"N9 observer blocked return_ms=%" PRIu64 "\n",waited);
    while(value(STATE)==5 && now_ms()-started<7000) usleep(20000);
    REQUIRE(value(STATE)==6 && value(STAMP)==first);
    dprintf(logfd,"N9 error unchanged\nN9 end\n");
    for (;;) pause();
}
