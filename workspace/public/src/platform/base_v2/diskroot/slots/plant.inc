/* SPDX-License-Identifier: GPL-2.0-only
 * The only S3 writer. Inputs are the sealed inventory and immutable RAM.
 * The first two arguments of problem() are a check name and observed value.
 */
#include <linux/openat2.h>
#include <sys/mman.h>
#include <dirent.h>
#include <sys/xattr.h>
#define NITEMS 9191U
#define CONTENT 198993404U
#define STAGING ".s22-stage"
#define PUBLISHED ".diskroot"
struct item {
    uint64_t stamp;
    uint32_t type,uid,gid,mode,size,offset;
    unsigned char sha[32];
    char name[112],target[112];
};
_Static_assert(sizeof(struct item)==288,"inventory ABI");
static const struct item *inventory;
static unsigned char *source_data;
static unsigned item_number;

static int slot_file(int dir,const char *name,int flags)
{
    struct open_how how={.flags=flags|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK,
        .mode=(flags&O_CREAT)?0600:0,.resolve=RESOLVE_BENEATH|RESOLVE_NO_SYMLINKS|RESOLVE_NO_XDEV};
    return syscall(SYS_openat2,dir,name,&how,sizeof how);
}

static int vacant(int dir,const char *name)
{
    struct stat st;
    if (!fstatat(dir,name,&st,AT_SYMLINK_NOFOLLOW)) return problem("exists",1,0);
    return errno==ENOENT ? 0 : problem("lookup",errno,ENOENT);
}

static int copy_one(int root,const struct item *e)
{
    if (e->type=='5') {
        if (strcmp(e->name,".") && mkdirat(root,e->name,0700)) return problem("mkdir",errno,0);
        return 0;
    }
    if (e->type=='0') {
        int fd=slot_file(root,e->name,O_WRONLY|O_CREAT|O_EXCL);
        if (fd<0) return problem("create",errno,0);
        ssize_t n=write(fd,source_data+e->offset,e->size);
        if (n!=e->size) problem("write",n<0?-errno:n,e->size);
        if (close(fd)) return problem("close",errno,0);
        if (n!=e->size) return EIO;
    } else if (e->type=='2') {
        if (symlinkat(e->target,root,e->name)) return problem("symlink",errno,0);
    } else if (e->type=='1') {
        if (linkat(root,e->target,root,e->name,0)) return problem("link",errno,0);
        return 0;
    } else return problem("type",e->type,0);
    return 0;
}

static int set_meta(int root,const struct item *e)
{
    struct timespec times[2]={{0,UTIME_OMIT},{e->stamp/1000000000,e->stamp%1000000000}};
    if (fchownat(root,e->name,e->uid,e->gid,AT_SYMLINK_NOFOLLOW)) return problem("chown",errno,0);
    if (e->type!='2' && fchmodat(root,e->name,e->mode,0)) return problem("mode",errno,0);
    if (utimensat(root,e->name,times,AT_SYMLINK_NOFOLLOW)) return problem("mtime",errno,0);
    return 0;
}

static int fill_slot(int parent,const char *slot)
{
    if (mkdirat(parent,slot,0700)) return problem("slot_new",errno,0);
    int d=slot_file(parent,slot,O_RDONLY|O_DIRECTORY);
    if (d<0) return problem("slot_fd",errno,0);
    int rc=0;
    for (unsigned i=0;i<NITEMS;i++) {
        item_number=i;
        const struct item *e=&inventory[i];
        if (!(i%64) && !active()) {rc=problem("health",0,1);break;}
        if ((rc=copy_one(d,e))) break;
        if (e->type!='5' && e->type!='1' && (rc=set_meta(d,e))) break;
    }
    for (unsigned i=NITEMS;!rc && i--;) {
        item_number=i;
        if (inventory[i].type=='5') rc=set_meta(d,&inventory[i]);
    }
    if (!rc && (syncfs(d) || fsync(d) || fsync(parent))) rc=problem("slot_sync",errno,0);
    if (close(d)) rc=problem("slot_close",errno,0);
    return rc;
}

static int plant(int root)
{
    if (vacant(root,PUBLISHED) || vacant(root,STAGING)) return EEXIST;
    if (mkdirat(root,STAGING,0700)) return problem("stage_new",errno,0);
    int p=slot_file(root,STAGING,O_RDONLY|O_DIRECTORY);
    if (p<0) return problem("stage_fd",errno,0);
    int rc=0;
    progress_mark("A");
    if (!(rc=fill_slot(p,"A"))) {
        progress_mark("B");
        rc=fill_slot(p,"B");
    }
    if (!rc && !active()) rc=problem("publish_health",0,1);
    if (!rc) {
        progress_mark("publish");
        if (renameat2(root,STAGING,root,PUBLISHED,RENAME_NOREPLACE))
            rc=problem("rename",errno,0);
        else if (fsync(root) || syncfs(root)) rc=problem("publish_sync",errno,0);
    }
    if (close(p)) rc=problem("parent_close",errno,0);
    return rc;
}
