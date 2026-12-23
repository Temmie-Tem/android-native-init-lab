/* Read-only RAM child. No installed code execution, directory walks or
 * filesystem repair. The controller must already hold the disk read-only. */
#include <linux/openat2.h>
#include "identity.inc"

#ifdef L2_DEFERRED
#define L2_STEP(label) acm_note("l2-" label, snapshot_fd<0?1:2)
#else
#define L2_STEP(label) ((void)0)
#endif
#define RO_DIR "/run/l2"
#define PARAM "/sys/module/g0q_ml030/parameters/"
struct ro_result {
    uint32_t status, released, counters[5]; /* admitted writes, SCSI +/- and queries +/- */
    uint32_t reserved;
    uint64_t blocks, free_blocks, files, free_files;
    uint8_t hash[3][32];
};

static int ro_text(const char *path, char *buf, size_t cap)
{
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if(fd<0)return errno;
    ssize_t n=read(fd,buf,cap);
    int e=errno;
    if(close(fd) || n<=0 || (size_t)n>=cap)return n<0?e:EIO;
    buf[n]=0;
    return 0;
}

static int ro_dev(const char *path, dev_t *dev)
{
    char buf[64],extra;
    unsigned a,b;
    int e=ro_text(path,buf,sizeof buf);
    if(e)return e;
    if(sscanf(buf,"%u:%u %c",&a,&b,&extra)!=2 || !a)return ESTALE;
    *dev=makedev(a,b);
    return 0;
}

static int ro_node(const char *name,dev_t dev)
{
    if(mknod(name,S_IFBLK|0600,dev))return -1;
    return open(name,O_RDONLY|O_DIRECT|O_CLOEXEC|O_NOFOLLOW);
}

static int ro_hash(int root,const char *path,uint32_t limit,dev_t dev,uint8_t out[32])
{
    struct open_how how={.flags=O_RDONLY|O_CLOEXEC|O_NONBLOCK,
        .resolve=RESOLVE_BENEATH|RESOLVE_NO_XDEV|RESOLVE_NO_SYMLINKS};
    int fd=syscall(SYS_openat2,root,path,&how,sizeof how);
    if(fd<0)return errno;
    struct stat st;
    int rc=EINVAL;
    if(!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_dev==dev && !st.st_uid &&
       st.st_nlink==1 && st.st_size>0 && st.st_size<=limit){
        struct s22plus_max77705_runtime_sha256 ctx;
        s22plus_max77705_runtime_sha256_init(&ctx);
        uint8_t buf[16384];
        off_t left=st.st_size;
        while(left>0){
            ssize_t n=read(fd,buf,left>(off_t)sizeof buf?sizeof buf:(size_t)left);
            if(n<=0)break;
            s22plus_max77705_runtime_sha256_update(&ctx,buf,n);
            left-=n;
        }
        if(!left && !read(fd,buf,1)){
            s22plus_max77705_runtime_sha256_final(&ctx,out);
            rc=0;
        }
    }
    return close(fd)?EIO:rc;
}

static int ro_files(int root,dev_t dev,struct ro_result *r)
{
    struct stat st;
    struct statvfs v;
    if(fstat(root,&st)||st.st_dev!=dev||fstatvfs(root,&v)||
       (v.f_flag&(ST_RDONLY|L2_SAFE))!=(ST_RDONLY|L2_SAFE)||v.f_frsize!=FS1_BLOCK)
        return ESTALE;
    r->blocks=v.f_blocks;r->free_blocks=v.f_bfree;
    r->files=v.f_files;r->free_files=v.f_ffree;
    /* Debian normally links /etc/os-release to ../usr/lib/os-release.
     * Never follow a media-controlled symlink, even in a parent directory. */
    struct open_how how={.flags=O_DIRECTORY|O_RDONLY|O_CLOEXEC,
        .resolve=RESOLVE_BENEATH|RESOLVE_NO_XDEV|RESOLVE_NO_SYMLINKS};
    int etc=syscall(SYS_openat2,root,"etc",&how,sizeof how);
    if(etc<0)return errno;
    char dest[64]={0};
    ssize_t n=readlinkat(etc,"os-release",dest,sizeof(dest)-1);
    int e=errno;
    if(close(etc))return EIO;
    if(n<0 && e!=EINVAL)return e;
    if(n>=0 && strcmp(dest,"../usr/lib/os-release") && strcmp(dest,"/usr/lib/os-release"))return ELOOP;
    int rc=ro_hash(root,n<0?"etc/os-release":"usr/lib/os-release",16384,dev,r->hash[0]);
    if(!rc)rc=ro_hash(root,"var/lib/dpkg/status",8U<<20,dev,r->hash[1]);
    if(!rc)rc=ro_hash(root,"usr/bin/dpkg",4U<<20,dev,r->hash[2]);
    return rc;
}

/* Inspection has no writable file plan. Check the current internal journal
 * directly in addition to ext4 RECOVER, and never authorize replay. */
static int ro_clean(int fd,const uint8_t uuid[16],uint8_t digest[32])
{
    _Alignas(FS1_BLOCK) uint8_t b[FS1_BLOCK];
    if(pread(fd,b,sizeof b,0)!=sizeof b)return EIO;
    if(!fs1_superblock(b+1024,1024,uuid,FS1_BLOCKS) || fs1_u32(b+1024+40)<8 ||
       fs1_u32(b+1280)!=12 || memcmp(b+1536,(uint8_t[64]){0},64))return EUCLEAN;
    apt_sha(b,sizeof b,digest);
    if(pread(fd,b,sizeof b,FS1_BLOCK)!=sizeof b)return EIO;
    uint64_t table=fs1_u32(b+8);
    if(fs1_u32(b+40)||!table||table>=FS1_BLOCKS ||
       pread(fd,b,sizeof b,table*FS1_BLOCK)!=sizeof b)return EUCLEAN;
    const uint8_t *inode=b+7*256,*ext=inode+40;
    if(fs1_u32(inode+32)!=0x80000 || fs1_u16(ext)!=0xf30a ||
       !fs1_u16(ext+2) || fs1_u32(ext+12))return EUCLEAN;
    if(fs1_u16(ext+6)){
        uint64_t leaf=fs1_u32(ext+16);
        if(fs1_u16(ext+6)!=1||fs1_u16(ext+20)||!leaf||leaf>=FS1_BLOCKS||
           pread(fd,b,sizeof b,leaf*FS1_BLOCK)!=sizeof b)return EUCLEAN;
        ext=b;
    }
    uint64_t j=fs1_u32(ext+20);
    if(fs1_u16(ext)!=0xf30a||fs1_u16(ext+6)||!fs1_u16(ext+2)||fs1_u32(ext+12)||
       !fs1_u16(ext+16)||fs1_u16(ext+16)>32768||fs1_u16(ext+18)||!j||j>=FS1_BLOCKS||
       pread(fd,b,sizeof b,j*FS1_BLOCK)!=sizeof b || fs1_u32(b)!=htobe32(0xc03b3998)||
       fs1_u32(b+4)!=htobe32(4)||fs1_u32(b+12)!=htobe32(FS1_BLOCK)||
       fs1_u32(b+28)||fs1_u32(b+32)||memcmp(b+48,uuid,16))return EUCLEAN;
    return 0;
}

static int ro_probe(struct ro_result *r)
{
    static struct l2_plan plan;
    char path[96];
    uint8_t before[32],after[32];
    L2_STEP("namespace");
    if(unshare(CLONE_NEWNS)||mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL)||
       mkdir(RO_DIR,0700)||fixed_bytes("/l2.gpt",plan.gpt,sizeof plan.gpt)||
       fixed_bytes("/l2.uuid",plan.uuid,16))return EINVAL;
    L2_STEP("module-open");
    int mod=open("/g0q_ml030.ko",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    L2_STEP("module-load");
    if(mod<0||syscall(SYS_finit_module,mod,"",0)||close(mod))return ENODEV;
    L2_STEP("partition");
#ifdef RO_VM
    int rc=ro_dev("/sys/class/block/vda41/dev",&plan.part);
#else
    int rc=ro_dev(PARAM "handoff_partition",&plan.part);
#endif
    if(rc)return rc;
    snprintf(path,sizeof path,"/sys/dev/block/%u:%u/../dev",major(plan.part),minor(plan.part));
    if(ro_dev(path,&plan.lu0))return ESTALE;
    L2_STEP("nodes");
    int disk=ro_node("/run/l2.disk",plan.lu0),part=ro_node("/run/l2.part",plan.part);
    L2_STEP("identity");
    if(disk<0||part<0||!l2_identity(disk,part,&plan))return ESTALE;
    if(close(disk))return EIO;
    L2_STEP("journal");
    if((rc=ro_clean(part,plan.uuid,before)))return rc;
    snprintf(path,sizeof path,"/proc/self/fd/%d",part);
    L2_STEP("mount");
    if(mount(path,RO_DIR,"ext4",MS_RDONLY|L2_SAFE,"noload,nodiscard,noinit_itable,errors=remount-ro"))
        return errno;
    L2_STEP("files");
    int root=open(RO_DIR,O_DIRECTORY|O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    rc=root<0?errno:ro_files(root,plan.part,r);
    if(root>=0&&close(root))rc=EIO;
    L2_STEP("unmount");
    if(umount(RO_DIR))return EBUSY;
    L2_STEP("exclusive");
    int claim=open(path,O_RDONLY|O_EXCL|O_CLOEXEC);
    if(claim<0||close(claim))return EBUSY;
    L2_STEP("recheck");
    if(!l2_device(part,plan.part,FS1_BYTES,1)||ro_clean(part,plan.uuid,after)||
       memcmp(before,after,32)||close(part))return EUCLEAN;
    r->released=1;
    return rc;
}

static int ro_counts(struct ro_result *r)
{
    char buf[320];
    if(ro_text(PARAM "handoff_final_gate",buf,sizeof buf))return 0;
    return sscanf(buf,"g0q-final-gate-v1 %8x %8x %8x %8x %8x",&r->counters[0],&r->counters[1],
        &r->counters[2],&r->counters[3],&r->counters[4])==5;
}

static void ro_hex(const char *label,const void *raw,size_t n)
{
    char hex[65];
    for(size_t i=0;i<n;i++)snprintf(hex+2*i,3,"%02x",((const uint8_t *)raw)[i]);
    int fd=open("/dev/kmsg",O_WRONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
    if(fd>=0){dprintf(fd,"<6>BV2 L2 %s=%s\n",label,hex);close(fd);}
}

/* Legacy STA1 signs the field in the packet. Deferred export signs it in
 * the same-boot archive manifest, after the unmodified station exchange. */
static int ro_observe(uint8_t field[32])
{
    struct ro_result r={.status=ETIMEDOUT};
    uint64_t end=now_ms()+12000;
#ifndef L2_DEFERRED
    if(end>95000)end=95000;
#endif
    int pair[2];
    if(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair))return EIO;
    pid_t parent=getpid(),pid=fork();
    if(!pid){
        close(pair[0]);
        if(prctl(PR_SET_PDEATHSIG,SIGKILL)||getppid()!=parent)_exit(1);
        struct ro_result v={0};
        v.status=ro_probe(&v);
        _exit(send(pair[1],&v,sizeof v,MSG_NOSIGNAL)==sizeof v?0:1);
    }
    close(pair[1]);
    int st;
    if(pid>0){
        while(now_ms()<end){
            pid_t ret=waitpid(pid,&st,WNOHANG);
            if(ret==pid){
                pid=-1;
                if(!st && recv(pair[0],&r,sizeof r,MSG_DONTWAIT)!=sizeof r)r.status=EIO;
                break;
            }
            if(ret<0)break;
            usleep(20000);
        }
        if(pid>0)kill(pid,SIGKILL);
    }
    close(pair[0]);
    L2_STEP("counts");
    if(!ro_counts(&r)){
        memset(r.counters,255,sizeof r.counters);
        if(!r.status)r.status=ENODATA;
    }
    if(!r.status && (!r.released || r.counters[0] || !r.counters[1] || r.counters[2]))
        r.status=EPROTO;
    uint32_t *c=r.counters;
    if(!r.status && (c[3]>=65535 || c[4]>=65535))r.status=EOVERFLOW;
    acm_note("l2-status",r.status);acm_note("l2-release",r.released);
    acm_note("l2-writes",c[0]);acm_note("l2-scsi",c[1]);acm_note("l2-scsi-denied",c[2]);
    acm_note("l2-query",c[3]);acm_note("l2-query-denied",c[4]);
    acm_note("l2-blocks",r.blocks);acm_note("l2-free-blocks",r.free_blocks);
    acm_note("l2-inodes",r.files);acm_note("l2-free-inodes",r.free_files);
    ro_hex("fs",&r.blocks,32);
    ro_hex("os-release",r.hash[0],32);
    ro_hex("dpkg-status",r.hash[1],32);
    ro_hex("dpkg",r.hash[2],32);
    uint8_t input[32+sizeof r],digest[32];
    memcpy(input,field,32);
    memcpy(input+32,&r,sizeof r);
    ro_hex("salt",field,32);
    apt_sha(input,sizeof input,digest);
    field[0]='R';field[1]='1';field[2]=r.status;field[3]=r.released;
    apt_w32(field+4,c[1]);
    unsigned indices[]={0,2,3,4};
    for(unsigned i=0;i<4;i++){
        uint32_t v=c[indices[i]];
        if(v>=65535)v=65535;
        field[8+i*2]=v>>8;field[9+i*2]=v;
    }
    memcpy(field+16,digest,16);
    ro_hex("signed-field",field,32);
    return r.status;
}
