#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <errno.h>
#include <ctype.h>
#include <fcntl.h>
#include <unistd.h>
#include <limits.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <linux/fs.h>
#include <linux/capability.h>
#include <sys/syscall.h>
#include <grp.h>
#include <ext2fs/ext2fs.h>
#include "s22plus_fyg8_max77705_result_parser.inc.c"

#define SIZE (50189568ULL * 4096)
#define LIMIT (32U << 20)
static int disk;
static uint64_t used;
static struct struct_io_channel channel;
static struct struct_io_manager manager;
static void need(int ok,const char *why){if(!ok){fprintf(stderr,"inspection stopped: %s\n",why);exit(2);}}
static void sha(const void *data,size_t n,char out[65]){
    struct s22plus_max77705_runtime_sha256 h;unsigned char v[32];
    s22plus_max77705_runtime_sha256_init(&h);s22plus_max77705_runtime_sha256_update(&h,data,n);
    s22plus_max77705_runtime_sha256_final(&h,v);
    for(int i=0;i<32;i++)sprintf(out+2*i,"%02x",v[i]);
}
static int bounded(uint64_t off,size_t n,void *p){
    if(!n || n>LIMIT-used || off>SIZE || n>SIZE-off)return EFBIG;
    used+=n;
    return pread(disk,p,n,(off_t)off)==(ssize_t)n?0:EIO;
}
static errcode_t opened(const char*n,int f,io_channel*out){
    if(f || strcmp(n,"admitted"))return EPERM;
    channel=(struct struct_io_channel){.magic=EXT2_ET_MAGIC_IO_CHANNEL,.manager=&manager,.block_size=1024,.refcount=1};
    *out=&channel;return 0;
}
static errcode_t closed(io_channel c){c->magic=0;return 0;}
static errcode_t bsize(io_channel c,int sz){if(sz!=1024&&sz!=4096)return EINVAL;c->block_size=sz;return 0;}
static errcode_t rd64(io_channel c,unsigned long long b,int count,void *p){
    if(b>=SIZE/c->block_size)return EINVAL;
    return bounded(b*c->block_size,count<0?(uint64_t)(-(int64_t)count):(uint64_t)count*c->block_size,p);
}
static errcode_t rd(io_channel c,unsigned long b,int n,void *p){return rd64(c,b,n,p);}
static struct struct_io_manager manager={.magic=EXT2_ET_MAGIC_IO_MANAGER,.name="readonly",
    .open=opened,.close=closed,.set_blksize=bsize,.read_blk=rd,.read_blk64=rd64};
#if defined(DEPEND_BOOT_ONLY) || defined(DEPEND_PAIR_ONLY)
#ifdef DEPEND_PAIR_ONLY
#define DEPEND_LIMIT 896U
static const char *const dep_paths[]={"etc/init.d/.depend.start","etc/init.d/.depend.stop"};
#else
#define DEPEND_LIMIT 1536U
static const char *const dep_paths[]={"etc/init.d/.depend.boot"};
#endif
enum dep_state { DEP_REGULAR, DEP_ABSENT, DEP_UNSAFE, DEP_OVERSIZE };
struct dep_file {enum dep_state state;unsigned size;unsigned char bytes[DEPEND_LIMIT];};
#define DEP_COUNT (sizeof(dep_paths)/sizeof(dep_paths[0]))
struct result {char state[24],super[65];struct dep_file files[DEP_COUNT];};
#else
struct file_info {char kind[16],hash[65];uint64_t size;};
struct result {char state[24],status[96],version[96],arch[32],link[24],super[65];unsigned updates;struct file_info config,body;};
#endif
static ext2_ino_t lookup(ext2_filsys fs,const char *path,struct ext2_inode *inode){
    char copy[128],*save=NULL;need(strlen(path)<sizeof(copy),"path");strcpy(copy,path);
    ext2_ino_t cur=EXT2_ROOT_INO;
    for(char *n=strtok_r(copy,"/",&save);n;n=strtok_r(NULL,"/",&save)){
        need(!ext2fs_read_inode(fs,cur,inode)&&LINUX_S_ISDIR(inode->i_mode),"unsafe parent");
        ext2_ino_t next;errcode_t e=ext2fs_lookup(fs,cur,n,strlen(n),NULL,&next);
        if(e==EXT2_ET_FILE_NOT_FOUND)return 0;
        need(!e,"directory lookup");cur=next;
    }
    need(!ext2fs_read_inode(fs,cur,inode),"inode");return cur;
}
static char *contents(ext2_filsys fs,ext2_ino_t ino,unsigned n){
    char *data=calloc(1,(size_t)n+1);ext2_file_t f;unsigned got;
    need(data && !ext2fs_file_open(fs,ino,0,&f),"regular file open");
    need(!ext2fs_file_read(f,data,n,&got)&&got==n&&!ext2fs_file_close(f),"regular file read");return data;
}
#if defined(DEPEND_BOOT_ONLY) || defined(DEPEND_PAIR_ONLY)
static void read_dependency(ext2_filsys fs,const char *path,struct dep_file *f){
    struct ext2_inode inode;
    ext2_ino_t ino=lookup(fs,path,&inode);
#ifdef DEPEND_PAIR_ONLY
    if(!ino){f->state=DEP_ABSENT;return;}
    if(!LINUX_S_ISREG(inode.i_mode)||inode.i_links_count!=1){f->state=DEP_UNSAFE;return;}
    if(EXT2_I_SIZE(&inode)>DEPEND_LIMIT){f->state=DEP_OVERSIZE;return;}
#else
    need(ino && LINUX_S_ISREG(inode.i_mode) && inode.i_links_count==1,"dependency file identity");
    need(EXT2_I_SIZE(&inode)>0 && EXT2_I_SIZE(&inode)<=DEPEND_LIMIT,"dependency file size");
#endif
    f->size=(unsigned)EXT2_I_SIZE(&inode);
    if(f->size){
        char *data=contents(fs,ino,f->size);
        memcpy(f->bytes,data,f->size);
        free(data);
    }
}

static void print_dependency(const char *label,const struct dep_file *f){
    if(f->state!=DEP_REGULAR){
        const char *states[]={"regular","absent","unsafe","oversize"};
        printf("%s=%s\n",label,states[f->state]);
        return;
    }
    char hash[65];sha(f->bytes,f->size,hash);
    printf("%s=%u %s\nHEX=",label,f->size,hash);
    for(unsigned j=0;j<f->size;j++)printf("%02x",f->bytes[j]);
    putchar('\n');
}
#else
static void file_info(ext2_filsys fs,const char *path,struct file_info *result){
    struct ext2_inode inode;ext2_ino_t i=lookup(fs,path,&inode);
    if(!i){strcpy(result->kind,"absent");return;}
    if(!LINUX_S_ISREG(inode.i_mode)){strcpy(result->kind,"wrong-type");return;}
    result->size=EXT2_I_SIZE(&inode);
    if(result->size>65536){strcpy(result->kind,"oversize");return;}
    char *v=contents(fs,i,result->size);sha(v,result->size,result->hash);free(v);strcpy(result->kind,"regular");
}
static void field(char *dst,size_t cap,const char *v){
    size_t n=strlen(v);need(n>0&&n<cap&&!dst[0],"invalid package field");
    for(size_t j=0;j<n;j++)need(isalnum((unsigned char)v[j])||strchr(" .:+~_-",v[j]),"invalid package value");
    memcpy(dst,v,n+1);
}
static void package(ext2_filsys fs,struct result *r){
    struct ext2_inode inode;ext2_ino_t i=lookup(fs,"var/lib/dpkg/status",&inode);
    need(i && LINUX_S_ISREG(inode.i_mode) && EXT2_I_SIZE(&inode)>0 && EXT2_I_SIZE(&inode)<=(8U<<20),"dpkg database");
    unsigned n=EXT2_I_SIZE(&inode);char *db=contents(fs,i,n);
    need(!memchr(db,0,n),"binary dpkg database");
    char *para=db;unsigned found=0,stanzas=0;
    while(*para){
        char *end=strstr(para,"\n\n");if(end)*end=0;
        char *save=NULL,*name=NULL,*status=NULL,*version=NULL,*arch=NULL;
        for(char *l=strtok_r(para,"\n",&save);l;l=strtok_r(NULL,"\n",&save)){
            if(!strncmp(l,"Package: ",9)){need(!name,"duplicate package");name=l+9;}
            else if(!strncmp(l,"Status: ",8)){need(!status,"duplicate status");status=l+8;}
            else if(!strncmp(l,"Version: ",9)){need(!version,"duplicate version");version=l+9;}
            else if(!strncmp(l,"Architecture: ",14)){need(!arch,"duplicate architecture");arch=l+14;}
        }
        need(name&&status,"malformed dpkg stanza");stanzas++;
        if(!strcmp(name,"lighttpd")){
            need(!found++,"duplicate lighttpd");
            field(r->status,sizeof(r->status),status);
            if(version)field(r->version,sizeof(r->version),version);
            if(arch)field(r->arch,sizeof(r->arch),arch);
        }
        if(!end)break;
        para=end+2;while(*para=='\n')para++;
    }
    need(stanzas>0,"empty database");free(db);
}
static int update_entry(ext2_ino_t dir,int entry,struct ext2_dir_entry *de,int off,int len,char *buf,void *arg){
    int n=ext2fs_dirent_name_len(de);
    if(de->inode && n==4){
        for(int j=0;j<n;j++)if(de->name[j]<'0'||de->name[j]>'9')return 0;
        ++*(unsigned*)arg;
    }
    return 0;
}
#endif
static uint32_t le32(const unsigned char *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static void sample(const char *uuid,int fixture,struct result *r){
    unsigned char pg[4096],last[4096];char u[33];used=0;
    need(!bounded(0,sizeof(pg),pg),"primary block");const unsigned char *s=pg+1024;
    for(int j=0;j<16;j++)sprintf(u+2*j,"%02x",s[104+j]);
    need(!strcmp(u,uuid)&&s[56]==0x53&&s[57]==0xef&&le32(s+4)==50189568&&le32(s+336)==0&&le32(s+24)==2&&le32(s+32)==32768&&le32(s+40)>0&&le32(s+40)<=32768,"filesystem identity or geometry");
    uint32_t inc=le32(s+96);
    need(le32(s+92)==(fixture?0x103cU:0x2cU)&&(inc&~4U)==(fixture?0x22c2U:0x2c2U)&&le32(s+100)==0x46b,"filesystem features");
    ext2_filsys fs;need(!ext2fs_open("admitted",EXT2_FLAG_64BITS,0,0,&manager,&fs),"filesystem metadata");
    need(ext2fs_superblock_csum_verify(fs,fs->super),"superblock checksum");sha(pg,sizeof(pg),r->super);
    if((inc&4)||s[58]!=1||s[59]||le32(s+232)||fs->super->s_feature_ro_compat&EXT4_FEATURE_RO_COMPAT_ORPHAN_PRESENT)
        strcpy(r->state,"needs-recovery");
    else{
        strcpy(r->state,"clean");
#if defined(DEPEND_BOOT_ONLY) || defined(DEPEND_PAIR_ONLY)
        for(unsigned i=0;i<DEP_COUNT;i++)read_dependency(fs,dep_paths[i],&r->files[i]);
#else
        package(fs,r);struct ext2_inode inode;
        ext2_ino_t upd=lookup(fs,"var/lib/dpkg/updates",&inode);
        need(upd&&LINUX_S_ISDIR(inode.i_mode)&&!ext2fs_dir_iterate2(fs,upd,0,NULL,update_entry,&r->updates),"dpkg updates");
        ext2_ino_t i=lookup(fs,"etc/rc2.d/S01lighttpd",&inode);
        const char expected[]="../init.d/lighttpd";
        strcpy(r->link,!i?"absent":(LINUX_S_ISLNK(inode.i_mode)&&ext2fs_is_fast_symlink(&inode)&&EXT2_I_SIZE(&inode)==sizeof(expected)-1&&!memcmp(inode.i_block,expected,sizeof(expected)-1)?"match":"different"));
        file_info(fs,"etc/lighttpd/lighttpd.conf",&r->config);file_info(fs,"var/www/s22-apt-server/retained.txt",&r->body);
#endif
    }
    ext2fs_free(fs);
    need(!bounded(0,sizeof(last),last)&&!memcmp(pg,last,sizeof(pg)),"filesystem changed");
}
int main(int argc,char **argv){
    need(argc==6,"fixed reader arguments");
    struct rlimit lim={128UL<<20,128UL<<20};need(!setrlimit(RLIMIT_AS,&lim),"memory limit");alarm(35);
    disk=open(argv[1],O_RDONLY|O_EXCL|O_NOFOLLOW|O_CLOEXEC);struct stat st;uint64_t bytes=0;int bs=0;
    need(disk>=0&&!fstat(disk,&st)&&S_ISBLK(st.st_mode)&&major(st.st_rdev)==strtoul(argv[3],NULL,10)&&minor(st.st_rdev)==strtoul(argv[4],NULL,10)&&
         !ioctl(disk,BLKGETSIZE64,&bytes)&&bytes==SIZE&&!ioctl(disk,BLKSSZGET,&bs)&&bs==4096,"block identity or exclusive admission");
    need(!prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0),"no new privileges");
    if(disk!=3){need(dup3(disk,3,O_CLOEXEC)==3,"bind data descriptor");close(disk);disk=3;}
    need(syscall(SYS_close_range,4U,~0U,0)==0,"close inherited descriptors");
    struct __user_cap_header_struct header={.version=_LINUX_CAPABILITY_VERSION_3};
    struct __user_cap_data_struct caps[2]={{0}};
    need(!setgroups(0,NULL)&&!setresgid(65534,65534,65534)&&!setresuid(65534,65534,65534)&&
         !syscall(SYS_capset,&header,caps),"drop reader privileges");
    struct result a={0},b={0};need(!strcmp(argv[5],"fixture")||!strcmp(argv[5],"handset"),"geometry class");
    sample(argv[2],!strcmp(argv[5],"fixture"),&a);sample(argv[2],!strcmp(argv[5],"fixture"),&b);
    need(!memcmp(&a,&b,sizeof(a)),"observations differ");need(!close(disk),"release");
    printf("STATE=%s\nSUPER=%s\n",a.state,a.super);
    if(!strcmp(a.state,"clean")){
#ifdef DEPEND_PAIR_ONLY
        print_dependency("START",&a.files[0]);
        print_dependency("STOP",&a.files[1]);
#elif defined(DEPEND_BOOT_ONLY)
        print_dependency("FILE",&a.files[0]);
#else
        printf("STATUS=%s\nVERSION=%s\nARCH=%s\nUPDATES=%u\nLINK=%s\n",a.status,a.version,a.arch,a.updates,a.link);
        printf("CONFIG=%s %llu %s\nBODY=%s %llu %s\n",a.config.kind,(unsigned long long)a.config.size,a.config.hash,a.body.kind,(unsigned long long)a.body.size,a.body.hash);
#endif
    }
    return puts("READ_COMPLETE")<0;
}
