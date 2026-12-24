/* No descriptor is held per inode. A reference is an index into a
 * bounded array of components. Resolve only already created directories
 * in the private destination, without following symlinks. */
struct path_part { unsigned parent; char name[SLOT_COMPONENT+1]; };
struct alias { ino_t ino; unsigned first,expected,count; };
struct walk {
    unsigned entries,nodes,groups,sockets;
    uint64_t bytes,until;
    int root;
    struct path_part *paths;
    struct alias *links;
};
static char refusal_path[SLOT_ESCAPED];
static unsigned skipped_sockets;

static int fail_path(struct walk *w,unsigned at,const char *leaf,const char *check,
                     long long got,long long limit)
{
    if(!refusal_path[0]){
        const char *parts[SLOT_DEPTH+2];
        unsigned n=0;
        if(leaf)parts[n++]=leaf;
        while(at){parts[n++]=w->paths[at].name;at=w->paths[at].parent;}
        char *p=refusal_path;
        if(!n)*p++='.';
        while(n){
            const unsigned char *q=(const unsigned char*)parts[--n];
            if(p!=refusal_path)*p++='/';
            for(;*q;q++){
                if(*q>32 && *q<127 && *q!='\\')*p++=*q;
                else {snprintf(p,5,"\\x%02x",*q);p+=4;}
            }
        }
        *p=0;
    }
    return problem(check,got,limit);
}

static int still_time(struct walk *w,unsigned at)
{
    uint64_t t=now_ms();
    if(life->slot_stop)return fail_path(w,at,NULL,"walk_stop",1,0);
    if(t>=w->until)return fail_path(w,at,NULL,"walk_time",t,w->until);
    return 0;
}

static int alias_for(struct walk *w,unsigned at,const struct stat *st,unsigned *first)
{
    if(st->st_nlink<1 || st->st_nlink>SLOT_LINKS)
        return fail_path(w,at,NULL,"clone_nlink",st->st_nlink,st->st_nlink?SLOT_LINKS:1);
    *first=at;
    if(st->st_nlink==1)return 0;
    uint64_t k=st->st_ino;
    k=(k^(k>>33))*0xff51afd7ed558ccdULL;
    unsigned i=(k^(k>>33))&(SLOT_HASH_SIZE-1);
    while(w->links[i].first && w->links[i].ino!=st->st_ino)i=(i+1)&(SLOT_HASH_SIZE-1);
    struct alias *a=w->links+i;
    if(!a->first){
        if(++w->groups>SLOT_GROUPS)return fail_path(w,at,NULL,"clone_links",w->groups,SLOT_GROUPS);
        *a=(struct alias){st->st_ino,at,st->st_nlink,0};
    }
    if(st->st_nlink!=a->expected)return fail_path(w,at,NULL,"link_count",st->st_nlink,a->expected);
    ++a->count;
    *first=a->first;
    return 0;
}

static int complete_groups(struct walk *w)
{
    for(unsigned i=0;i<SLOT_HASH_SIZE;i++){
        struct alias *a=w->links+i;
        if(a->count!=a->expected)
            return fail_path(w,a->first,NULL,"links_in_slot",a->count,a->expected);
    }
    return 0;
}

static int copy_alias(struct walk *w,unsigned first,int dst,const char *name)
{
    unsigned stack[SLOT_DEPTH],n=0;
    for(unsigned i=w->paths[first].parent;i;i=w->paths[i].parent)stack[n++]=i;
    int dir=fcntl(w->root,F_DUPFD_CLOEXEC,3);
    if(dir<0)return problem("link_root",errno,0);
    while(n){
        int next=slot_file(dir,w->paths[stack[--n]].name,O_DIRECTORY|O_RDONLY);
        int err=errno;
        if(close(dir) || next<0){
            if(next>=0)close(next);
            return problem("link_parent",next<0?err:EIO,0);
        }
        dir=next;
    }
    /* flags=0 links a symlink itself, never its target. */
    int rc=linkat(dir,w->paths[first].name,dst,name,0)?problem("clone_link",errno,0):0;
    if(close(dir))rc=problem("link_close",errno,0);
    return rc;
}

static int new_file(struct walk *w,unsigned at,int dir,const char *name,int src,const struct stat *st)
{
    int out=slot_file(dir,name,O_WRONLY|O_CREAT|O_EXCL);
    if(out<0)return problem("clone_output",errno,0);
    int rc=0;
    static unsigned char block[131072];
    static const unsigned char zeros[sizeof block];
    for(off_t off=0;off<st->st_size;){
        if(still_time(w,at) || !active()){rc=EIO;break;}
        ssize_t n=pread(src,block,sizeof block,off);
        if(n<=0){rc=problem("clone_bytes",n,st->st_size-off);break;}
        if(memcmp(block,zeros,n)){
            ssize_t wrote=pwrite(out,block,n,off);
            if(wrote!=n){rc=problem("clone_write",wrote<0?-errno:wrote,n);break;}
        }
        off+=n;
    }
    if(!rc && ftruncate(out,st->st_size))rc=problem("clone_length",errno,0);
    if(close(out))rc=problem("clone_close",errno,0);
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
