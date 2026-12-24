/* Read exactly one boot-archive setting in PID 1 before the guardian fork.
 * The short bound remains in force on any read or format failure. */
#include "rdx_bounds.h"
static unsigned service_seconds=1800;
static int k_profile(const char *path)
{
    char token[8]={0};
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    ssize_t n=fd<0 ? -1 : read(fd,token,sizeof token);
    if (fd>=0 && close(fd)) n=-1;
    if (n==5 && !memcmp(token,"1800\n",5)) return 1;
    if (n==6 && !memcmp(token,"21600\n",6)) {
        service_seconds=21600;
        return 1;
    }
    dprintf(2,"K check=service_seconds value=invalid bytes=%zd limit=1800|21600\n",n);
    return 0;
}

#define K_BOUND(extra) ((service_seconds+(extra))*1000ULL)

/* Address-free diagnostics only. No physical reads, feeds or admission.
 * The DT uses 2 address and 2 size cells. iomem endpoints are inclusive. */
static void k_reservation(const char *reg, const char *iomem)
{
    uint64_t pair[2];
    int fd=open(reg,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    unsigned char bytes[sizeof pair+1];
    ssize_t n=fd<0 ? -1 : read(fd,bytes,sizeof bytes);
    if (fd>=0) close(fd);
    int node=n==sizeof pair;
    uint64_t base=0, size=0;
    if (node) {
        memcpy(pair,bytes,sizeof pair);
        base=be64toh(pair[0]);
        size=be64toh(pair[1]);
    }
    int seen=0, overlaps=0, bad=0;
    FILE *f=fopen(iomem,"re");
    if (f) {
        char row[512];
        while (fgets(row,sizeof row,f)) {
            unsigned long long a,b;
            int pos=0;
            if (!strchr(row,'\n') || sscanf(row," %llx-%llx : %n",&a,&b,&pos)!=2 ||
                !pos || b<a) { bad=1; break; }
            if (strcmp(row+pos,"System RAM\n")) continue;
            if (!b) bad=1; /* hidden endpoints cannot establish absence */
            seen++;
            if (a<K_RDX_END && b>=K_RDX_START) overlaps=1;
        }
        if (ferror(f) || !feof(f)) bad=1;
        fclose(f);
    }
    int ram=bad || !seen ? -1 : overlaps;
    int match=node && base==K_RDX_START && size==K_RDX_END-K_RDX_START;
    char msg[100];
    snprintf(msg,sizeof msg,"check=RDX node=%d size_kib=%llu match=%d in_ram=%d limit=1/177152/1/0 value",
             node,(unsigned long long)(size>>10),match,ram);
    acm_note(msg,match && ram==0);
}
