/* SPDX-License-Identifier: GPL-2.0-only
 * Only the isolated child sees this mount. All bindings come from the
 * sealed RAM image. The station never receives a write command.
 */
#include "pins.h"
#include "server_heat.h"
#include "storage_heat.h"
#define WINDOW PARAM "window"
struct s2_record {
    uint32_t version,writer,rc,phase;
    uint32_t sent,blocks,flushes,denied,pending,failed,refused;
    uint32_t queries,qdenied,reads,release,verified;
    uint64_t epoch,start,end,ino;
    uint8_t before[32],post[32],nonce[32],seed[32];
    uint32_t reason,detail,kernel,samples,pre_ro,rw_ro,end_ro,pass;
};
static struct s2_record proof;
static int fault(unsigned code, int err)
{
    if (!proof.reason) { proof.reason=code; proof.detail=err; }
    return err;
}

static int reject(unsigned code, int err)
{
    fault(code,err);
    return 0;
}

#include "observe.inc"
static int whole_fd,part_fd;
static struct l2_plan plan;

static int service_live(void)
{
    uint64_t health=life->health, cpu=life->last_cpu, ping=life->last_ping;
    uint64_t gauge=life->gauge_end, lan=life->lan, usb=life->usb, now=now_ms();
    return proof.epoch && proof.epoch==life->epoch && life->armed && life->permitted &&
        !life->done && !life->stopped && !life->failed && !life->returning &&
        life->battery>=0 && life->battery<45000 && life->peak>0 && life->peak<S4_STORAGE_STOP &&
        fresh(health,now,5000) && fresh(cpu,now,750) && fresh(gauge,now,35000) &&
        fresh(ping,now,15000) && fresh(lan,now,90000) && fresh(usb,now,330000);
}

static int wait_epoch(uint64_t offset)
{
    uint64_t at=proof.epoch+offset;
    struct timespec ts={at/1000,(at%1000)*1000000};
    return clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&ts,NULL) ||
           now_ms()>=at+1000 || !service_live();
}

static int selected(void) { return 0; }

#ifdef NONCE_WRITER
static int control(const char *cmd,unsigned code)
{
    int fd=open(WINDOW,O_WRONLY|O_NOFOLLOW|O_CLOEXEC);
    if (fd<0) return fault(code,errno);
    ssize_t n=write(fd,cmd,strlen(cmd));
    int rc=n==(ssize_t)strlen(cmd) ? 0 : fault(code,n<0?errno:EIO);
    if (close(fd)) return fault(code,errno);
    return rc;
}

/* 0 is unsampled. Bits 0/1 are effective disk/partition RO, bit 2 valid. */
static int check_ro(uint32_t *observed,int expected,unsigned code)
{
    int disk,part;
    if (ioctl(whole_fd,BLKROGET,&disk) || ioctl(part_fd,BLKROGET,&part))
        return fault(code,errno);
    *observed=4U|!!disk|(!!part<<1);
    return disk==expected && part==expected ? 0 : fault(code,EROFS);
}

static int window(int phase)
{
    int ro=phase==L2_END;
    if (ro) {
        int rc=control("end",30);
        /* Always restore the software hold, even on a failed begin/end. */
        if (ioctl(whole_fd,BLKROSET,&ro)) rc=fault(31,errno);
        if (check_ro(&proof.end_ro,1,32)) rc=EIO;
        proof.end=now_ms();
        return rc;
    }
    if (phase==L2_RESERVE) {
        if (!service_live()) return fault(28,EPERM);
        return control("reserve",29);
    }
    if (phase!=L2_BEGIN || wait_epoch(45000)) return fault(20,EPERM);
    char cmd[64];
    snprintf(cmd,sizeof cmd,"begin %d %d",whole_fd,part_fd);
    proof.phase=4;
    proof.start=now_ms();
    if (proof.start>=proof.epoch+46000) return fault(20,ETIMEDOUT);
    if (check_ro(&proof.pre_ro,1,21) || control(cmd,22)) return EPERM;
    /* Drain the LU before opening ext4 RW. Refuse unsupported or silent
     * flushes. An earlier owner may still have dirty cache. */
    if (fsync(whole_fd)) return fault(23,errno);
    if (control("drained",24)) return EIO;
    if (!service_live()) return fault(25,EPERM);
    if (ioctl(whole_fd,BLKROSET,&ro)) return fault(26,errno);
    return check_ro(&proof.rw_ro,0,27);
}
#endif

static int fingerprints(void)
{
    char path[64];
    struct ro_result r={0};
    snprintf(path,sizeof path,"/proc/self/fd/%d",part_fd);
    if (mount(path,L2_ROOT,"ext4",L2_SAFE|MS_RDONLY,
              "noload,nodiscard,noinit_itable,errors=remount-ro")) return errno;
    int root=open(L2_ROOT,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    int rc=root<0?errno:ro_files(root,plan.part,&r);
    if (!rc && (r.lib!=seed_ino || memcmp(r.hash,seed_files,sizeof r.hash))) rc=ESTALE;
    if (root>=0 && close(root)) rc=EIO;
    if (umount(L2_ROOT)) return EBUSY;
    int claim=open(path,O_RDONLY|O_EXCL|O_CLOEXEC);
    if (claim<0 || close(claim)) return EBUSY;
    return rc;
}

static int do_once(void)
{
    int rc;
    proof.phase=1;
    if (unshare(CLONE_NEWNS) || mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL) ||
        mount("tmpfs","/run","tmpfs",MS_NOSUID|MS_NOEXEC,"size=64k,mode=0700") ||
        mkdir(L2_ROOT,0700) || fixed_bytes("/l2.gpt",plan.gpt,sizeof plan.gpt) ||
        fixed_bytes("/l2.uuid",plan.uuid,16) || fixed_bytes("/nonce",plan.nonce,64)) return fault(2,EINVAL);
    apt_sha(plan.nonce,64,proof.nonce);
    if (memcmp(proof.nonce,seed_nonce,32)) return fault(3,ESTALE);
    int sd=open("/sd_mod.ko",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if (sd<0 || syscall(SYS_finit_module,sd,"",0) || close(sd)) return fault(4,ENXIO);
    int mod=open("/g0q_ml030.ko",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if (mod<0 || syscall(SYS_finit_module,mod,"",0) || close(mod)) return fault(5,ENODEV);
    proof.phase=2;
#ifdef PAIR_VM
    for (int i=0;i<500 && access("/dev/sda41",F_OK);i++) usleep(10000);
    int raw=open("/dev/sda",O_RDONLY);
#ifdef NONCE_WRITER
    char request[64];
    int inject=!access("/gd",F_OK)?1:!access("/bd",F_OK)?2:!access("/late",F_OK)?3:0;
    snprintf(request,sizeof request,"fixture %d %d",raw,inject);
    if (raw<0 || control(request,19) || close(raw) ||
#else
    int ro=1;
    if (raw<0 || ioctl(raw,BLKROSET,&ro) || close(raw) ||
#endif
        ro_dev("/sys/class/block/sda41/dev",&plan.part)) return ENXIO;
#else
    if ((rc=ro_dev(PARAM "handoff_partition",&plan.part))) return fault(6,rc);
#endif
    char path[96];
    snprintf(path,sizeof path,"/sys/dev/block/%u:%u/../dev",major(plan.part),minor(plan.part));
    if (ro_dev(path,&plan.lu0)) return fault(7,ESTALE);
    whole_fd=ro_node("/run/disk",plan.lu0);
    part_fd=ro_node("/run/part",plan.part);
    if (whole_fd<0 || part_fd<0 || !l2_identity(whole_fd,part_fd,&plan)) return fault(8,ESTALE);
    plan.lib_ino=proof.ino=seed_ino;
    plan.select_partition=selected;
    if ((rc=census_map(part_fd,&plan,proof.before))) return fault(9,rc);
    proof.phase=3;
#ifdef NONCE_WRITER
    if (memcmp(proof.before,seed_map,32)) return fault(10,ESTALE);
    if ((rc=fingerprints())) return fault(11,rc);
    plan.window=window;
    rc=l2_run(L2_CREATE,whole_fd,part_fd,&plan);
    if (rc) return fault(33,rc);
    proof.phase=5;
    if (!l2_identity(whole_fd,part_fd,&plan) || census_map(part_fd,&plan,proof.post) ||
        !memcmp(proof.post,proof.before,32)) return fault(12,EUCLEAN);
    plan.window=NULL;
#else
    if (!memcmp(proof.before,seed_map,32) || !access(WINDOW,F_OK) || errno!=ENOENT) return fault(13,ESTALE);
    memcpy(proof.post,proof.before,32);
#endif
    /* New exclusive claim after ordinary unmount, reopen the partition
     * read-only, then verify the contents via a fresh noload mount. */
    if (close(part_fd)) return fault(14,EIO);
    part_fd=open("/run/part",O_RDONLY|O_DIRECT|O_CLOEXEC|O_NOFOLLOW);
    if (part_fd<0 || !service_live()) return fault(15,EPERM);
    proof.phase=6;
    if ((rc=l2_run(L2_VERIFY,whole_fd,part_fd,&plan)) || (rc=fingerprints())) return fault(16,rc);
    uint8_t final[32];
    if (!l2_identity(whole_fd,part_fd,&plan) || census_map(part_fd,&plan,final) ||
        memcmp(proof.post,final,32) || close(part_fd) || close(whole_fd)) return fault(17,EUCLEAN);
    proof.release=proof.verified=1;
    if (!service_live()) return fault(18,ETIMEDOUT);
    return 0;
}

/* Sample after every return, including failed admission and teardown.
 * Never report an unavailable counter as a measured zero. */
static int s2_snapshot(void)
{
    struct ro_result r={0};
    if (ro_counts(&r)) {
        proof.samples|=1;
        proof.reads=r.counters[1];
        proof.queries=r.counters[3];
        proof.qdenied=r.counters[4];
        proof.refused=r.counters[2];
    }
#ifdef NONCE_WRITER
    char buf[192],extra;
    if (!ro_text(WINDOW,buf,sizeof buf) &&
        sscanf(buf,"%u %u %u %u %u %u %u %u %c",&proof.sent,&proof.blocks,&proof.flushes,&proof.denied,
               &proof.pending,&proof.failed,&proof.refused,&proof.kernel,&extra)==8)
        proof.samples|=2;
#endif
    if (proof.rc) return proof.rc;
    if (!(proof.samples&1) || r.counters[0] || !proof.reads || r.counters[2]) return fault(34,EIO);
#ifdef NONCE_WRITER
    if (!(proof.samples&2)) return fault(35,EIO);
    if (!proof.blocks || proof.blocks>16384 || proof.flushes<2 || proof.flushes>16384 ||
        proof.sent<=proof.flushes || proof.sent>proof.blocks+proof.flushes ||
        proof.denied || proof.pending || proof.failed || proof.refused || proof.kernel ||
        proof.end<=proof.start || proof.end-proof.start>60000) return fault(36,EPROTO);
#endif
    if (proof.reason) return EPROTO;
    proof.phase=7;
    return 0;
}

static void emit_record(void)
{
    _Static_assert(sizeof proof==256,"pair record");
    uint8_t frame[45+sizeof proof]="S2REPORT", mac[32];
    if (fixed_bytes("/proc/sys/kernel/random/boot_id",frame+8,37) ||
        fixed_bytes("/wifi.key",apt_key,32)) return;
    memcpy(frame+45,&proof,sizeof proof);
    apt_mac(frame,sizeof frame,mac);
    explicit_bzero(apt_key,sizeof apt_key);
    for (unsigned i=0;i<sizeof proof/32;i++) {
        char label[16];
        snprintf(label,sizeof label,"s2-%u",i);
        ro_hex(label,(uint8_t *)&proof+i*32,32);
    }
    ro_hex("s2-mac",mac,32);
}

static void s2_worker(pid_t parent)
{
    helper(parent);
    while (!life->epoch && !life->failed && !life->stopped && !life->returning &&
           now_ms()<105000) usleep(50000);
    proof.version=3;
    proof.epoch=life->epoch;
#ifdef NONCE_WRITER
    proof.writer=1;
#endif
    memcpy(proof.seed,seed_map,32);
    if (!proof.epoch || wait_epoch(30000)) {
        proof.rc=fault(1,ETIMEDOUT);
        emit_record();
        _exit(1);
    }
    acm_note("s2-start",proof.writer);
    umask(077);
    signal(SIGALRM,SIG_DFL);
    alarm(90);
    proof.rc=do_once();
    proof.rc=s2_snapshot();
    emit_record();
    acm_note("s2-status",proof.rc);
    _exit(proof.rc?1:0);
}
