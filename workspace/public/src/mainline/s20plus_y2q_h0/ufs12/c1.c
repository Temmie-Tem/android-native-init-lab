// SPDX-License-Identifier: GPL-2.0-only
/* C1. Fixed U7w read-only RAM jobs. All offsets below are partition-relative.
 * Decode only the outer headers, checkpoint metadata and SIT, never filenames,
 * inode records, data or keys. The only output file is a root-owned RAM receipt. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <linux/fs.h>
#include <linux/if_alg.h>
#include <math.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

enum { MAX_PAGES_SIT = 4096, B = 4096, SEG = 512, SIT = 74, PER = B/SIT, JOURNAL = B-512*7-5,
       NEED = 12*1024*1024/4, MAX_SEGS = 59443679/SEG,
       UMOUNT = 1, COMPACT = 4, LARGE_NAT = 1024 };
typedef unsigned char byte;
typedef uint32_t u32;
typedef uint64_t u64;
static int disk=-1;
static FILE *out;
static u64 capacity, reads;
static byte buf[32*B] __attribute__((aligned(B)));
static byte sb[2][B] __attribute__((aligned(B)));
#ifndef C1_FIXTURE
static const char *const jobs[] = {"superblocks", "checkpoints", "space"};
#endif

static u32 le16(const byte *p) { return p[0] | (u32)p[1]<<8; }
static u32 le32(const byte *p) { return le16(p) | le16(p+2)<<16; }
static u64 le64(const byte *p) { return le32(p) | (u64)le32(p+4)<<32; }

/* F2FS seeds CRC32-LE with its magic, without final inversion. */
static u32 crc(u32 state, const byte *p, size_t len)
{
    while (len--) {
        state ^= *p++;
        for (int i=0; i<8; i++)
            state = (state>>1) ^ ((state&1) ? 0xedb88320U : 0);
    }
    return state;
}

static int refuse(const char *check, u64 value, u64 limit)
{
    fprintf(out, "REFUSE check=%s measured=%" PRIu64 " limit=%" PRIu64 "\n",
            check, value, limit);
    return 1;
}
#define REQUIRE(cond, key, val, lim) do { if (!(cond)) return refuse(key,val,lim); } while (0)
/* A descriptive value outside what the decoder supports: log it with its
 * value and limit, skip the derived reads, and finish the stage normally. */
static int note(const char *check, u64 value, u64 limit)
{
    fprintf(out, "NOTE check=%s measured=%" PRIu64 " limit=%" PRIu64 "\n", check, value, limit);
    return 2;
}
#define EXPECT(cond, key, val, lim) do { if (!(cond)) return note(key,val,lim); } while (0)

static int load(u64 block, unsigned count, byte *target)
{
    REQUIRE(count && count<=32, "read_blocks_max", count, 32);
    REQUIRE(block+count<=capacity, "read_end_max", block+count, capacity);
    ssize_t n = pread(disk,target,count*B,(off_t)block*B);
    if (n<0) return refuse("pread_errno",errno,0);
    REQUIRE(n==count*B, "pread_bytes", n, count*B);
    reads += count;
    return 0;
}

static void digest(const byte *p)
{
    byte hash[32];
#ifdef C1_FIXTURE
    extern byte *SHA256(const byte *, size_t, byte *);
    if (!SHA256(p,B,hash)) { refuse("sha256",0,1); return; }
#else
    struct sockaddr_alg sa = {.salg_family=AF_ALG,.salg_type="hash",.salg_name="sha256"};
    int fd = socket(AF_ALG,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
    int op = fd<0 || bind(fd,(void *)&sa,sizeof(sa)) ? -1 : accept(fd,NULL,NULL);
    int ok = op>=0 && send(op,p,B,MSG_NOSIGNAL)==B && read(op,hash,32)==32;
    int err = errno;
    if (op>=0) close(op);
    if (fd>=0) close(fd);
    if (!ok) { refuse("sha256_errno",err,0); return; }
#endif
    fputs("layout sha256=",out);
    for (int i=0;i<32;i++) fprintf(out,"%02x",hash[i]);
    fputc('\n',out);
}

#ifndef C1_FIXTURE
static int geometry(void)
{
    struct stat st;
    int ro=0, unit=0;
    u64 bytes=0;
    disk=open("/dev/sda37",O_RDONLY|O_DIRECT|O_CLOEXEC|O_NOFOLLOW);
    if (disk<0 || fstat(disk,&st)) return refuse("partition_errno",errno,0);
    REQUIRE(S_ISBLK(st.st_mode),"block_device",0,1);
    if (ioctl(disk,BLKROGET,&ro) || ioctl(disk,BLKSSZGET,&unit) ||
        ioctl(disk,BLKGETSIZE64,&bytes)) return refuse("geometry_errno",errno,0);
    REQUIRE(ro==1,"read_only",ro,1);
    REQUIRE(unit==B,"logical_bytes",unit,B);
    REQUIRE(bytes==59443679ULL*B,"partition_bytes",bytes,59443679ULL*B);
    char path[128];
    snprintf(path,sizeof(path),"/sys/dev/block/%u:%u",major(st.st_rdev),minor(st.st_rdev));
    char *full=realpath(path,NULL);
    if (!full) return refuse("sysfs_errno",errno,0);
    const char *suffix="/block/sda/sda37";
    int bound=strlen(full)>=strlen(suffix) && !strcmp(full+strlen(full)-strlen(suffix),suffix);
    free(full);
    REQUIRE(bound,"held_partition",0,1);
    FILE *f=fopen("/sys/class/block/sda37/start","r");
    if (!f) return refuse("start_errno",errno,0);
    u64 start=0;
    int n=fscanf(f,"%" SCNu64,&start);
    fclose(f);
    REQUIRE(n==1,"start_fields",n,1);
    REQUIRE(start==24121344,"first_sector512",start,24121344);
    capacity=bytes/B;
    fprintf(out,"layout lu=0 slot=37 ro=1 first=%" PRIu64 " end=%" PRIu64
            " blocks=%" PRIu64 " sector_bytes=%d image_blocks=%d\n",
            start/8,start/8+capacity,capacity,unit,NEED);
    return 0;
}
#endif

struct volume {
    u32 feat, cp, sit, nat, ssa, main, nsit, nnat, segs, section, payload;
    u64 blocks;
};
static struct volume v;
static u32 entropy(const byte *p)
{
    unsigned freq[256]={};
    double h=0;
    for (int i=0;i<B;i++) freq[p[i]]++;
    for (int i=0;i<256;i++) if (freq[i]) {
        double f=(double)freq[i]/B;
        h-=f*log2(f);
    }
    return (u32)(1000*h+0.5);
}

static int headers(int print)
{
    if (load(0,2,(byte *)&sb)) return 1;
    int good=0, random_like=0, use=-1;
    for (int i=0;i<2;i++) {
        const byte *s=sb[i]+1024;
        int magic=le32(s)==0xf2f52010;
        u32 h=entropy(sb[i]);
        random_like+=h>=7900;
        if (print) {
            fprintf(out,"layout copy=%d magic=%d entropy_millibits=%u\n",i,magic,h);
            digest(sb[i]);
        }
        if (!magic) continue;
        u32 f=le32(s+2180);
        if (print) {
            fprintf(out,"layout major=%u minor=%u sector_log=%u sectors_per_block_log=%u "
                    "block_log=%u segment_log=%u segments_per_section=%u sections_per_zone=%u "
                    "blocks=%" PRIu64 " sections=%u segments=%u main_segments=%u main_first=%u\n",
                    le16(s+4),le16(s+6),le32(s+8),le32(s+12),le32(s+16),le32(s+20),
                    le32(s+24),le32(s+28),le64(s+36),le32(s+44),le32(s+48),le32(s+68),le32(s+92));
            fprintf(out,"layout features=%u encryption=%u extra_attr=%u project_quota=%u "
                    "quota_inode=%u verity=%u sb_crc=%u casefold=%u compression=%u "
                    "alias=%u packed_ssa=%u device_table=%d cp_payload=%u\n",
                    f,f&1,!!(f&8),!!(f&16),!!(f&128),!!(f&1024),!!(f&2048),!!(f&4096),
                    !!(f&8192),!!(f&32768),!!(f&65536),!!s[2201],le32(s+1664));
        }
        if (f&2048) {
            u32 want=crc(0xf2f52010,s,3068);
            if (le32(s+32)!=3068 || le32(s+3068)!=want) {
                /* A damaged copy: the other copy may still be good. */
                if (print) fprintf(out,"NOTE check=sb_crc copy=%d measured=%u limit=%u\n",
                                   i,le32(s+3068),want);
                continue;
            }
        }
        if (use<0) use=i;
        good++;
    }
    if (print) fprintf(out,"layout valid_copies=%d used_copy=%d\n",good,use);
    if (!good) {
        if (print) fprintf(out,"layout opaque=1 ciphertext_possible=%d\n",random_like==2);
        return 2; /* Descriptive result, no derived reads. */
    }
    const byte *s=sb[use]+1024;
    if (good==2) {
        int same=!memcmp(s,sb[1-use]+1024,3072);
        /* Version strings and vendor padding may differ. Compare addressing fields. */
        int geometry=!memcmp(s,sb[1-use]+1024,108) && !memcmp(s+1664,sb[1-use]+2688,4) &&
            !memcmp(s+2180,sb[1-use]+3204,4) && !memcmp(s+2201,sb[1-use]+3225,544);
        if (print) fprintf(out,"layout copies_equal=%d geometry_matches=%d\n",same,geometry);
        if (!geometry) fprintf(out,"NOTE check=geometry_matches measured=0 limit=1\n");
    }
    v=(struct volume){le32(s+2180),le32(s+76),le32(s+80),le32(s+84),
        le32(s+88),le32(s+92),le32(s+56),le32(s+60),le32(s+68),
        le32(s+24),le32(s+1664),le64(s+36)};
    /* Bounds first: nothing below may read past the volume or the partition. */
    EXPECT(le32(s+16)==12,"block_log",le32(s+16),12);
    EXPECT(le32(s+20)==9,"segment_log",le32(s+20),9);
    REQUIRE(v.blocks<=capacity,"volume_blocks_max",v.blocks,capacity);
    REQUIRE(v.segs>0 && v.segs<=MAX_SEGS,"main_segments_max",v.segs,MAX_SEGS);
    REQUIRE(v.section && v.section<=v.segs,"section_segments_max",v.section,v.segs);
    REQUIRE(v.payload<SEG-2,"cp_payload_max",v.payload,SEG-3);
    REQUIRE(v.nsit<=MAX_PAGES_SIT && v.nnat<=MAX_PAGES_SIT,"table_segments_max",v.nsit,MAX_PAGES_SIT);
    REQUIRE(v.main+(u64)v.segs*SEG<=v.blocks,"main_end_max",v.main+(u64)v.segs*SEG,v.blocks);
    /* Layout identity of the F2FS volume: the tables must follow each other. */
    EXPECT(v.cp>=2 && v.cp==le32(s+72),"checkpoint_start",v.cp,le32(s+72));
    EXPECT(v.sit==v.cp+2ULL*SEG,"sit_start",v.sit,v.cp+2ULL*SEG);
    EXPECT(v.nat==v.sit+(u64)v.nsit*SEG,"nat_start",v.nat,v.sit+(u64)v.nsit*SEG);
    EXPECT(v.ssa==v.nat+(u64)v.nnat*SEG,"ssa_start",v.ssa,v.nat+(u64)v.nnat*SEG);
    EXPECT(v.main==v.ssa+(u64)le32(s+64)*SEG,"main_start",v.main,v.ssa+(u64)le32(s+64)*SEG);
    if (s[2201] || (v.feat&32768))
        fprintf(out,"NOTE check=single_device measured=%d limit=0\n",!!s[2201]+!!(v.feat&32768));
    if (print) fprintf(out,"layout segment_bytes=%d section_blocks=%u tail_blocks=%" PRIu64
                       " cp_first=%u sit_first=%u nat_first=%u ssa_first=%u\n",
                       B*SEG,SEG*v.section,capacity-v.blocks,v.cp,v.sit,v.nat,v.ssa);
    return 0;
}

struct checkpoint {
    byte page[B] __attribute__((aligned(B)));
    u64 version, user, valid;
    u32 start, count, sum, flags, free, sit_bytes, nat_bytes;
};
static struct checkpoint cp[2];

/* A pack that fails any check is an invalid pack, not a failed run: the other
 * pack may be current. A read error is different and stops the stage (3). */
#define PACK(cond, key, val, lim) do { if (!(cond)) { \
    fprintf(out,"NOTE pack=%u check=%s measured=%" PRIu64 " limit=%" PRIu64 "\n", \
            i,key,(u64)(val),(u64)(lim)); return 1; } } while (0)
#define LOAD(block,count,target) do { if (load(block,count,target)) return 3; } while (0)

static int checksum(unsigned i, const byte *p)
{
    u32 pos=le32(p+164);
    PACK(pos>=192,"cp_crc_offset_min",pos,192);
    PACK(pos<=B-4,"cp_crc_offset_max",pos,B-4);
    /* The kernel validates the stored value over bytes 0..pos. mkfs and the
     * kernel also continue over the rest of the block when pos is below
     * 4092; accept either form and log which one matched. */
    u32 plain=crc(0xf2f52010,p,pos);
    u32 tail=crc(plain,p+pos+4,B-pos-4);
    PACK(le32(p+pos)==plain || le32(p+pos)==tail,"cp_crc",le32(p+pos),plain);
    return 0;
}

static int pack(unsigned i, int print)
{
    struct checkpoint *c=&cp[i];
    byte *p=c->page;
    c->start=v.cp+i*SEG;
    LOAD(c->start,1,p);
    if (print) { fprintf(out,"layout pack=%u first=%u\n",i,c->start); digest(p); }
    if (checksum(i,p)) return 1;
    c->count=le32(p+136);
    PACK(c->count>=2,"cp_blocks_min",c->count,2);
    PACK(c->count<=SEG,"cp_blocks_max",c->count,SEG);
    LOAD(c->start+c->count-1,1,buf);
    if (print) digest(buf);
    if (checksum(i,buf)) return 1;
    c->version=le64(p);
    PACK(c->version==le64(buf),"cp_end_version",le64(buf),c->version);
    c->user=le64(p+8);
    c->valid=le64(p+16);
    c->free=le32(p+32);
    c->flags=le32(p+132);
    c->sum=le32(p+140);
    c->sit_bytes=le32(p+156);
    c->nat_bytes=le32(p+160);
    PACK(c->user<=(u64)v.segs*SEG,"cp_user_max",c->user,(u64)v.segs*SEG);
    PACK(c->valid<=c->user,"cp_valid_max",c->valid,c->user);
    PACK(c->free<=v.segs,"cp_free_max",c->free,v.segs);
    if (print) fprintf(out,"layout pack=%u generation=%" PRIu64 " pack_blocks=%u flags=%u clean=%u "
            "disabled=%u quota_repair=%u fsck=%u user_blocks=%" PRIu64 " valid_blocks=%" PRIu64
            " slack_blocks=%" PRIu64 " free_segments=%u reserved_segments=%u "
            "overprovision_segments=%u nodes=%u inodes=%u sit_bitmap_bytes=%u nat_bitmap_bytes=%u\n",
            i,c->version,c->count,c->flags,!!(c->flags&1),!!(c->flags&4096),!!(c->flags&2048),
            !!(c->flags&16),c->user,c->valid,c->user-c->valid,c->free,
            le32(p+24),le32(p+28),le32(p+144),le32(p+148),c->sit_bytes,c->nat_bytes);
    return 0;
}

static int select_pack(int print, struct checkpoint **current)
{
    int a=pack(0,print), b=pack(1,print);
    if (a==3 || b==3) return 1;
    if (a && b) return note("valid_packs_min",0,1);
    int newer=a || (!b && (int64_t)(cp[1].version-cp[0].version)>0);
    *current=&cp[newer];
    if (print) {
        fprintf(out,"layout selected=%d valid_packs=%d\n",newer,2-!!a-!!b);
        if (!a && !b) {
            struct checkpoint *n=*current,*o=&cp[1-newer];
            fprintf(out,"layout generation_delta=%" PRIu64 " slack_delta=%" PRId64
                    " free_segments_delta=%d\n",n->version-o->version,
                    (int64_t)(n->user-n->valid)-(int64_t)(o->user-o->valid),
                    (int)n->free-(int)o->free);
        }
    }
    return 0;
}

/* The SIT, not a scan of the NAT or the data area, is the allocation map.
 * Only consume the bitmap prefix needed to cover the main segments. */
enum { MAX_PAGES=(MAX_SEGS+PER-1)/PER };
static byte versions[(MAX_PAGES+7)/8], used[MAX_SEGS], active[MAX_SEGS];
static u32 journal_keys[6];
static byte journal[6][SIT];
static unsigned journals, popcount_bad;
static u64 valid_blocks;

static int metadata(struct checkpoint *c, unsigned pages)
{
    EXPECT(!(v.feat&65536),"packed_summary_supported",1,0);
    EXPECT(!(v.nsit&1),"sit_pair_remainder",v.nsit&1,0);
    EXPECT(!(v.nnat&1),"nat_pair_remainder",v.nnat&1,0);
    EXPECT(c->sit_bytes==v.nsit*32,"sit_bitmap_bytes",c->sit_bytes,v.nsit*32);
    EXPECT(c->nat_bytes==v.nnat*32,"nat_bitmap_bytes",c->nat_bytes,v.nnat*32);
    EXPECT(pages<=c->sit_bytes*8,"sit_pages_max",pages,c->sit_bytes*8);
    EXPECT(c->sum>=1+v.payload,"summary_first_min",c->sum,1+v.payload);
    EXPECT(c->sum<c->count-1,"summary_first_max",c->sum,c->count-2);
    unsigned off=c->flags&LARGE_NAT ? 196+c->nat_bytes : v.payload ? B : 192;
    REQUIRE((u64)off+c->sit_bytes<=(1+v.payload)*B,"sit_bitmap_end_max",
            (u64)off+c->sit_bytes,(1+v.payload)*B);
    unsigned bytes=(pages+7)/8;
    if (load(c->start+off/B,1+(off%B+bytes-1)/B,buf)) return 1;
    memcpy(versions,buf+off%B,bytes);
    unsigned summary=c->sum, pos=JOURNAL;
    if (!(c->flags&COMPACT)) {
        unsigned n=(c->flags&UMOUNT) ? 6 : 3;
        EXPECT(c->count>=1+n+c->sum,"summary_pack_min",c->count,1+n+c->sum);
        summary=c->count-1-n+2; /* COLD_DATA */
        pos=512*7;
    }
    if (load(c->start+summary,1,buf)) return 1;
    journals=le16(buf+pos);
    REQUIRE(journals<=6,"sit_journal_max",journals,6);
    for (unsigned j=0;j<journals;j++) {
        const byte *entry=buf+pos+2+j*(SIT+4);
        journal_keys[j]=le32(entry);
        REQUIRE(journal_keys[j]<v.segs,"journal_segment_max",journal_keys[j],v.segs-1);
        memcpy(journal[j],entry+4,SIT);
    }
    for (unsigned i=0;i<3;i++) {
        u32 node=le32(c->page+36+4*i), data=le32(c->page+84+4*i);
        REQUIRE(node<v.segs,"current_node_max",node,v.segs-1);
        REQUIRE(data<v.segs,"current_data_max",data,v.segs-1);
        active[node]=active[data]=1;
    }
    fprintf(out,"layout compact=%d journal_entries=%u sit_pages=%u\n",
            !!(c->flags&COMPACT),journals,pages);
    return 0;
}

static unsigned bank(unsigned page)
{
    return (versions[page/8]>>(7-page%8))&1;
}

static int scan(unsigned pages)
{
    unsigned changed=0;
    for (unsigned i=0;i<pages;) {
        unsigned n=1;
        while (n<32 && i+n<pages && bank(i)==bank(i+n)) n++;
        u64 pos=v.sit+i+(u64)bank(i)*(v.nsit/2)*SEG;
        if (load(pos,n,buf)) return 1;
        for (unsigned j=0;j<n;j++) {
            for (unsigned k=0;k<PER;k++) {
                unsigned index=(i+j)*PER+k;
                if (index>=v.segs) break;
                const byte *entry=buf+j*B+k*SIT;
                for (unsigned m=0;m<journals;m++)
                    if (journal_keys[m]==index) entry=journal[m];
                unsigned valid=le16(entry)&1023, bits=0;
                for (unsigned z=2;z<66;z++) bits+=__builtin_popcount(entry[z]);
                popcount_bad+=bits!=valid;
                valid_blocks+=valid;
                used[index]=valid!=0;
            }
        }
        changed+=bank(i)*n;
        i+=n;
    }
    fprintf(out,"layout second_bank_pages=%u sit_valid_blocks=%" PRIu64 " popcount_mismatch=%u\n",
            changed,valid_blocks,popcount_bad);
    if (popcount_bad) fprintf(out,"NOTE check=sit_popcount measured=%u limit=0\n",popcount_bad);
    return 0;
}

struct extent { unsigned first, count; };
static struct extent top[3];
static void keep(unsigned end, unsigned count)
{
    struct extent e={end-count,count};
    for (int i=0;i<3;i++) {
        if (e.count>top[i].count) {
            struct extent tmp=top[i];
            top[i]=e;
            e=tmp;
        }
    }
}

static int space(struct checkpoint *c)
{
    unsigned pages=(v.segs+PER-1)/PER;
    int rc=metadata(c,pages);
    if (rc) return rc;
    if (scan(pages)) return 1;
    if (valid_blocks!=c->valid)
        fprintf(out,"NOTE check=sit_valid_total measured=%" PRIu64 " limit=%" PRIu64 "\n",valid_blocks,c->valid);
    unsigned empty=0, idle=0, whole=0, run=0;
    for (unsigned start=0;start<v.segs;start+=v.section) {
        int free_section=start+v.section<=v.segs;
        for (unsigned j=start;j<start+v.section && j<v.segs;j++) {
            empty+=!used[j];
            idle+=!used[j] && !active[j];
            if (used[j] || active[j]) free_section=0;
        }
        if (free_section) {
            whole++;
            run+=v.section;
        } else {
            keep(start,run);
            run=0;
        }
    }
    keep(v.segs,run);
    u64 unit=(u64)v.section*SEG;
    fprintf(out,"layout empty_segments=%u idle_segments=%u cp_free_segments=%u "
            "idle_sections=%u idle_blocks=%" PRIu64 " image_sections=%" PRIu64
            " nominal_fit=%d free_count_matches=%d\n",empty,idle,c->free,whole,
            whole*unit,(NEED+unit-1)/unit,whole*unit>=NEED,idle==c->free);
    {
        /* Free space in GiB-sized terms, and what a 12 GiB image would leave. */
        fprintf(out,"layout need_blocks=%d idle_sections_blocks=%" PRIu64 " spare_after_image_blocks=%" PRId64
                " main_blocks=%" PRIu64 " valid_percent_x100=%" PRIu64 " section_aligned_runs_top=%" PRIu64 "\n",
                NEED,whole*unit,(int64_t)(whole*unit)-NEED,(u64)v.segs*SEG,
                (u64)c->valid*10000/((u64)v.segs*SEG),(u64)top[0].count*SEG);
    }
    for (int i=0;i<3 && top[i].count;i++) {
        u64 start=v.main+(u64)top[i].first*SEG, len=(u64)top[i].count*SEG;
        fprintf(out,"layout rank=%d relative_first=%" PRIu64 " relative_end=%" PRIu64
                " blocks=%" PRIu64 " single_run_fit=%d\n",i+1,start,start+len,len,len>=NEED);
    }
    return 0;
}

static int observe(int job)
{
    int rc=headers(job==0);
    if (rc==2) return 0;
    if (rc==1 || job==0) return rc;
    struct checkpoint *newest=NULL;
    rc=select_pack(job==1,&newest);
    if (rc) return rc==2 ? 0 : 1;
    if (job!=2) return 0;
    rc=space(newest);
    return rc==2 ? 0 : rc;
}

#ifndef C1_FIXTURE
static void timed_out(int sig)
{
    (void)sig;
    static const char msg[]="REFUSE check=seconds measured=90 limit=90\n";
    int fd=fileno(out);
    (void)!write(fd,msg,sizeof(msg)-1);
    (void)fchmod(fd,0444);
    _exit(124);
}
#endif

int main(int argc, char **argv)
{
#ifdef C1_FIXTURE
    if (argc!=2) return 2;
    out=stdout;
    struct stat st;
    if (lstat(argv[1],&st) || !S_ISREG(st.st_mode)) return 2;
    disk=open(argv[1],O_RDONLY|O_NOFOLLOW);
    if (disk<0) return 2;
    capacity=st.st_size/B;
    for (int i=0;i<3;i++) if (observe(i)) return 1;
    return 0;
#else
    if (argc!=2 || geteuid()) return 2;
    int job=0;
    while (job<3 && strcmp(argv[1],jobs[job])) job++;
    if (job==3) return 2;
    char path[64];
    snprintf(path,sizeof(path),"/run/c1-%s",jobs[job]);
    int fd=open(path,O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW|O_WRONLY,0600);
    if (fd<0 || !(out=fdopen(fd,"w"))) return 3;
    setbuf(out,NULL);
    signal(SIGALRM,timed_out);
    alarm(90);
    int rc=geometry() || observe(job);
    alarm(0);
    if (disk>=0) close(disk);
    fprintf(out,"layout job=%d reads=%" PRIu64 " rc=%d\n",job,reads,rc);
    if (ferror(out) || fchmod(fd,0444) || fclose(out)) return 4;
    return rc;
#endif
}
