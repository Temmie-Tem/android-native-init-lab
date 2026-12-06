/* The installed SSH PAM stack uses its original pam_loginuid module. Only
 * that callback can open its own real audit record for writing. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <linux/mount.h>
#include <linux/magic.h>
#include <sys/vfs.h>
#include <stdio.h>
#include <sched.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <unistd.h>

typedef struct pam_handle pam_handle_t;
extern int pam_get_item(const pam_handle_t *, int, const void **);
typedef int (*session_fn)(pam_handle_t *,int,int,const char **);
enum { PAM_SERVICE=1, PAM_USER=2, PAM_SESSION_ERR=14 };
static const char module[]="/usr/lib/aarch64-linux-gnu/security/pam_loginuid.so";
static const char audit_file[]="/proc/self/loginuid";

static int permitted(pam_handle_t *p) {
    const void *service=NULL,*user=NULL;
    struct stat exe,expected;
    return getuid()==0 && geteuid()==0 && getpid()!=1 &&
        pam_get_item(p,PAM_SERVICE,&service)==0 && service && !strcmp(service,"sshd") &&
        pam_get_item(p,PAM_USER,&user)==0 && user && !strcmp(user,"lab") &&
        !stat("/proc/self/exe",&exe) && !stat("/usr/lib/openssh/sshd-session",&expected) &&
        exe.st_dev==expected.st_dev && exe.st_ino==expected.st_ino;
}

static int readonly_proc(void) {
    struct statvfs v;
    return !statvfs("/proc",&v) && (v.f_flag&ST_RDONLY);
}

/* This proc mount is detached throughout. Move only the real current
 * task's loginuid inode into this private namespace and close all mount FDs
 * before the stock module executes. */
static int attach_audit_file(void) {
    struct stat prior,now;
    struct statfs fs_type;
    char pid[32],actual[32];
    int len=snprintf(pid,sizeof(pid),"%ld",(long)getpid());
    int fs=-1,tree=-1,leaf=-1,ok=0;
    if(len<=0 || len>=(int)sizeof(pid) || stat("/proc/self/ns/pid",&prior))goto done;
    fs=syscall(SYS_fsopen,"proc",FSOPEN_CLOEXEC);
    if(fs<0 || syscall(SYS_fsconfig,fs,FSCONFIG_SET_STRING,"subset","pid",0) ||
       syscall(SYS_fsconfig,fs,FSCONFIG_CMD_CREATE,NULL,NULL,0))goto done;
    tree=syscall(SYS_fsmount,fs,FSMOUNT_CLOEXEC,MOUNT_ATTR_NOSUID|MOUNT_ATTR_NODEV|MOUNT_ATTR_NOEXEC);
    if(tree<0 || fstatfs(tree,&fs_type) || fs_type.f_type!=PROC_SUPER_MAGIC ||
       readlinkat(tree,"self",actual,sizeof(actual))!=len || memcmp(actual,pid,len) ||
       fstatat(tree,"self/ns/pid",&now,0) || now.st_dev!=prior.st_dev || now.st_ino!=prior.st_ino)goto done;
    leaf=syscall(SYS_open_tree,tree,"self/loginuid",OPEN_TREE_CLONE|OPEN_TREE_CLOEXEC);
    if(leaf<0 || fstat(leaf,&now) || !S_ISREG(now.st_mode) ||
       syscall(SYS_move_mount,leaf,"",AT_FDCWD,audit_file,MOVE_MOUNT_F_EMPTY_PATH))goto done;
    ok=1;
done:
    if(leaf>=0)close(leaf);
    if(tree>=0)close(tree);
    if(fs>=0)close(fs);
    return ok;
}

int pam_sm_open_session(pam_handle_t *p,int flags,int argc,const char **argv) {
    if(argc || !permitted(p) || !readonly_proc())return PAM_SESSION_ERR;
    void *handle=dlopen(module,RTLD_NOW|RTLD_LOCAL);
    if(!handle)return PAM_SESSION_ERR;
    session_fn stock=(session_fn)dlsym(handle,"pam_sm_open_session");
    int original=open("/proc/self/ns/mnt",O_RDONLY|O_CLOEXEC);
    int rc=PAM_SESSION_ERR;
    if(stock && original>=0 && !unshare(CLONE_NEWNS)) {
        if(!mount(NULL,"/",NULL,MS_PRIVATE|MS_REC,NULL) && attach_audit_file())
            rc=(stock(p,flags,argc,argv)==0)?0:PAM_SESSION_ERR;
        struct stat saved,restored;
        if(setns(original,CLONE_NEWNS) || fstat(original,&saved) || stat("/proc/self/ns/mnt",&restored) ||
           saved.st_dev!=restored.st_dev || saved.st_ino!=restored.st_ino)_exit(125);
        char uid[16]={0};
        int fd=open(audit_file,O_RDONLY|O_CLOEXEC);
        struct statvfs leaf;
        if(fd<0 || fstatvfs(fd,&leaf) || !(leaf.f_flag&ST_RDONLY) || read(fd,uid,sizeof(uid))!=4 || memcmp(uid,"1000",4) || !readonly_proc())rc=PAM_SESSION_ERR;
        if(fd>=0)close(fd);
    }
    if(original>=0)close(original);
    dlclose(handle);
    return rc;
}

int pam_sm_close_session(pam_handle_t *p,int flags,int argc,const char **argv) {
    void *handle=dlopen(module,RTLD_NOW|RTLD_LOCAL);
    if(!handle)return PAM_SESSION_ERR;
    session_fn stock=(session_fn)dlsym(handle,"pam_sm_close_session");
    int rc=stock?stock(p,flags,argc,argv):PAM_SESSION_ERR;
    dlclose(handle);
    return rc;
}
