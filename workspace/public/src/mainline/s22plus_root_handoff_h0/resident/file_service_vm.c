/* ARM64 virt-only M4 service fixture. Its disk is a host-created disposable copy. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <linux/fs.h>
#include <poll.h>
#include <stdio.h>
#include <stdint.h>
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "../../../native-init/s22plus_fyg8_max77705_result_parser.inc.c"
#pragma GCC diagnostic pop
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

#define STATE "/run/phase"
#define TOOL "/run/m4"
#define NAME ".s22-service-state-v1"

static void require(int ok, const char *where)
{
    if (ok) return;
    dprintf(2, "M4 FAIL %s errno=%d\n", where, errno);
    _exit(120);
}

static void transfer(int fd, void *p, size_t size, int writing)
{
    char *cursor = p;
    while (size) {
        ssize_t n = writing ? write(fd, cursor, size) : read(fd, cursor, size);
        require(n > 0, "bounded transfer");
        cursor += n;
        size -= n;
    }
}

#ifndef M4_TLS_VM
/* VM serial only. Use one deadline for the entire frame, including its newline. */
static int64_t monotonic_ms(void)
{
    struct timespec now;
    require(!clock_gettime(CLOCK_MONOTONIC, &now), "clock");
    return (int64_t)now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

static int read_frame(int fd, char *line, size_t capacity, int timeout_ms)
{
    int64_t end = monotonic_ms() + timeout_ms;
    size_t used = 0;
    while (used + 1 < capacity) {
        int64_t remaining = end - monotonic_ms();
        if (remaining <= 0) return 0;
        struct pollfd ready = {.fd = fd, .events = POLLIN};
        int rc = poll(&ready, 1, (int)remaining);
        if (rc < 0 && errno == EINTR) continue;
        if (rc != 1 || !(ready.revents & POLLIN)) return 0;
        char c;
        ssize_t n = read(fd, &c, 1);
        if (n < 0 && errno == EINTR) continue;
        if (n != 1 || monotonic_ms() >= end || (c != '\n' && (c < ' ' || c > '~'))) return 0;
        line[used++] = c;
        if (c == '\n') {
            line[used] = 0;
            return 1;
        }
    }
    return 0;
}

static void refuse_control(const char *reason)
{
    dprintf(1, "M4 REFUSED %s\n", reason);
    reboot(RB_POWER_OFF);
    require(0, "refusal power");
}

#endif
static void digest_of(const unsigned char *block, size_t size, char hex[65])
{
    struct s22plus_max77705_runtime_sha256 ctx;
    unsigned char digest[32];
    s22plus_max77705_runtime_sha256_init(&ctx);
    s22plus_max77705_runtime_sha256_update(&ctx, block, size);
    s22plus_max77705_runtime_sha256_final(&ctx, digest);
    for (unsigned i = 0; i < sizeof(digest); i++) snprintf(hex + 2*i, 3, "%02x", digest[i]);
}

struct state {
    char phase, value[106];
#ifdef M4_TLS_VM
    pid_t tls_pid;
    uint64_t until;
    unsigned char identity[32];
#endif
};
#ifdef M4_TLS_VM
#include "m4_auth_vm.h"
#endif
static struct state load_state(void)
{
    struct state s;
    int fd = open(STATE, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    require(fd >= 0, "phase open");
    transfer(fd, &s, sizeof(s), 0);
    require(!close(fd) && (s.phase == 'W' || s.phase == 'R') && memchr(s.value, 0, sizeof(s.value)), "phase state");
    return s;
}

static void service(void)
{
    struct state s = load_state();
    struct stat init, pid1, root, file;
    require(getppid() == 1 && !stat("/proc/1/exe", &pid1) && !stat("/usr/sbin/init", &init) &&
            !stat("/", &root) && pid1.st_ino == init.st_ino && pid1.st_dev == root.st_dev &&
            pid1.st_dev == init.st_dev, "installed init parent");
    /* Only the fixed service gets the directory fd; the installed root stays read-only. */
    struct statvfs root_view, state_view;
    struct stat parent, opened;
    int dir = open(s.phase == 'W' ? "/run/private/home" : "/home/lab", O_DIRECTORY | O_NOFOLLOW | O_RDONLY);
    require(dir >= 0 && !stat("/home/lab", &parent) && !fstat(dir, &opened) &&
            parent.st_dev == root.st_dev && opened.st_dev == parent.st_dev && opened.st_ino == parent.st_ino &&
            !statvfs("/", &root_view) && (root_view.f_flag & ST_RDONLY) && !fstatvfs(dir, &state_view) &&
            !!(state_view.f_flag & ST_RDONLY) == (s.phase == 'R'), "protected root and service directory");
#ifdef M4_TLS_VM
    int evidence=open("/run/service-result",O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0400);
    require(evidence>=0,"fresh RAM service receipt");
#endif
    require(!setgroups(0, NULL) && !setgid(1000) && !setuid(1000) &&
            !prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0), "unprivileged service");
    size_t n = strlen(s.value);
    if (s.phase == 'W') {
        int fd = openat(dir, NAME, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600);
        require(fd >= 0, "exclusive service create");
        transfer(fd, s.value, n, 1);
        require(!fsync(fd) && !close(fd) && !fsync(dir), "service sync");
    }
    int fd = openat(dir, NAME, O_RDONLY | O_NOFOLLOW);
    require(fd >= 0 && !fstat(fd, &file) && file.st_dev == root.st_dev && S_ISREG(file.st_mode) &&
            (file.st_mode & 07777) == 0600 && file.st_uid == 1000 && file.st_gid == 1000 &&
            file.st_nlink == 1 && (off_t)n == file.st_size, "service file identity");
    char actual[sizeof(s.value)];
    transfer(fd, actual, n, 0);
    require(!memcmp(actual, s.value, n), "service payload");
#ifdef M4_TLS_VM
    struct service_result proof = {.pid=getpid()};
    raw_digest(actual,n,proof.digest);transfer(evidence,&proof,sizeof(proof),1);close(evidence);
#endif
    dprintf(1, "M4 SERVICE %c %s %lu\n", s.phase, s.value, (unsigned long)init.st_ino);
}

static void request_shutdown(void)
{
    int installed = open("/usr/sbin/init", O_RDONLY | O_CLOEXEC);
    require(installed >= 0 && !mount(TOOL, "/usr/sbin/init", NULL, MS_BIND, NULL), "shutdown bind");
    char *const args[] = {"telinit", "u", NULL};
    execveat(installed, "", args, environ, AT_EMPTY_PATH);
    require(0, "telinit");
}

static void shutdown_actor(void)
{
    struct state s = load_state();
    /* SysV has started its final wait entry and re-executed us as PID 1. */
#ifdef M4_TLS_VM
    struct service_result proof;
    int proof_fd=open("/run/service-result",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    struct stat proof_stat;
    require(proof_fd>=0 && !fstat(proof_fd,&proof_stat) && proof_stat.st_size==sizeof(proof),"service proof size");
    transfer(proof_fd,&proof,sizeof(proof),0);close(proof_fd);
    require(proof.pid>1 && kill(proof.pid,0)<0 && errno==ESRCH,"SysV reaped service");
    int control=local_socket("/run/m4-control/finish",0);
#else
    while (waitpid(-1, NULL, 0) > 0 || errno == EINTR) {}
    require(errno == ECHILD,"children reaped");
#endif
    require(!chdir("/run") && !syscall(SYS_pivot_root, ".", "old") && !chdir("/"), "RAM pivot");
    require(!mkdir("/sys",0700) && !mkdir("/dev",0700) &&
            !mount("/old/sys","/sys",NULL,MS_MOVE,NULL) && !mount("/old/dev","/dev",NULL,MS_MOVE,NULL),
            "move instrumentation to RAM");
    int stats = open("/sys/class/block/vda/stat", O_RDONLY | O_CLOEXEC);
    require(stats >= 0, "disk counters");
#ifdef M4_TLS_VM
    require(!umount("/m4-control"),"release RAM peer directory");
#endif
    if (s.phase == 'W') require(!umount("/private/home"), "service bind release");
    const char *mounts[] = {"/old/usr/sbin/init", "/old/etc", "/old/var/log", "/old/proc", "/old"};
    for (size_t i = 0; i < sizeof(mounts)/sizeof(*mounts); i++)
        require(!umount(mounts[i]), mounts[i]);
    int disk = open("/dev/vda", O_RDONLY | O_EXCL | O_CLOEXEC);
    unsigned char block[4096];
    char digest[65];
    int ro = 1;
    require(disk >= 0 && !ioctl(disk, BLKROSET, &ro), "released exclusive disk");
#ifdef M4_TLS_VM
    uint64_t released=boot_ms();
#endif
    transfer(disk, block, sizeof(block), 0);
    require(!close(disk), "release disk");
    digest_of(block, sizeof(block), digest);
    char line[512] = {0};
    require(read(stats, line, sizeof(line)-1) > 0 && !close(stats), "closed counters");
    unsigned long long writes, sectors;
    require(sscanf(line, "%*s%*s%*s%*s%llu%*s%llu", &writes, &sectors) == 2, "stat parse");
    dprintf(1, "M4 CLOSED %c %llu %llu %s\n", s.phase, writes, sectors, digest);
    require(s.phase == 'W' || (!writes && !sectors), "read-only writes");
#ifdef M4_TLS_VM
    require(block[1082]==1 && block[1083]==0 && !(block[1120]&4) && !(sectors%8),"clean released filesystem");
    auth_finish(control,&s,&proof,block,released,writes,sectors/8);
#else
    if (s.phase == 'W') {
        int tty = open("/dev/ttyAMA0", O_RDONLY | O_NOCTTY | O_CLOEXEC);
        char ack[192], expected[192];
        require(tty >= 0, "ACK serial");
        int n = snprintf(expected, sizeof(expected), "NEXT %s %s\n", s.value, digest);
        require(n > 0 && (size_t)n < sizeof(expected), "ACK length");
        if (!read_frame(tty, ack, sizeof(ack), 5000) || strcmp(ack, expected))
            refuse_control("no-complete-reboot-ack");
        require(!close(tty), "ACK close");
    }
#endif
    reboot(s.phase == 'W' ? RB_AUTOBOOT : RB_POWER_OFF);
    require(0, "VM power");
}

static void bootstrap(void)
{
    require(!mount("devtmpfs","/dev","devtmpfs",0,NULL) && !mount("proc","/proc","proc",0,NULL) &&
            !mount("sysfs","/sys","sysfs",0,NULL), "early mounts");
    int tty = open("/dev/ttyAMA0", O_RDWR | O_CLOEXEC);
    require(tty >= 0, "serial");
    for (int i = 0; i < 3; i++) require(dup2(tty,i) == i, "serial fd");
    struct termios t;
    require(!tcgetattr(0,&t), "termios");
    cfmakeraw(&t);
    require(!tcsetattr(0,TCSANOW,&t), "raw console");
    int mod = open("/disk.ko", O_RDONLY | O_CLOEXEC);
    require(mod >= 0 && !syscall(SYS_finit_module,mod,"",0) && !close(mod), "virtio module");
    for (int i = 0; access("/dev/vda",F_OK) && i < 100; i++) usleep(50000);
    int disk = open("/dev/vda", O_RDONLY | O_CLOEXEC);
    int ro = 1;
    unsigned char block[4096];
    require(disk >= 0 && !ioctl(disk, BLKROSET, &ro), "initial read-only");
    transfer(disk, block, sizeof(block), 0);
    require(block[1080] == 0x53 && block[1081] == 0xef && block[1082] == 1 && !block[1083] &&
            !(block[1120] & 4), "clean ext4");
    char boot[37] = {0};
    int bid = open("/proc/sys/kernel/random/boot_id", O_RDONLY | O_CLOEXEC);
    require(bid >= 0, "boot ID"); transfer(bid, boot, 36, 0); close(bid);
    dprintf(1, "M4 HELLO %s ", boot);
    for (int i=1128; i<1144; i++) dprintf(1, "%02x", block[i]);
    dprintf(1,"\n");
    struct state s = {0};
#ifdef M4_TLS_VM
    int control=auth_select(&s,disk,block,boot);
#else
    char input[256], owner[37], expected[65], actual[65];
    if (!read_frame(0, input, sizeof(input), 8000)) refuse_control("no-complete-phase");
    require(sscanf(input,"%c %36s %105s %64s",&s.phase,owner,s.value,expected)==4 &&
            !strcmp(owner,boot) && (s.phase=='R' || s.phase=='W'), "host boot binding");
    digest_of(block, sizeof(block), actual);
    if (strcmp(expected, actual)) {
        int current = -1;
        require(!ioctl(disk, BLKROGET, &current) && current == 1, "refusal read-only");
        dprintf(1, "M4 REFUSED first-block-ro-before-mount\n");
        reboot(RB_POWER_OFF);
        require(0, "refusal power");
    }
#endif
    unsigned long safe = MS_NODEV | MS_NOSUID | MS_NOEXEC | MS_NOATIME | MS_RDONLY;
    require(!mount("/dev/vda","/newroot","ext4",safe,"noload"), "protected admission mount");
    pid_t child = fork();
    require(child >= 0, "tree check fork");
    if (!child) {
        char file_hash[65];
        digest_of((unsigned char *)s.value, strlen(s.value), file_hash);
        if (s.phase == 'W') execl("/admit-before","admit-before",NULL);
        else execl("/admit-after","admit-after",file_hash,NULL);
        _exit(127);
    }
    int status;
    require(waitpid(child, &status, 0) == child && WIFEXITED(status), "tree check status");
    if (WEXITSTATUS(status)) {
        require(!umount("/newroot"), "refused tree release");
        dprintf(1, "M4 REFUSED protected-tree-before-init\n");
        reboot(RB_POWER_OFF);
        require(0, "tree refusal power");
    }
    dprintf(1, "M4 TREE %c\n", s.phase);
    if (s.phase == 'W') require(!umount("/newroot"), "pre-write protected release");
#ifdef M4_TLS_VM
    auth_ready(control,&s,block,disk);
#endif
    ro = s.phase == 'R';
    require(!ioctl(disk,BLKROSET,&ro) && !close(disk), "disk mode");
    if (ro) require(!mount(NULL,"/newroot",NULL,MS_REMOUNT|MS_BIND|MS_NOSUID|MS_NODEV|MS_NOATIME|MS_RDONLY,NULL),
                    "installed read-only view");
    else require(!mount("/dev/vda","/newroot","ext4",MS_NOSUID|MS_NODEV|MS_NOATIME,
                        "errors=remount-ro,nodiscard,noinit_itable"), "installed writable mount");
    const char *dirs[] = {"/newroot/run", "/newroot/etc", "/newroot/var/log"};
    for (size_t i=0;i<sizeof(dirs)/sizeof(*dirs);i++)
        require(!mount("tmpfs",dirs[i],"tmpfs",MS_NOSUID|MS_NODEV,"size=4m,mode=0755"), dirs[i]);
#ifdef M4_TLS_VM
    require(!mkdir("/newroot/run/m4-control",0700) &&
            !mount("/control","/newroot/run/m4-control",NULL,MS_BIND,NULL),"RAM shutdown socket");
#endif
    if (!ro) {
        require(!mkdir("/newroot/run/private",0700) && !mkdir("/newroot/run/private/home",0700) &&
                !mount("/newroot/home/lab","/newroot/run/private/home",NULL,MS_BIND,NULL),
                "private service directory");
        require(!mount(NULL,"/newroot",NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NODEV|MS_NOSUID|MS_NOATIME,NULL),
                "protect installed root");
    }
    require(!mkdir("/newroot/run/old",0700), "pivot target");
    int fd=open("/newroot/run/phase",O_WRONLY|O_CREAT|O_EXCL,0400);
    require(fd>=0,"save phase"); transfer(fd,&s,sizeof(s),1); close(fd);
    int src=open("/init",O_RDONLY), dst=open("/newroot/run/m4",O_WRONLY|O_CREAT|O_EXCL,0555);
    struct stat exe;
    require(src>=0 && dst>=0 && !fstat(src,&exe), "RAM actor open");
    char buf[8192];
    for (off_t left=exe.st_size;left>0;) {
        size_t n=left>(off_t)sizeof(buf)?sizeof(buf):(size_t)left;
        transfer(src,buf,n,0); transfer(dst,buf,n,1); left-=n;
    }
    require(!close(src) && !close(dst), "RAM actor close");
    fd=open("/newroot/etc/inittab",O_WRONLY|O_CREAT|O_EXCL,0444);
    char config[]="id:2:initdefault:\nsv:2:wait:@/run/m4 service\nsd:2:once:@/run/m4 shutdown\n";
    require(fd>=0,"inittab"); transfer(fd,config,sizeof(config)-1,1); close(fd);
    require(!mount("/dev","/newroot/dev",NULL,MS_MOVE,NULL) && !mount("/proc","/newroot/proc",NULL,MS_MOVE,NULL) &&
            !mount("/sys","/newroot/sys",NULL,MS_MOVE,NULL) && !chdir("/newroot") &&
            !mount(".","/",NULL,MS_MOVE,NULL) && !chroot(".") && !chdir("/"), "move installed root");
    execl("/usr/sbin/init","/sbin/init",NULL);
    require(0,"installed init");
}

int main(int argc,char **argv)
{
    if (getpid()==1 && access(STATE,F_OK)) bootstrap();
    int serial = open("/dev/ttyAMA0", O_WRONLY | O_NOCTTY | O_CLOEXEC);
    require(serial >= 0 && dup2(serial,1)==1 && dup2(serial,2)==2, "service serial");
    if (serial>2) close(serial);
    if (getpid()==1) {
        if (strcmp(argv[0],"m4-ram-actor")) execl(TOOL,"m4-ram-actor",NULL);
        require(!strcmp(argv[0],"m4-ram-actor"),"actor reexec");
        shutdown_actor();
    } else if (argc==2 && !strcmp(argv[1],"service")) service();
    else if (argc==2 && !strcmp(argv[1],"shutdown")) request_shutdown();
    else require(0,"entry");
    return 0;
}
