/* Included before the route exchange. The coordinator alone carries this
 * process-local capability. A rescue boot never opens either permit listener. */
static int trial_route;
static void trial_log(const char *event, long long value, long long limit)
{
    char msg[170];
    int n=snprintf(msg,sizeof msg,"TRIAL check=%s value=%lld limit=%lld ms=%llu\n",
                   event,value,limit,(unsigned long long)now_ms());
    if (n<=0 || n>=(int)sizeof msg) return;
#ifdef STATION_VM
    ssize_t wrote=write(2,msg,n); (void)wrote;
#else
    int fd=open("/dev/kmsg",O_WRONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
    if (fd>=0) { ssize_t wrote=write(fd,msg,n); (void)wrote; close(fd); }
#endif
}

#ifndef STATION_VM
/* The donor already authenticates the DT phandle, one-byte reg, bits 1..7
 * and driver before arm. Compare OF node identity. Never walk raw banks or
 * read a PMIC fault FIFO. The selector may already have been consumed. */
static int selector(void)
{
    struct stat want,got;
    if (stat(TRIAL_PROVIDER,&want)) return -errno;
    DIR *list=opendir("/sys/bus/nvmem/devices");
    if (!list) return -errno;
    struct dirent *entry;
    int answer=-ENODEV;
    while ((entry=readdir(list))) {
        if (strncmp(entry->d_name,"spmi_sdam",9)) continue;
        int d=openat(dirfd(list),entry->d_name,O_DIRECTORY|O_RDONLY|O_CLOEXEC);
        if (d<0) continue;
        if (fstatat(d,"of_node",&got,0) || got.st_dev!=want.st_dev || got.st_ino!=want.st_ino) {
            close(d); continue;
        }
        int fd=openat(d,"nvmem",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
        answer=-errno;
        if (fd>=0) {
            unsigned char v;
            ssize_t n=pread(fd,&v,1,72);
            answer=n==1 ? (v>>1) : n<0 ? -errno : -EIO;
            close(fd);
        }
        close(d);
        break;
    }
    closedir(list);
    return answer;
}
#endif

static void trial_boot(void)
{
    unsigned char id[37], hash[32];
    if (!fixed_bytes("/proc/sys/kernel/random/boot_id",id,sizeof id)) {
        apt_sha(id,36,hash);
        /* Private log correlation, never a permission or a substitute for STA1. */
        trial_log("boot_tag",((unsigned)hash[0]<<24)|((unsigned)hash[1]<<16)|
                  ((unsigned)hash[2]<<8)|hash[3],UINT32_MAX);
    } else trial_log("boot_id_bytes",-1,37);
#ifndef STATION_VM
    int v=selector();
    trial_log(v<0?"selector_errno":"selector",v<0?-v:v,v<0?0:127);
#endif
}
