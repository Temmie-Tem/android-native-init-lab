/* SPDX-License-Identifier: GPL-2.0-only
 * QEMU /init for S2. Single syscall owner, one boot per phase, no station.
 * Only synthetic identities and data. Not an entry point for a handset.
 */
#define _GNU_SOURCE
#include "s2_stage.c"
#include <sys/reboot.h>
#include <sys/syscall.h>
#define CONTROL "/sys/module/g0q_ml030/parameters/window"

static int disk,part;
static void need(int ok, const char *why)
{
    if (!ok) {
        dprintf(1,"L2 FAIL %s errno=%d\n",why,errno);
        _exit(1);
    }
}

static void load(const char *path, void *buf, size_t size)
{
    int fd=open(path,O_RDONLY);
    need(fd>=0 && read(fd,buf,size)==(ssize_t)size && !close(fd),path);
}

static int command(const char *s)
{
    int fd=open(CONTROL,O_WRONLY);
    if (fd<0) return -1;
    ssize_t n=write(fd,s,strlen(s));
    return close(fd) || n!=(ssize_t)strlen(s);
}

static int select_partition(void) { return 0; }

static int window(int stage)
{
    char cmd[64];
    if (stage==L2_RESERVE) return command("reserve");
    int ro=stage==L2_END;
    snprintf(cmd,sizeof cmd,"begin %d %d",disk,part);
    int rc=command(ro?"end":cmd);
    if (!ro && rc) return -1;
    return ioctl(disk,BLKROSET,&ro) || rc;
}

static void module(const char *path)
{
    int fd=open(path,O_RDONLY);
    need(fd>=0 && !syscall(SYS_finit_module,fd,"",0) && !close(fd),path);
}

int main(void)
{
    static struct l2_plan p;
    static _Alignas(4096) unsigned char test[8192];
    struct stat st;
    int ro=1,rc;
    char mode, counts[128]={0};
    need(getpid()==1 && !mount("devtmpfs","/dev","devtmpfs",0,NULL) &&
         !mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL),"RAM");
    int tty=open("/dev/ttyAMA0",O_RDWR);
    need(tty>=0 && dup2(tty,1)==1,"console");
    module("/sd_mod.ko");
    module("/g0q_ml030.ko");
    for (int i=0;i<500 && access("/dev/sda41",F_OK);i++) usleep(10000);
    disk=open("/dev/sda",O_RDONLY|O_DIRECT);
    need(disk>=0 && !ioctl(disk,BLKROSET,&ro) && !fstat(disk,&st),"LU0");
    p.lu0=st.st_rdev;
    part=open("/dev/sda41",O_RDONLY|O_DIRECT);
    need(part>=0 && !fstat(part,&st),"part");
    p.part=st.st_rdev;
    load("/mode",&mode,1);
    load("/pair",p.gpt,sizeof p.gpt);
    load("/first",p.first,sizeof p.first);
    load("/uuid",p.uuid,sizeof p.uuid);
    load("/journal",&p.journal_lba,8);
    load("/itable",&p.itable,8);
    load("/inode8",p.inode8,sizeof p.inode8);
    load("/leaf",p.leaf,sizeof p.leaf);
    load("/dir",&p.lib_ino,8);
    load("/nonce",p.nonce,64);
    p.select_partition=select_partition;
    p.window=window;
    if (mode=='W' || mode=='V' || mode=='M') {
        struct s2_receipt prior={.lib=p.lib_ino},post;
        load("/map",prior.map,32);
        if (mode=='V') p.window=NULL;
        if (mode=='M') prior.map[0]^=1;
        rc=s2_stage(mode=='V'?L2_VERIFY:L2_CREATE,disk,part,&p,&prior,&post);
        if (mode=='W') need(window(L2_BEGIN)!=0,"reopen admitted");
        if (!rc) {
            char hex[65];
            for(int i=0;i<32;i++) snprintf(hex+2*i,3,"%02x",post.map[i]);
            dprintf(1,"S2 post %s\n",hex);
        }
    } else if (mode=='D') {
        need(!l2_identity(disk,part,&p) && window(L2_BEGIN)!=0,"wrong media accepted");
        rc=ESTALE;
    } else {
        need(l2_identity(disk,part,&p) && l2_clean(part,&p,1) && !window(L2_BEGIN),"test window");
        memset(test,0x57,sizeof test);
        if (strchr("GPXT",mode)) {
            if (mode=='X' || mode=='T') need(!command((char[]){mode,0}),"fault");
            int fd=open(strchr("XT",mode)?"/dev/sda41":"/dev/sda",O_WRONLY|O_DIRECT);
            off_t offset=mode=='P' ? FS1_FIRST_LBA*4096 : 0;
            need(fd>=0 && pwrite(fd,test,mode=='X'?8192:4096,offset)<0 && !close(fd),"forbidden write");
        } else {
            need(!command((char[]){mode,0}),"SCSI refusal");
        }
        need(window(L2_END)!=0,"false clean release");
        rc=EPERM;
    }
    int fd=open(CONTROL,O_RDONLY);
    if (mode=='V') {
        need(fd<0 && errno==ENOENT,"write window on verifier");
        strcpy(counts,"closed\n");
    } else need(fd>=0 && read(fd,counts,sizeof counts-1)>0 && !close(fd),"counts");
    need(!stat(L2_ROOT,&st) && st.st_dev!=p.part && !ioctl(part,BLKROGET,&ro) && ro &&
         !close(part) && !close(disk),"release");
    dprintf(1,"L2 done %d %s",rc,counts);
    reboot(RB_POWER_OFF);
    return 1;
}
