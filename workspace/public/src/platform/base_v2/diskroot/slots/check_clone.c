/* Native contract test of the production walk. The checkpoint (SEAL), the
 * advisory preflight (PLAN), the clone (COPY then CHECK) and the boot
 * authentication (AUTH) are the very functions of digest.inc, compiled with
 * stubs for the storage owner. Every limit comes from clone_limits.h.
 *   check_clone limits               print the shared constants
 *   check_clone seal DIR             checkpoint walk of DIR
 *   check_clone plan DIR             preflight walk
 *   check_clone auth DIR             boot authentication walk
 *   check_clone clone SRC DST        what the next boot runs
 * Test knobs (environment) reach limits that no local file system can
 * create: FAKE_NLINK=n makes regular files report n links, FAKE_FREE=n and
 * FAKE_FINODES=n set free blocks and inodes, FAKE_LINK_LEN=n makes every readlink return n
 * bytes and FAKE_DEV makes the entry "dev" look like a character device. */
#define _GNU_SOURCE
#include <assert.h>
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <errno.h>
#include <fcntl.h>
#include <time.h>
#include <dirent.h>
#include "s22plus_fyg8_max77705_result_parser.inc.c"
static struct {uint64_t itable,inode8[32],leaf[16],journal_lba;} plan;
static struct {int slot_stop;} state,*life=&state;
static struct {char check[32];long long observed,wanted;int reason;} proof;
static int active(void){return 1;}
static uint64_t now_ms(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000ULL+t.tv_nsec/1000000;}
static int problem(const char *what,long long x,long long y){
    if(!proof.check[0]){snprintf(proof.check,sizeof proof.check,"%s",what);proof.observed=x;proof.wanted=y;}
    return EIO;
}
static int owner_stat(int fd,struct stat *st){
    int rc=fstat(fd,st);
    if(!rc && st->st_uid==getuid() && st->st_gid==getgid())st->st_uid=st->st_gid=0;
    return rc;
}
#define fstat(fd,st) owner_stat(fd,st)
static int knob_fstatat(int d,const char *n,struct stat *st,int f){
    int rc=fstatat(d,n,st,f);
    if(!rc && S_ISREG(st->st_mode) && getenv("FAKE_NLINK"))st->st_nlink=atoi(getenv("FAKE_NLINK"));
    if(!rc && getenv("FAKE_DEV") && !strcmp(n,"dev"))st->st_mode=S_IFCHR|0600;
    return rc;
}
#define fstatat(d,n,st,f) knob_fstatat(d,n,st,f)
static int knob_statvfs(int fd,struct statvfs *s){
    int rc=fstatvfs(fd,s);
    if(!rc && getenv("FAKE_FREE"))s->f_bavail=strtoull(getenv("FAKE_FREE"),0,0);
    if(!rc && getenv("FAKE_FINODES"))s->f_favail=strtoull(getenv("FAKE_FINODES"),0,0);
    return rc;
}
#define fstatvfs(fd,s) knob_statvfs(fd,s)
static ssize_t knob_readlinkat(int d,const char *n,char *buf,size_t len){
    ssize_t rc=readlinkat(d,n,buf,len);
    if(rc>=0 && getenv("FAKE_LINK_LEN")){
        size_t n2=(size_t)atoi(getenv("FAKE_LINK_LEN"));
        if(n2>len)n2=len;
        memset(buf,'x',n2);
        rc=n2;
    }
    return rc;
}
#define readlinkat(d,n,b,l) knob_readlinkat(d,n,b,l)
static void progress_mark(const char *what){(void)what;}
#include "plant.inc"
#include "digest.inc"

static void result(int rc)
{
    printf("%s check=%s measured=%lld limit=%lld file=%s sockets=%u\n",rc?"REFUSED":"OK",
           proof.check[0]?proof.check:"none",proof.observed,proof.wanted,
           refusal_path[0]?refusal_path:".",skipped_sockets);
}

int main(int argc,char **argv)
{
    if(argc==2 && !strcmp(argv[1],"limits")){
        printf("depth=%u entries=%u component=%u link_text=%u groups=%u links=%u attributes=%u "
               "file_bytes=%llu tree_bytes=%llu min_blocks=%llu min_inodes=%llu headroom=%llu\n",
               SLOT_DEPTH,SLOT_ENTRIES,SLOT_COMPONENT,SLOT_LINK_TEXT,SLOT_GROUPS,SLOT_LINKS,
               SLOT_ATTRIBUTES,(unsigned long long)SLOT_FILE_BYTES,(unsigned long long)SLOT_TREE_BYTES,
               SLOT_MIN_BLOCKS,SLOT_MIN_INODES,SLOT_HEADROOM);
        return 0;
    }
    if(argc<3)return 2;
    int a=open(argv[2],O_DIRECTORY|O_RDONLY),rc;
    if(a<0)return 3;
    unsigned char tag[32];
    if(!strcmp(argv[1],"clone")){
        int b=argc>3?open(argv[3],O_DIRECTORY|O_RDONLY):-1;
        if(b<0)return 3;
        rc=clone_slot(a,b);
    }else rc=walk_slot(a,tag,-1,!strcmp(argv[1],"seal")?SEAL:!strcmp(argv[1],"plan")?PLAN:AUTH);
    result(rc);
    return rc?1:0;
}
