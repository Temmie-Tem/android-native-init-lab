// SPDX-License-Identifier: GPL-2.0-only
/* RAM results only. Hash across the reset using the kernel's SHA-256.
 * A failed or partial first pass cannot provide a reference. */
#include <linux/if_alg.h>
#include <sys/socket.h>

static const struct workload {
    const char *name;
    unsigned depth, bytes, limit, seconds;
} jobs[] = {
    {"partitions",0,0,0,0}, {"identify",0,0,0,0},
    {"seq1",1,CHUNK,8192,3}, {"seq8",8,CHUNK,8192,3}, {"seq32",32,CHUNK,8192,3},
    {"rand1",1,4096,65536,3}, {"rand8",8,4096,65536,3}, {"rand32",32,4096,65536,3},
    {"hash-before",1,CHUNK,2048,30}, {"hash-after",1,CHUNK,2048,30},
    {"sustain",8,CHUNK,1048576,60}
};
static struct workload job9;
static atomic_uint finished;
static uint64_t until_ns;
static int hashfd=-1;
static atomic_int io_error;
#ifdef U7_VM
static int delayed, corrupt;
#endif

static int index9(const char *name)
{
    for (unsigned i=0;i<sizeof(jobs)/sizeof(*jobs);i++)
        if (!strcmp(jobs[i].name,name)) return i;
    return -1;
}

static int refuse9(const char *name, long got, long want)
{
    fprintf(out,"refuse=%s measured=%ld limit=%ld errno=%d\n",name,got,want,errno);
    return 1;
}

static int init_hash(void)
{
    const struct sockaddr_alg addr={.salg_family=AF_ALG,.salg_type="hash",.salg_name="sha256"};
    int fd=socket(AF_ALG,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
    if (fd<0) return refuse9("hash_socket",errno,0);
    if (bind(fd,(const struct sockaddr *)&addr,sizeof(addr))) return refuse9("hash_bind",errno,0);
    hashfd=accept4(fd,NULL,NULL,SOCK_CLOEXEC);
    close(fd);
    return hashfd<0 ? refuse9("hash_accept",errno,0) : 0;
}

static int finish_hash(int before)
{
    unsigned char digest[32], reference[32];
    int n=read(hashfd,digest,32);
    if (n!=32) return refuse9("sha256_bytes",n,32);
    int fd=open("/run/.u9-sha256",O_NOFOLLOW|O_CLOEXEC|
                (before ? O_CREAT|O_EXCL|O_WRONLY : O_RDONLY),0600);
    if (fd<0) return refuse9("ram_reference",errno,0);
    n=before ? write(fd,digest,32) : read(fd,reference,32);
    if (n!=32 || close(fd)) return refuse9("reference_bytes",n,32);
#ifdef U7_VM
    if (corrupt && !before) digest[0]^=1;
#endif
    int match=before || !memcmp(digest,reference,32);
    fprintf(out,"digest=%s bytes=268435456 match=%d\n",job9.name,match);
    return match ? 0 : refuse9("sha256_match",0,1);
}

/* Reproducible scattered offsets with replacement over the same 1 GiB.
 * All readers share the index. No per-thread overlap in sequential passes. */
static uint32_t page9(uint32_t i)
{
    uint32_t v=i+0x9e3779b9U;
    v^=v>>16;
    v*=0x85ebca6bU;
    v^=v>>13;
    v*=0xc2b2ae35U;
    return (v^(v>>16)) & 262143;
}

static void *read9(void *arg)
{
    unsigned char *buf=buffers[(uintptr_t)arg];
    while (!atomic_load(&failed) && now_ns()<until_ns) {
        unsigned i=atomic_fetch_add(&next,1);
        if (i>=job9.limit) break;
        off_t pos=job9.bytes==4096 ? (off_t)page9(i)*4096 : (off_t)(i%8192)*CHUNK;
#ifdef U7_VM
        if (delayed) usleep(200000);
#endif
        ssize_t got=pread(disk,buf,job9.bytes,pos);
        if (got!=job9.bytes || (hashfd>=0 && send(hashfd,buf,CHUNK,MSG_MORE)!=CHUNK)) {
            atomic_store(&io_error,got<0 ? -errno : got==job9.bytes ? -EIO : (int)got);
            atomic_store(&failed,1);
            break;
        }
        uint64_t end=now_ns(), prev=atomic_load(&last_read);
        while (end>prev && !atomic_compare_exchange_weak(&last_read,&prev,end)) {}
        atomic_fetch_add(&completed,1);
    }
    atomic_fetch_add(&finished,1);
    return NULL;
}

static int bench9(int k)
{
    uint64_t start=now_ns(),size=0,us,bytes,last;
    int initial=-1,temp=-1,peak=-1,rc=0,samples=0;
    struct counters before={},after={};
    double busy=-1;
    pthread_t readers[READERS];
    unsigned made=0;
    job9=jobs[k];
#ifdef U7_VM
    char line[1024]={};
    FILE *f=fopen("/proc/cmdline","r");
    if (f) { if (!fgets(line,sizeof(line),f)) line[0]=0; fclose(f); }
    delayed=strstr(line,"testcase=slow-qd") && k==2;
    corrupt=strstr(line,"testcase=bad-digest")!=NULL;
    if (k!=8 && k!=9) job9.limit=512;
#endif
    disk=ro("sda",&size);
    if (disk<0) { rc=8; goto result; }
    if (size!=62458880ULL*4096) { rc=refuse9("capacity",size,62458880ULL*4096); goto result; }
    if (sample(&before,&initial)) { rc=refuse9("pre_sample",-1,0); goto result; }
    if ((k==8 || k==9) && init_hash()) { rc=12; goto result; }
    peak=initial;
    last=start=now_ns();
    until_ns=start+job9.seconds*1000000000ULL;
    for (;made<job9.depth;made++) {
        int err=pthread_create(readers+made,NULL,read9,(void *)(uintptr_t)made);
        if (err) { atomic_store(&failed,1); rc=refuse9("thread",err,0); break; }
    }
    do {
        if (sample(&after,&temp)) {
            atomic_store(&failed,1);
            rc=refuse9("sample",-1,0);
            break;
        }
        if (temp>peak) peak=temp;
        samples++;
        uint64_t now=now_ns();
        if (now-last>=1000000000ULL) {
            fprintf(out,"sample=%s ms=%lu reads=%u temp_mC=%d\n",
                    job9.name,(now-start)/1000000UL,atomic_load(&completed),temp);
            last=now;
        }
        usleep(20000);
    } while (atomic_load(&finished)<made);
    for (unsigned i=0;i<made;i++) pthread_join(readers[i],NULL);
    if (!rc && (atomic_load(&failed) || !atomic_load(&completed)))
        rc=refuse9("read_or_hash",atomic_load(&io_error),job9.bytes);
    if (!rc && hashfd>=0) {
        unsigned n=atomic_load(&completed);
        rc=n==2048 ? finish_hash(k==8) : refuse9("digest_chunks",n,2048);
    }
    if (sample(&after,&temp)) {
        rc=refuse9("end_sample",-1,0);
    } else {
        if (temp>peak) peak=temp;
        if (after.total>before.total && after.busy>=before.busy)
            busy=100.0*(after.busy-before.busy)/(after.total-before.total);
    }
result:
    us=((rc ? now_ns() : atomic_load(&last_read))-start)/1000;
    bytes=(uint64_t)atomic_load(&completed)*job9.bytes;
    fprintf(out,"bench=%s depth=%u block=%u bytes=%lu seconds=%.6f MiB_s=%.3f iops=%.1f "
            "cpu_pct=%.1f start_mC=%d peak_mC=%d end_mC=%d samples=%d stop=%s rc=%d\n",
            job9.name,job9.depth,job9.bytes,bytes,us/1e6,us ? bytes*1e6/1048576/us : 0.,
            us ? atomic_load(&completed)*1e6/us : 0.,busy,initial,peak,temp,samples,
            rc ? "error" : atomic_load(&completed)==job9.limit ? "bytes" : "time",rc);
    if (hashfd>=0) close(hashfd);
    if (disk>=0) close(disk);
    return rc;
}
