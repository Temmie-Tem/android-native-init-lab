/* Only upgrade exact unmodified defaults, in stopped C. Never traverse
 * localtime, execute a disk wrapper here, or change a hard-linked inode. */
static int s7_default(int c,const char *path,const char *name,int zone)
{
    static const char previous[]="#!/bin/sh\n/usr/local/sbin/s7-apt-open || exit 100\n"
                                 "exec \"/usr/bin/${0##*/}\" \"$@\"\n";
    static const char utc[]="/usr/share/zoneinfo/Etc/UTC";
    char link[96],old[sizeof previous],tmp[40];
    int d=slot_file(c,path,O_RDONLY|O_DIRECTORY);
    if (d<0) return problem(name,-errno,0);
    struct stat st;
    int rc=0,match=0;
    if (fstat(d,&st)) rc=problem(name,-errno,0);
    else if (st.st_uid || st.st_gid) rc=problem(name,st.st_uid?st.st_uid:st.st_gid,0);
    else if (st.st_mode&0022) rc=problem(name,st.st_mode&0022,0);
    else if (fstatat(d,name,&st,AT_SYMLINK_NOFOLLOW)) {
        if (errno!=ENOENT) rc=problem(name,-errno,0);
    } else if (st.st_uid || st.st_gid || st.st_nlink!=1) {
        /* Preserve custom state. */
    } else if (zone && S_ISLNK(st.st_mode)) {
        ssize_t n=readlinkat(d,name,link,sizeof link);
        if (n<0) rc=problem(name,-errno,0);
        else match=n==sizeof utc-1 && !memcmp(link,utc,n);
    } else if (!zone && st.st_mode==(S_IFREG|0555) && st.st_size==sizeof previous-1) {
        int fd=slot_file(d,name,O_RDONLY);
        if (fd<0) rc=problem(name,-errno,0);
        else {
            ssize_t n=read(fd,old,sizeof old);
            if (n!=sizeof previous-1) rc=problem(name,n,sizeof previous-1);
            else match=!memcmp(old,previous,n);
            if (close(fd)) rc=problem(name,-errno,0);
        }
    }
    if (!rc && match) {
        if (!s7_admit() || s7_random(tmp)) rc=problem("defaults_admit",0,1);
        else if (zone) {
            if (symlinkat("/usr/share/zoneinfo/Asia/Seoul",d,tmp)) rc=problem(name,-errno,0);
        } else {
            int fd=slot_file(d,tmp,O_WRONLY|O_CREAT|O_EXCL);
            if (fd<0) rc=problem(name,-errno,0);
            else {
                ssize_t n=write(fd,next_cli,sizeof next_cli-1);
                if (n!=sizeof next_cli-1) rc=problem(name,n,sizeof next_cli-1);
                else if (fchmod(fd,0555) || fsync(fd)) rc=problem(name,-errno,0);
                if (close(fd)) rc=problem(name,-errno,0);
            }
        }
        if (!rc && !s7_admit()) rc=problem("defaults_publish",0,1);
        if (!rc && (renameat(d,tmp,d,name) || fsync(d))) rc=problem(name,-errno,0);
        if (!rc) acm_note(name,1);
    }
    if (close(d) && !rc) rc=problem(name,-errno,0);
    return rc;
}
