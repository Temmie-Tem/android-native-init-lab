/* Bind the complete closed slot namespace, not only dpkg status. No atime,
 * ctime, mount flags, cache state or free-space counters enter this seal.
 * No symlinks are followed. Use inode and link count to distinguish aliases.
 */
typedef struct s22plus_max77705_runtime_sha256 slot_sha;
static void absorb(slot_sha *h,const void *p,size_t n)
{
    s22plus_max77705_runtime_sha256_update(h,p,n);
}
static int compare_names(const struct dirent **a,const struct dirent **b)
{
    return strcmp((*a)->d_name,(*b)->d_name);
}

static uint64_t hash_left,hash_until;
static unsigned entries_left;
static int still_time(void)
{
    uint64_t t=now_ms();
    if (life->slot_stop) return problem("walk_stop",1,0);
    if (t>=hash_until) return problem("walk_time",t,hash_until);
    return 0;
}

#include "copy.inc"
static int digest_dir(int dir,slot_sha *h,unsigned depth,int dest,int portable)
{
    if (depth>128) return problem("walk_depth",depth,128);
    if (still_time()) return EIO;
    /* No concurrent users during either scan. Bound the sort allocation
     * before allocating an array proportional to a user directory. */
    int copy=slot_file(dir,".",O_RDONLY|O_DIRECTORY);
    if (copy<0) return problem("scan_open",errno,0);
    DIR *stream=fdopendir(copy);
    if (!stream) {close(copy);return problem("scan_stream",errno,0);}
    unsigned count=0;
    errno=0;
    while (readdir(stream)) {
        if (++count>entries_left) {closedir(stream);return problem("entries",count,entries_left);}
    }
    int err=errno;
    if (closedir(stream) || err) return problem("scan_read",err?err:errno,0);
    entries_left-=count;
    struct dirent **list=NULL;
    int n=scandirat(dir,".",&list,NULL,compare_names);
    if (n<0) return problem("walk_dir",errno,0);
    int rc=(unsigned)n==count?0:problem("scan_count",n,count);
    for (int i=0;i<n;i++) {
        const char *name=list[i]->d_name;
        if (!rc && !(i%64)) rc=still_time();
        if (!rc && strcmp(name,".") && strcmp(name,"..")) {
            struct stat st;
            if (fstatat(dir,name,&st,AT_SYMLINK_NOFOLLOW)) rc=problem("walk_stat",errno,0);
            else {
                uint64_t fields[]={depth,portable?0:st.st_ino,st.st_mode,st.st_uid,st.st_gid,st.st_nlink,
                                   (portable && S_ISDIR(st.st_mode))?0:st.st_size,st.st_mtim.tv_sec,st.st_mtim.tv_nsec};
                absorb(h,fields,sizeof fields);
                absorb(h,name,strlen(name)+1);
                if (S_ISLNK(st.st_mode)) {
                    char link[PATH_MAX];
                    ssize_t l=readlinkat(dir,name,link,sizeof link);
                    if (l<0 || l!=st.st_size) rc=problem("walk_link",l,st.st_size);
                    else {
                        absorb(h,link,l);
                        if(dest>=0){
                            if((size_t)l>=sizeof link)rc=problem("clone_target",l,sizeof link-1);
                            else {
                                link[l]=0;
                                if(symlinkat(link,dest,name))rc=problem("clone_symlink",errno,0);
                            }
                        }
                    }
                } else if (S_ISDIR(st.st_mode) || S_ISREG(st.st_mode)) {
                    int fd=slot_file(dir,name,O_RDONLY);
                    if (fd<0) rc=problem("walk_open",errno,0);
                    else {
                        ssize_t attrs=flistxattr(fd,NULL,0);
                        if (attrs) rc=problem("walk_xattrs",attrs,0);
                        else if (S_ISDIR(st.st_mode)) {
                            int next=-1;
                            if(dest>=0 && (mkdirat(dest,name,0700) ||
                               (next=slot_file(dest,name,O_DIRECTORY|O_RDONLY))<0))
                                rc=problem("clone_dir",errno,0);
                            if(!rc)rc=digest_dir(fd,h,depth+1,next,portable);
                            if(next>=0 && close(next))rc=problem("clone_close_dir",errno,0);
                        }
                        else {
                            off_t pos=0;
                            if ((uint64_t)st.st_size>hash_left) rc=problem("file_budget",st.st_size,hash_left);
                            else hash_left-=st.st_size;
                            while (!rc && pos<st.st_size) {
                                if (still_time()) {rc=EIO;break;}
                                static unsigned char data[65536];
                                ssize_t nr=read(fd,data,sizeof data);
                                if (nr<=0) {rc=problem("walk_read",nr<0?-errno:pos,st.st_size);break;}
                                absorb(h,data,nr);
                                pos+=nr;
                            }
                        }
                        if(!rc && dest>=0 && S_ISREG(st.st_mode))rc=new_file(dest,name,fd,&st);
                        if (close(fd)) rc=problem("walk_close",errno,0);
                    }
                } else rc=problem("walk_special",st.st_mode&S_IFMT,S_IFREG);
                if(!rc && dest>=0)rc=file_meta(dest,name,&st);
            }
        }
        free(list[i]);
    }
    free(list);
    return rc;
}

static int walk_slot(int a,unsigned char result[32],int dest,int portable)
{
    hash_left=2ULL<<30;
    entries_left=180000;
    hash_until=now_ms()+(dest<0?120000:180000);
    slot_sha h;
    s22plus_max77705_runtime_sha256_init(&h);
    absorb(&h,&plan.itable,sizeof plan.itable);
    absorb(&h,plan.inode8,sizeof plan.inode8);
    absorb(&h,plan.leaf,sizeof plan.leaf);
    absorb(&h,&plan.journal_lba,sizeof plan.journal_lba);
    struct stat st;
    if (fstat(a,&st) || !S_ISDIR(st.st_mode) || st.st_uid || st.st_gid || (st.st_mode&0022))
        return problem("slot_parent",0,1);
    if(!portable)absorb(&h,&st.st_ino,sizeof st.st_ino);
    absorb(&h,&st.st_mode,sizeof st.st_mode);
    if(dest>=0 && fchmod(dest,st.st_mode&07777))return problem("clone_parent",errno,0);
    int rc=digest_dir(a,&h,0,dest,portable);
    while(link_count)if(close(seen[--link_count].fd))rc=problem("clone_link_close",errno,0);
    if(rc)return rc;
    s22plus_max77705_runtime_sha256_final(&h,result);
    return 0;
}

static int clone_slot(int src,int dst)
{
    unsigned char before[32],after[32];
    if(walk_slot(src,before,dst,1))return EIO;
    if(syncfs(dst) || fsync(dst))return problem("clone_sync",errno,0);
    if(walk_slot(dst,after,-1,1))return EIO;
    return memcmp(before,after,32)?problem("clone_digest",0,1):0;
}
