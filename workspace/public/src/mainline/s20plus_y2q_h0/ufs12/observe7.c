// SPDX-License-Identifier: GPL-2.0-only
/* Fixed observations in the Debian RAM root. No filesystem or disk write
 * access. Only result files under the root-owned runtime tmpfs are created. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/fs.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define CHUNK (128U * 1024)
#ifdef U8
#define CHUNKS 8192
#else
#define CHUNKS 1024
#endif
static FILE *out;
static int disk;
#ifdef U9
#define READERS 32
#else
#define READERS 4
#endif
static unsigned char buffers[READERS][CHUNK] __attribute__((aligned(4096)));
static atomic_uint next, completed;
static atomic_int failed;
static atomic_ulong last_read;

static int ro(const char *name, uint64_t *bytes)
{
    char path[80];
    int flag = 0, size = 0;
    struct stat st;
    snprintf(path,sizeof(path),"/dev/%s",name);
    int fd = open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_DIRECT);
    if (fd < 0) {
#ifdef U8
        fprintf(out,"refuse=open measured=%d limit=0\n",errno);
#endif
        return -1;
    }
#ifdef U8
    *bytes = 0;
#endif
    if (fstat(fd,&st) || !S_ISBLK(st.st_mode) || ioctl(fd,BLKROGET,&flag) ||
        flag != 1 || ioctl(fd,BLKSSZGET,&size) || size != 4096 ||
        ioctl(fd,BLKGETSIZE64,bytes) || *bytes < 4096 || *bytes % 4096) {
#ifdef U8
        fprintf(out,"refuse=block measured=ro%d/size%d/bytes%lu limit=ro1/size4096/aligned_4096_minimum4096\n",
                flag,size,*bytes);
#endif
        close(fd);
        return -1;
    }
    return fd;
}

static const char *identify(const unsigned char *p)
{
    if (!memcmp(p+1024,"\x10\x20\xf5\xf2",4)) return "f2fs";
    if (!memcmp(p+1024,"\xe2\xe1\xf5\xe0",4)) return "erofs";
    if (!memcmp(p+1080,"\x53\xef",2))
        return p[1120]&0x40 ? "ext4" : "ext-family";
    if (!memcmp(p,"hsqs",4)) return "squashfs";
    if (!memcmp(p,"XFSB",4)) return "xfs";
    if (!memcmp(p,"ANDROID!",8)) return "android-boot";
    if (!memcmp(p,"VNDRBOOT",8)) return "vendor-boot";
    if (!memcmp(p,"AVB0",4)) return "avb";
    if (!memcmp(p,"LUKS\xba\xbe",6)) return "luks";
    if (!memcmp(p+4086,"SWAPSPACE2",10)) return "swap";
    if (p[510]==0x55 && p[511]==0xaa &&
        (!memcmp(p+54,"FAT",3) || !memcmp(p+82,"FAT",3))) return "vfat";
    return "unknown";
}

static int inventory(int probe)
{
    static const uint64_t sizes[] = {62458880,2048,2048,15360};
    for (unsigned i = 0; i < 4; i++) {
        unsigned parts = 0;
        for (unsigned part = 0; part <= 128; part++) {
            char name[24], path[96];
            uint64_t bytes;
            if (!part) snprintf(name,sizeof(name),"sd%c",'a'+i);
            else snprintf(name,sizeof(name),"sd%c%u",'a'+i,part);
            snprintf(path,sizeof(path),"/sys/class/block/%s",name);
            if (part && access(path,F_OK)) {
                if (errno!=ENOENT) return 2;
                continue;
            }
            int fd = ro(name,&bytes);
            if (fd < 0) return 3;
            if (!part && bytes/4096 != sizes[i]) {
#ifdef U8
                fprintf(out,"refuse=blocks measured=%lu limit=%lu\n",bytes/4096,sizes[i]);
#endif
                return 3;
            }
            if (!part) {
                snprintf(path,sizeof(path),"/sys/class/block/%s/device",name);
                char *real = realpath(path,NULL);
                if (!real || !strrchr(real,':') || atoi(strrchr(real,':')+1) != (int)i)
                    return 4;
                free(real);
                if (!probe) fprintf(out,"disk=%s lu=%u ro=1 bytes=%lu\n",name,i,bytes);
            } else if (!probe) {
                snprintf(path,sizeof(path),"/sys/class/block/%s/start",name);
                unsigned long start;
                FILE *f = fopen(path,"r");
                if (!f || fscanf(f,"%lu",&start)!=1) return 5;
                fclose(f);
                fprintf(out,"part=%s start512=%lu bytes=%lu ro=1\n",name,start,bytes);
            } else {
                if (pread(fd,buffers[0],4096,0) != 4096) return 6;
                fprintf(out,"probe=%s type=%s\n",name,identify(buffers[0]));
            }
            if (part) parts++;
            close(fd);
        }
        if (!parts) return 7;
        fprintf(out,"lu=%u partitions=%u\n",i,parts);
    }
    return 0;
}

static uint64_t now_ns(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC,&ts)) _exit(20);
    return ts.tv_sec*1000000000ULL + ts.tv_nsec;
}

struct counters { uint64_t total, busy; };
static int sample(struct counters *v, int *peak)
{
    unsigned long t[8];
    FILE *f = fopen("/proc/stat","r");
    if (!f || fscanf(f,"cpu %lu %lu %lu %lu %lu %lu %lu %lu",
                     t,t+1,t+2,t+3,t+4,t+5,t+6,t+7)!=8) return -1;
    fclose(f);
    v->total = 0;
    for (int i=0;i<8;i++) v->total += t[i];
    v->busy = v->total-t[3]-t[4];
    *peak = -100000;
    int found = 0;
    for (int i=0;i<64 && found<14;i++) {
        char path[100], type[64];
        int mc;
        snprintf(path,sizeof(path),"/sys/class/thermal/thermal_zone%d/type",i);
        f = fopen(path,"r");
        if (!f) continue;
        int ok = fscanf(f,"%63s",type)==1 && !strncmp(type,"y2q-tsens0-",11);
        fclose(f);
        if (!ok) continue;
        snprintf(path,sizeof(path),"/sys/class/thermal/thermal_zone%d/temp",i);
        f = fopen(path,"r");
        if (!f || fscanf(f,"%d",&mc)!=1) return -1;
        fclose(f);
        if (mc > *peak) *peak = mc;
        found++;
    }
    return found == 14 ? 0 : -1;
}

#ifdef U9
#include "bench9.inc"
#elif defined(U8)
#include "bench8.inc"
#else
static void *reader(void *arg)
{
    while (!atomic_load(&failed)) {
        unsigned i = atomic_fetch_add(&next,1);
        if (i >= CHUNKS) break;
        if (pread(disk,buffers[(uintptr_t)arg],CHUNK,(off_t)i*CHUNK)!=CHUNK) {
            atomic_store(&failed,1);
            break;
        }
        uint64_t end = now_ns(), prev = atomic_load(&last_read);
        while (end > prev && !atomic_compare_exchange_weak(&last_read,&prev,end)) {}
        atomic_fetch_add(&completed,1);
    }
    return NULL;
}

static int benchmark(unsigned depth)
{
    pthread_t jobs[4];
    uint64_t bytes, start, us;
    struct counters before, after;
    int initial, temp, peak, samples = 0;
    disk = ro("sda",&bytes);
    if (disk < 0 || bytes != 62458880ULL*4096 || sample(&before,&initial)) return 8;
    peak = initial;
    start = now_ns();
    for (unsigned i=0;i<depth;i++)
        if (pthread_create(jobs+i,NULL,reader,(void *)(uintptr_t)i)) return 9;
    do {
        if (sample(&after,&temp)) { atomic_store(&failed,1); break; }
        if (temp>peak) peak = temp;
        samples++;
        usleep(10000);
    } while (atomic_load(&completed)!=CHUNKS && !atomic_load(&failed));
    for (unsigned i=0;i<depth;i++) pthread_join(jobs[i],NULL);
    us = (atomic_load(&last_read)-start)/1000;
    if (atomic_load(&failed) || atomic_load(&completed)!=CHUNKS || !us ||
        sample(&after,&temp) || after.total <= before.total || after.busy < before.busy)
        return 10;
    if (temp>peak) peak=temp;
    fprintf(out,"bench=qd%u bytes=%u elapsed_us=%lu MiB_s=%.2f cpu_pct=%.1f start_mC=%d peak_mC=%d end_mC=%d samples=%d\n",
            depth,CHUNK*CHUNKS,us,128000000.0/us,
            100.0*(after.busy-before.busy)/(after.total-before.total),initial,peak,temp,samples);
    close(disk);
    return 0;
}

#endif

#ifdef U7_VM
/* Built only into the QEMU overlay. No write test exists in the AP. */
static int denials(void)
{
    uint64_t bytes;
    int fd = ro("sda",&bytes);
    unsigned long zero[2] = {0,4096};
    unsigned codes[] = {BLKROSET,BLKFLSBUF,BLKDISCARD,BLKSECDISCARD,BLKZEROOUT,
                        0x2285,0x5382,1,0x2284,BLKRRPART};
    if (fd < 0 || open("/dev/sda",O_RDWR|O_CLOEXEC)>=0) return 31;
    for (unsigned i=0;i<sizeof(codes)/sizeof(*codes);i++)
        if (ioctl(fd,codes[i],zero)!=-1 || errno!=EPERM) return 32;
    if (pwrite(fd,buffers[0],4096,0)!=-1 || errno!=EBADF) return 33;
    close(fd);
    if (!access("/dev/sg0",F_OK) || !access("/sys/class/bsg",F_OK) ||
        !access("/sys/class/scsi_host/host0/scan",F_OK)) return 34;
    fprintf(out,"denied=10-ioctls open-rw pwrite no-sg-bsg-scan\n");
    return 0;
}
#endif

int main(int argc, char **argv)
{
    if (argc!=2 || geteuid()!=0) return 1;

#ifdef U9
    int job = index9(argv[1]);
#else
    int job = !strcmp(argv[1],"partitions") ? 0 : !strcmp(argv[1],"identify") ? 1 :
              !strcmp(argv[1],"qd1") ? 2 : !strcmp(argv[1],"qd4") ? 3 : -1;
#endif
    if (job<0) return 1;
    char path[64];
#ifdef U8
    if (job < 2) alarm(90);
#ifdef U9
    snprintf(path,sizeof(path),"/run/u9-%s",argv[1]);
#else
    snprintf(path,sizeof(path),"/run/u8-%s",argv[1]);
#endif
#else
    alarm(90);
    snprintf(path,sizeof(path),"/run/u7-%s",argv[1]);
#endif
    int fd = open(path,O_CREAT|O_EXCL|O_WRONLY|O_NOFOLLOW,0600);
    if (fd < 0 || !(out = fdopen(fd,"w"))) return 1;
#ifdef U9
    int rc = job < 2 ? inventory(job) : bench9(job);
#else
    int rc = job < 2 ? inventory(job) : benchmark(job==2 ? 1 : 4);
#endif
#ifdef U7_VM
    if (!job && !rc) rc = denials();
#endif
#ifdef U8
    if (rc) fprintf(out,"refuse=%s measured=%d limit=0 errno=%d\n",argv[1],rc,errno);
#endif
    fprintf(out,"result=%s rc=%d\n",argv[1],rc);
    if (fflush(out) || fchmod(fd,0444) || fclose(out)) return 1;
    return rc;
}
