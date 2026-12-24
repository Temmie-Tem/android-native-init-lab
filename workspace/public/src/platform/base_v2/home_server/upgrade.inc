/* Stopped C, validated live selector and operators, RAM worker only.
 * Never chmod by pathname or publish an operator-edited private file.
 * Validate both inodes before changing either. Reapplying 0644 is a no-op. */
struct s7_config_file {
    const char *name,*source,*label;
    int fd,change;
};

static int s7_match(int fd,const char *source,const struct stat *st)
{
    unsigned char a[4096],b[4096];
    if (st->st_size<=0 || st->st_size>(off_t)sizeof a) return 0;
    int in=open(source,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if (in<0) return 0;
    struct stat ref;
    int ok=!fstat(in,&ref) && S_ISREG(ref.st_mode) && ref.st_size==st->st_size &&
        pread(fd,a,st->st_size,0)==st->st_size && read(in,b,sizeof b)==st->st_size &&
        !memcmp(a,b,st->st_size);
    return !close(in) && ok;
}
static int s7_config_check(int c,struct s7_config_file *file)
{
    int fd=file->fd=slot_file(c,file->name,O_RDONLY|O_NOCTTY);
    struct stat st;
    if (fd<0 || fstat(fd,&st)) return problem(file->label,-errno,0);
    if (!S_ISREG(st.st_mode)) return problem(file->label,st.st_mode&S_IFMT,S_IFREG);
    mode_t mode=st.st_mode&07777;
    if ((mode&0444)==0444) return 0;
    if (mode!=0400) return problem(file->label,mode,0400);
    if (st.st_nlink!=1) return problem(file->label,st.st_nlink,1);
    if (st.st_uid || st.st_gid) return problem(file->label,st.st_uid?st.st_uid:st.st_gid,0);
    ssize_t acl=fgetxattr(fd,"system.posix_acl_access",NULL,0);
    if (acl>=0 || (errno!=ENODATA && errno!=EOPNOTSUPP))
        return problem(file->label,acl<0?-errno:acl,-ENODATA);
    if (!s7_match(fd,file->source,&st)) return problem(file->label,0,1);
    file->change=1;
    return 0;
}
#include "defaults.inc"
static int s7_upgrade(int parent)
{
    struct s7_config_file files[]={
        {"etc/resolv.conf","/s7/resolv","resolver_mode",-1,0},
        {"etc/apt/preferences.d/90-no-boot","/s7/pins","pins_mode",-1,0},
    };
    int c=slot_file(parent,"C",O_RDONLY|O_DIRECTORY);
    if (c<0) return problem("config_root",-errno,0);
    int rc=0;
    for (unsigned i=0;i<2 && !rc;i++) rc=s7_config_check(c,&files[i]);
    for (unsigned i=0;i<2;i++) {
        struct s7_config_file *f=&files[i];
        if (!rc && f->change) {
            struct stat st;
            if (!s7_admit()) rc=problem("config_live",0,1);
            else if (fchmod(f->fd,0644) || fsync(f->fd) || fstat(f->fd,&st))
                rc=problem(f->label,-errno,0);
            else if ((st.st_mode&07777)!=0644) rc=problem(f->label,st.st_mode&07777,0644);
            else acm_note(f->label,0644);
        }
        if (f->fd>=0 && close(f->fd) && !rc) rc=problem(f->label,-errno,0);
    }
    if (!rc) rc=s7_default(c,"etc","localtime",1);
    if (!rc) rc=s7_default(c,"usr/local/bin","apt",0);
    if (!rc) rc=s7_default(c,"usr/local/bin","apt-get",0);
    if (close(c) && !rc) rc=problem("config_root",-errno,0);
    return rc;
}
