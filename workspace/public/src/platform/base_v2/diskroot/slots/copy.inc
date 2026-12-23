/* Reuse the authenticated tree walk. Never link across slots. */
static struct seen_link {ino_t ino;int fd;} seen[1024];
static unsigned link_count;
static int new_file(int dir,const char *name,int src,const struct stat *st)
{
    if(st->st_nlink>1){
        for(unsigned i=0;i<link_count;i++)if(seen[i].ino==st->st_ino)
            return linkat(seen[i].fd,"",dir,name,AT_EMPTY_PATH)?problem("clone_link",errno,0):0;
        if(link_count>=1024)return problem("clone_links",link_count+1,1024);
    }
    int out=slot_file(dir,name,O_WRONLY|O_CREAT|O_EXCL);
    if(out<0)return problem("clone_output",errno,0);
    int rc=0;
    for(off_t off=0;off<st->st_size;){
        if(still_time() || !active()){rc=EIO;break;}
        static unsigned char block[131072];
        ssize_t n=pread(src,block,sizeof block,off);
        if(n<=0){rc=problem("clone_bytes",n,st->st_size-off);break;}
        ssize_t wrote=write(out,block,n);
        if(wrote!=n){rc=problem("clone_write",wrote<0?-errno:wrote,n);break;}
        off+=n;
    }
    if(!rc && st->st_nlink>1)seen[link_count++]=(struct seen_link){st->st_ino,out};
    else if(close(out))rc=problem("clone_close",errno,0);
    return rc;
}

static int file_meta(int dir,const char *name,const struct stat *st)
{
    struct timespec times[2]={{0,UTIME_OMIT},st->st_mtim};
    if(fchownat(dir,name,st->st_uid,st->st_gid,AT_SYMLINK_NOFOLLOW) ||
       (!S_ISLNK(st->st_mode) && fchmodat(dir,name,st->st_mode&07777,0)) ||
       utimensat(dir,name,times,AT_SYMLINK_NOFOLLOW))return problem("clone_meta",errno,0);
    return 0;
}
