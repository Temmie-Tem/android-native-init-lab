/* AUTH reads the original inode-bound V3 encoding, even when a newly
 * introduced copy policy would reject it. Only SEAL may create a marker.
 * PLAN is an advisory metadata walk. COPY and CHECK compare portable
 * trees including the identity of each first link in sorted walk order. */
#include "clone_limits.h"
#include "copy.inc"
enum walk_mode { AUTH, PLAN, SEAL, COPY, CHECK };
typedef struct s22plus_max77705_runtime_sha256 slot_sha;
static void absorb(slot_sha *h,const void *p,size_t n)
{
    if(h)s22plus_max77705_runtime_sha256_update(h,p,n);
}
static int compare_names(const void *a,const void *b)
{
    return strcmp(*(const char *const*)a,*(const char *const*)b);
}

static int clone_space(struct walk *w,const struct statvfs *s,int publishing)
{
    /* Charge logical data (even holes), two blocks per entry for tails,
     * directories and metadata, and never credit the archived target.
     * The margin above both floors covers the selector and pending files. */
    uint64_t blocks=(w->bytes+SLOT_BLOCK_BYTES-1)/SLOT_BLOCK_BYTES+2ULL*w->entries;
    uint64_t inodes=(uint64_t)w->entries+1;
    if(blocks<SLOT_MIN_BLOCKS)blocks=SLOT_MIN_BLOCKS;
    if(inodes<SLOT_MIN_INODES)inodes=SLOT_MIN_INODES;
    if(publishing){blocks+=SLOT_HEADROOM;inodes+=SLOT_HEADROOM;}
    if(s->f_frsize!=SLOT_BLOCK_BYTES)return fail_path(w,0,NULL,"units",s->f_frsize,SLOT_BLOCK_BYTES);
    if(s->f_bavail<blocks)return fail_path(w,0,NULL,"available",s->f_bavail,blocks);
    if(s->f_favail<inodes)return fail_path(w,0,NULL,"free_inodes",s->f_favail,inodes);
    return 0;
}

static int charge_file(struct walk *w,unsigned at,uint64_t size)
{
    if(size>SLOT_FILE_BYTES)return fail_path(w,at,NULL,"file_size",size,SLOT_FILE_BYTES);
    if(size>SLOT_TREE_BYTES-w->bytes)
        return fail_path(w,at,NULL,"tree_bytes",w->bytes+size,SLOT_TREE_BYTES);
    w->bytes+=size;
    return 0;
}

static int check_attrs(struct walk *w,unsigned at,int fd,int dir,const char *name)
{
    ssize_t n;
    if(fd>=0)n=flistxattr(fd,NULL,0);
    else {
        /* Linux listxattr has no dirfd variant on our libc. The only
         * traversed prefix is a pinned directory descriptor. */
        char path[SLOT_COMPONENT+64];
        snprintf(path,sizeof path,"/proc/self/fd/%d/%s",dir,name);
        n=llistxattr(path,NULL,0);
    }
    if(n<0)return fail_path(w,at,NULL,"xattr_read",errno,0);
    return n==SLOT_ATTRIBUTES?0:fail_path(w,at,NULL,"walk_xattrs",n,SLOT_ATTRIBUTES);
}

static int digest_dir(struct walk *,unsigned,int,slot_sha *,unsigned,int,enum walk_mode);
static int digest_entry(struct walk *w,unsigned at,int dir,slot_sha *h,unsigned depth,int dest,enum walk_mode mode)
{
    const char *name=w->paths[at].name;
    struct stat st;
    if(fstatat(dir,name,&st,AT_SYMLINK_NOFOLLOW))return problem("walk_stat",errno,0);
    if(!slot_kind(st.st_mode))return problem("walk_special",st.st_mode&S_IFMT,S_IFREG);
    int portable=mode==COPY || mode==CHECK;
    unsigned first=at;
    if(S_ISSOCK(st.st_mode)){
        /* Authenticate the directory entry at rest, omit its dead endpoint
         * on the next boot and in both portable hashes. */
        w->sockets++;
        if(mode!=AUTH && check_attrs(w,at,-1,dir,name))return EIO;
        if(portable)return 0;
    }else if(mode!=AUTH && !S_ISDIR(st.st_mode) && alias_for(w,at,&st,&first))return EIO;
    uint64_t fields[]={depth,portable?0:st.st_ino,st.st_mode,st.st_uid,st.st_gid,
                       (portable && S_ISDIR(st.st_mode))?0:st.st_nlink,
                       (portable && S_ISDIR(st.st_mode))?0:st.st_size,st.st_mtim.tv_sec,st.st_mtim.tv_nsec};
    absorb(h,fields,sizeof fields);
    absorb(h,name,strlen(name)+1);
    if(S_ISSOCK(st.st_mode))return 0;
    if(portable && st.st_nlink>1 && !S_ISDIR(st.st_mode)){
        /* The portable name sequence is independent of skipped sockets. */
        for(unsigned i=first;i;i=w->paths[i].parent)
            absorb(h,w->paths[i].name,strlen(w->paths[i].name)+1);
        absorb(h,"",1);
    }
    int rc=0;
    if(S_ISLNK(st.st_mode)){
        char link[SLOT_LINK_TEXT+1];
        ssize_t l=readlinkat(dir,name,link,sizeof link);
        if(l<0)return problem("walk_link",errno,0);
        if(l<1 || l>SLOT_LINK_TEXT)return problem("clone_target",l,l?SLOT_LINK_TEXT:1);
        if(l!=st.st_size)return problem("link_size",l,st.st_size);
        if(mode!=AUTH && check_attrs(w,at,-1,dir,name))return EIO;
        absorb(h,link,l);
        if(dest>=0 && first==at){
            link[l]=0;
            if(symlinkat(link,dest,name))return problem("clone_symlink",errno,0);
        }
    }else{
        int fd=slot_file(dir,name,O_RDONLY|(S_ISDIR(st.st_mode)?O_DIRECTORY:0));
        if(fd<0)return problem("walk_open",errno,0);
        struct stat seen;
        if(fstat(fd,&seen) || seen.st_ino!=st.st_ino || seen.st_dev!=st.st_dev)
            rc=problem("walk_changed",1,0);
        else if(check_attrs(w,at,fd,-1,NULL))rc=EIO;
        else if(S_ISDIR(st.st_mode)){
            int next=-1;
            if(dest>=0 && (mkdirat(dest,name,0700) ||
               (next=slot_file(dest,name,O_DIRECTORY|O_RDONLY))<0))
                rc=problem("clone_dir",errno,0);
            if(!rc)rc=digest_dir(w,at,fd,h,depth+1,next,mode);
            if(next>=0 && close(next))rc=problem("clone_close_dir",errno,0);
        }else{
            rc=charge_file(w,at,st.st_size);
            for(off_t pos=0;!rc && h && pos<st.st_size;){
                if(still_time(w,at)){rc=EIO;break;}
                static unsigned char data[65536];
                ssize_t nr=read(fd,data,sizeof data);
                if(nr<=0){rc=problem("walk_read",nr<0?-errno:pos,st.st_size);break;}
                absorb(h,data,nr);
                pos+=nr;
            }
            if(!rc && dest>=0 && first==at)rc=new_file(w,at,dest,name,fd,&st);
        }
        if(close(fd))rc=problem("walk_close",errno,0);
    }
    if(!rc && dest>=0)rc=first==at?file_meta(dest,name,&st):copy_alias(w,first,dest,name);
    return rc;
}

static int digest_dir(struct walk *w,unsigned parent,int dir,slot_sha *h,unsigned depth,int dest,enum walk_mode mode)
{
    if(depth>SLOT_DEPTH)return fail_path(w,parent,NULL,"walk_depth",depth,SLOT_DEPTH);
    if(still_time(w,parent))return EIO;
    int copy=slot_file(dir,".",O_RDONLY|O_DIRECTORY);
    if(copy<0)return problem("scan_open",errno,0);
    DIR *stream=fdopendir(copy);
    if(!stream){close(copy);return problem("scan_stream",errno,0);}
    /* One bounded enumeration, also when a live user changes the tree. */
    char **list=NULL;
    unsigned n=0,cap=0;
    int rc=0;
    while(!rc){
        errno=0;
        struct dirent *e=readdir(stream);
        if(!e){if(errno)rc=problem("scan_read",errno,0);break;}
        if(++w->entries>SLOT_ENTRIES){
            rc=fail_path(w,parent,e->d_name,"entries",w->entries,SLOT_ENTRIES);
            break;
        }
        if(!strcmp(e->d_name,".") || !strcmp(e->d_name,".."))continue;
        size_t len=strlen(e->d_name);
        if(!len || len>SLOT_COMPONENT){rc=fail_path(w,parent,e->d_name,"component",len,SLOT_COMPONENT);break;}
        if(n==cap){
            cap=cap?cap*2:16;
            char **more=realloc(list,cap*sizeof *list);
            if(!more){rc=problem("scan_alloc",errno,0);break;}
            list=more;
        }
        list[n]=strdup(e->d_name);
        if(!list[n]){rc=problem("scan_name",errno,0);break;}
        n++;
    }
    if(closedir(stream))rc=problem("scan_close",errno,0);
    if(!rc && n>1)qsort(list,n,sizeof *list,compare_names);
    for(unsigned i=0;i<n;i++){
        if(!rc){
            unsigned at=++w->nodes;
            w->paths[at].parent=parent;
            strcpy(w->paths[at].name,list[i]);
            if(!(i%64))rc=still_time(w,at);
            if(!rc)rc=digest_entry(w,at,dir,h,depth,dest,mode);
            if(rc && !refusal_path[0])fail_path(w,at,NULL,"walk_entry",rc,0);
        }
        free(list[i]);
    }
    free(list);
    return rc;
}

static int walk_slot(int a,unsigned char result[32],int dest,enum walk_mode mode)
{
    struct walk w={.root=dest,.until=now_ms()+(dest<0?SLOT_SCAN_MS:SLOT_COPY_MS)};
    refusal_path[0]=0;
    slot_sha hash,*h=mode==PLAN?NULL:&hash;
    if(h)s22plus_max77705_runtime_sha256_init(h);
    absorb(h,&plan.itable,sizeof plan.itable);
    absorb(h,plan.inode8,sizeof plan.inode8);
    absorb(h,plan.leaf,sizeof plan.leaf);
    absorb(h,&plan.journal_lba,sizeof plan.journal_lba);
    struct stat st;
    if(fstat(a,&st) || !S_ISDIR(st.st_mode) || st.st_uid || st.st_gid || (st.st_mode&0022))
        return fail_path(&w,0,NULL,"slot_parent",0,1);
    if(mode==AUTH || mode==SEAL)absorb(h,&st.st_ino,sizeof st.st_ino);
    absorb(h,&st.st_mode,sizeof st.st_mode);
    if(mode!=AUTH && check_attrs(&w,0,a,-1,NULL))return EIO;
    if(dest>=0 && fchmod(dest,st.st_mode&07777))return problem("clone_parent",errno,0);
    w.paths=calloc(SLOT_ENTRIES+1,sizeof *w.paths);
    w.links=calloc(SLOT_HASH_SIZE,sizeof *w.links);
    int rc=(!w.paths || !w.links)?problem("walk_alloc",errno,0):digest_dir(&w,0,a,h,0,dest,mode);
    if(!rc && mode!=AUTH)rc=complete_groups(&w);
    if(!rc && (mode==SEAL || mode==PLAN)){
        struct statvfs s;
        if(fstatvfs(a,&s))rc=problem("space",errno,0);
        else rc=clone_space(&w,&s,mode==SEAL);
    }
    if(!rc && h)s22plus_max77705_runtime_sha256_final(h,result);
    if(!rc && mode!=CHECK && mode!=AUTH)skipped_sockets=w.sockets;
    if(rc && !refusal_path[0])strcpy(refusal_path,".");
    free(w.paths);
    free(w.links);
    return rc;
}

static int clone_slot(int src,int dst)
{
    unsigned char before[32],after[32];
    if(walk_slot(src,NULL,-1,PLAN) || walk_slot(src,before,dst,COPY))return EIO;
    if(syncfs(dst) || fsync(dst))return problem("clone_sync",errno,0);
    if(walk_slot(dst,after,-1,CHECK))return EIO;
    return memcmp(before,after,32)?problem("clone_digest",0,1):0;
}
