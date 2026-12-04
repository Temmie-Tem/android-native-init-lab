/* Fixed S22+ M4 RAM PID 1 and service helper. Physical effects require the enrolled owner. */
#define _GNU_SOURCE
#define M4_HANDSET 1
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <linux/magic.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>
#include "m4_handset_io.h"
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "../../../native-init/s22plus_fyg8_max77705_result_parser.inc.c"
#pragma GCC diagnostic pop
#define NAME ".s22-service-state-v1"
#define TOOL "/run/m4"
#define SAFE (MS_NODEV|MS_NOSUID|MS_NOEXEC)
#define COUNT(a) (sizeof(a)/sizeof((a)[0]))
struct member { const char *path; unsigned mode,size; const char *sha256; };
#include "installed-elf-seal.h"

struct state {
    char phase,value[106];
    uint64_t until;
    struct m4_handset_session session;
};
struct service_result { pid_t pid; uint8_t digest[32]; };

static _Noreturn void stop(int error)
{
    dprintf(2,"M4 STOP errno=%d\n",error);
    if (getpid()!=1) _exit(1);
    /* The independent RAM owner keeps its original Download deadline. */
    for (;;) pause();
}
static void require(int ok, const char *where)
{
    if (!ok) { dprintf(2,"M4 stage=%s\n",where);stop(errno); }
}
static void transfer(int fd,void *p,size_t size,int writing)
{
    uint8_t *b=p;
    while (size) {
        ssize_t n=writing?write(fd,b,size):read(fd,b,size);
        if (n<0 && errno==EINTR) continue;
        require(n>0,"file transfer");b+=n;size-=n;
    }
}
static void raw_digest(const void *data,size_t n,uint8_t digest[32])
{
    struct s22plus_max77705_runtime_sha256 hash;
    s22plus_max77705_runtime_sha256_init(&hash);
    s22plus_max77705_runtime_sha256_update(&hash,data,n);
    s22plus_max77705_runtime_sha256_final(&hash,digest);
}
static struct state load_state(void)
{
    struct state s;
    int fd=open("/run/phase",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    struct stat st;
    require(fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_size==sizeof(s) &&
            st.st_uid==0 && (st.st_mode&07777)==0400,"state file");
    transfer(fd,&s,sizeof(s),0);close(fd);
    require((s.phase=='W'||s.phase=='R') && s.value[102]==0 && strlen(s.value)==102 &&
            s.session.phase==(s.phase=='W'?'A':'B') && !memcmp(s.session.value,s.value,103),"state identity");
    return s;
}
#include "m4_installed_service.inc"

static int local_socket(const char *path,int listener)
{
    struct sockaddr_un addr={.sun_family=AF_UNIX};
    require(strlen(path)<sizeof(addr.sun_path),"socket path");
    strcpy(addr.sun_path,path);
    int fd=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);
    require(fd>=0,"socket");
    if (listener) require(!bind(fd,(struct sockaddr*)&addr,sizeof(addr)) && !listen(fd,1),"listen");
    else require(!connect(fd,(struct sockaddr*)&addr,sizeof(addr)),"connect");
    return fd;
}
static void child(const char *prog,char *const args[])
{
    pid_t pid=fork();require(pid>=0,"fork checker");
    if (!pid) {
        if (close_range(3,~0U,0)) _exit(126);
        execv(prog,args);_exit(127);
    }
    int status;
    require(waitpid(pid,&status,0)==pid && WIFEXITED(status) && !WEXITSTATUS(status),"checker");
}
static void mount_disk(int fd,int writable)
{
    char path[64];snprintf(path,sizeof(path),"/proc/self/fd/%d",fd);
    unsigned long flags=SAFE|MS_NOATIME|(writable?0:MS_RDONLY);
    require(!mount(path,"/newroot","ext4",flags,writable?"errors=remount-ro,nodiscard,noinit_itable":
                  "noload,nodiscard,errors=remount-ro"),"mount media");
    struct stat disk,root;struct statfs fs;struct statvfs view;
    require(!fstat(fd,&disk) && S_ISBLK(disk.st_mode) && !stat("/newroot",&root) &&
            root.st_dev==disk.st_rdev && !statfs("/newroot",&fs) && fs.f_type==EXT4_SUPER_MAGIC &&
            !statvfs("/newroot",&view) && (view.f_flag&SAFE)==SAFE &&
            !!(view.f_flag&ST_RDONLY)==!writable,"installed mount identity");
}
static void create(const char *path,void *data,size_t size,mode_t mode)
{
    int fd=open(path,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,mode);
    require(fd>=0,"RAM file");transfer(fd,data,size,1);require(!close(fd),"RAM file close");
}
static void tmp(const char *path,unsigned long flags,const char *opts)
{
    require(!mount("tmpfs",path,"tmpfs",flags,opts),"RAM mount");
}
static void dir(const char *path) {require(!mkdir(path,0700),"RAM directory");}
static void bind_view(const char *src,const char *dst,unsigned long flags)
{
    require(!mount(src,dst,NULL,MS_BIND,NULL) &&
            !mount(NULL,dst,NULL,MS_BIND|MS_REMOUNT|flags,NULL),"private bind");
}
static void setup(struct state *s)
{
    tmp("/newroot/run",MS_NODEV|MS_NOSUID,"size=4m,nr_inodes=64,mode=0755");
    dir("/newroot/run/old");dir("/newroot/run/m4-control");dir("/newroot/run/sys");dir("/newroot/run/dev");
    bind_view("/control","/newroot/run/m4-control",MS_RDONLY|SAFE);
    /* Private bind of the writable directory before making / read-only. */
    if (s->phase=='W') {
        dir("/newroot/run/private");dir("/newroot/run/private/home");
        bind_view("/newroot/home/lab","/newroot/run/private/home",SAFE|MS_NOATIME);
        require(!mount(NULL,"/newroot",NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|SAFE|MS_NOATIME,NULL),"read-only installed view");
    }
    char *const views[]={"/handoff/exec_view",NULL};child(views[0],views);
    tmp("/newroot/etc",SAFE,"size=64k,nr_inodes=24,mode=0755");
    char conf[]="id:2:initdefault:\nsv:2:wait:@/run/m4 service\nsd:2:once:@/run/m4 shutdown\n";
    create("/newroot/etc/inittab",conf,sizeof(conf)-1,0444);
    require(!mount(NULL,"/newroot/etc",NULL,MS_REMOUNT|MS_RDONLY|SAFE,NULL),"frozen inittab");
    tmp("/newroot/var/log",SAFE,"size=128k,nr_inodes=32,mode=0755");
    tmp("/newroot/dev",MS_NOSUID|MS_NOEXEC,"size=64k,nr_inodes=16,mode=0755");
    require(!mknod("/newroot/dev/null",S_IFCHR|0666,makedev(1,3)) &&
            !mknod("/newroot/dev/console",S_IFCHR|0600,makedev(5,1)) &&
            !mknod("/newroot/dev/urandom",S_IFCHR|0666,makedev(1,9)) &&
            !mknod("/newroot/dev/zero",S_IFCHR|0666,makedev(1,5)) &&
            !mount(NULL,"/newroot/dev",NULL,MS_REMOUNT|MS_RDONLY|MS_NOSUID|MS_NOEXEC,NULL),"minimal dev");
    /* SysVinit mounts sysfs itself if the installed /sys is empty. Supply
     * the protected view before exec and explicitly release it at shutdown. */
    bind_view("/sys","/newroot/sys",MS_RDONLY|SAFE);
    require(!mount("proc","/newroot/proc","proc",MS_RDONLY|SAFE,NULL),"protected proc");
    create("/newroot/run/m4",NULL,0,0500);
    bind_view("/init","/newroot/run/m4",MS_RDONLY|MS_NODEV|MS_NOSUID);
    s->session.disk=s->session.parent=-1;
    create("/newroot/run/phase",s,sizeof(*s),0400);
}
static void bootstrap(void)
{
    signal(SIGPIPE,SIG_IGN);
    require(!mount("devtmpfs","/dev","devtmpfs",MS_NOSUID|MS_NOEXEC,NULL) &&
            !mount("proc","/proc","proc",SAFE,NULL) && !mount("sysfs","/sys","sysfs",SAFE,NULL),"early mounts");
    int con=open("/dev/console",O_RDWR|O_CLOEXEC);require(con>=0,"console");
    for(int i=0;i<3;i++) require(dup2(con,i)==i,"stdio");
    if(con>2)close(con);
    require(!m4_start_return_owner(),"Download timer");
    int listener=local_socket("/control/finish",1);
    struct state s={0};
    require(!m4_start_media_session(listener,&s.session),"authenticated media");
    close(listener);
    s.phase=s.session.phase=='A'?'W':'R';
    memcpy(s.value,s.session.value,103);
    mount_disk(s.session.disk,0);
    uint8_t hash[32];char hex[65];
    raw_digest(s.value,102,hash);
    for (size_t i=0;i<32;i++) snprintf(hex+2*i,3,"%02x",hash[i]);
    char *const before[]={"/admit-before",NULL},*const after[]={"/admit-after",hex,NULL};
    if (s.phase=='W') {child(before[0],before);require(!umount("/newroot"),"release admission mount");}
    else child(after[0],after);
    require(!m4_await_service_permit(&s.session,&s.until),"service permit");
    close(s.session.parent);
    if (s.phase=='W') mount_disk(s.session.disk,1);
    close(s.session.disk);
    setup(&s);
    require(!unlink("/handoff-part"),"remove private node");
    execl("/handoff/pid1_transition","/handoff/pid1_transition",NULL);stop(errno);
}
static void release_root(void)
{
    int control=local_socket("/run/m4-control/finish",0);
    struct state s=load_state();
    int request=open("/run/shutdown-request",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    pid_t requester;
    require(request>=0,"shutdown requester");
    transfer(request,&requester,sizeof(requester),0);close(request);
    require(requester>1 && requester!=s.session.tls_pid,"requester identity");
    int request_status;
    pid_t waited;
    do { waited=waitpid(requester,&request_status,0); } while(waited<0 && errno==EINTR);
    require((waited==requester && WIFEXITED(request_status) && !WEXITSTATUS(request_status)) ||
            (waited<0 && errno==ECHILD && kill(requester,0)<0 && errno==ESRCH),"shutdown requester released");
    int fd=open("/run/service-result",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    struct stat st;struct service_result proof;uint8_t expected[32];
    require(fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==0 && st.st_size==sizeof(proof),
            "completed service receipt");
    transfer(fd,&proof,sizeof(proof),0);close(fd);
    raw_digest(s.value,strlen(s.value),expected);
    require(!memcmp(expected,proof.digest,32) && proof.pid>1 && kill(proof.pid,0)<0 && errno==ESRCH,"reaped service value");
    require(!chdir("/run") && !syscall(SYS_pivot_root,".","old") && !chdir("/"),"RAM pivot");
    if(s.phase=='W')require(!umount("/private/home"),"release private directory");
    require(!umount("/old/usr/sbin/init"),"release reexec view");
    for(size_t i=COUNT(members);i>0;i--) {
        char path[256];require(snprintf(path,sizeof(path),"/old/%s",members[i-1].path)<(int)sizeof(path) &&
                               !umount(path),"release installed ELF view");
    }
    /* SysVinit may keep /dev/console or /dev/null open across re-exec. Move
     * the minimal tmpfs with those fds so ordinary root release can finish. */
    require(!mount("/old/dev","/dev",NULL,MS_MOVE,NULL),"move RAM dev");
    const char *mounts[]={"/old/sys","/old/proc","/old/var/log","/old/etc","/old"};
    for(size_t i=0;i<COUNT(mounts);i++) require(!umount(mounts[i]),mounts[i]);
    require(!mount("sysfs","/sys","sysfs",SAFE,NULL),"RAM sysfs");
    struct m4_media_closure closure;
    require(!m4_seal_partition(s.session.phase,s.session.expected,&closure),"sealed kernel receipt");
    require(!m4_ack_release(control,&s.session,proof.digest,&closure,s.until),"authenticated end");
    close(control);
    int status;
    require(waitpid(s.session.tls_pid,&status,0)==s.session.tls_pid && WIFEXITED(status) && !WEXITSTATUS(status),"reap peer");
    require(!m4_request_end("/m4-control",s.phase=='W'?'N':'D'),"return owner");
    for (;;) pause();
}
int main(int argc,char **argv)
{
    if(getpid()==1) {
        if (!access("/run/phase", F_OK)) {
            int console=open("/dev/console",O_WRONLY|O_NOCTTY|O_CLOEXEC);
            if (console>=0) { (void)dup2(console,2);if(console>2)close(console); }
        }
        if(access("/run/phase",F_OK)) bootstrap();
        if(strcmp(argv[0],"m4-ram-actor")) execl(TOOL,"m4-ram-actor",NULL);
        require(!strcmp(argv[0],"m4-ram-actor"),"RAM actor reexec");
        release_root();
    } else if(argc==2 && !strcmp(argv[1],"service")) service();
    else if(argc==2 && !strcmp(argv[1],"shutdown")) request_shutdown();
    else return 2;
    return 0;
}
