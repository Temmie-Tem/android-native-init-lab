/* Station child only. Status and keys are passed through a read-only,
 * socket-free directory. The disk manager never owns the UFS window. */
#include "enroll.inc"
#include "harden.inc"
#include "budget.inc"
#include "upgrade.inc"
static const char *last_stop="unknown";
static int s7_banner(const char *status)
{
    char buf[640],clock[160]={0},feed[384];
    if (life->slot_utc && ro_text("/debian/slot/time",clock,sizeof clock)) clock[0]=0;
    uint64_t now=now_ms(),until=proof.epoch+SLOT_SECONDS*1000ULL;
    int heat=life->slot_heat;
    const char *wifi="unknown";
    int level=-1,charging=-1;
    unsigned voltage=0;
#ifndef PAIR_VM
    unsigned k=life->acquired;
    if (k && k<=sizeof life->readings/sizeof life->readings[0]) {
        const struct battery_reading *r=&life->readings[k-1];
        level=r->soc;
        charging=r->charging;
        voltage=r->voltage_uv;
    }
    char carrier[8];
    wifi=!access("/run/repairing",F_OK)?"repairing":
        !ro_text("/sys/class/net/wlan0/carrier",carrier,sizeof carrier) &&
        carrier[0]=='1' && access("/run/lease.stop",F_OK)?"up":"down";
#endif
    int len=snprintf(feed,sizeof feed,"sample_s=%llu wifi=%s charging=%s %s",
        (unsigned long long)(now/1000),wifi,charging<0?"unknown":charging==1?"on":"off",clock);
    if (level>=0 && len>0 && len<(int)sizeof feed)
        len+=snprintf(feed+len,sizeof feed-len," soc256=%d uv=%u",level*256,voltage);
    if (len<=0 || len>=(int)sizeof feed || ram_replace(S6_RAM "telemetry",feed,len)) return EIO;
    int n=snprintf(buf,sizeof buf,
        "server7 remaining_s=%llu cpu_mc=%d disk=%s last_stop=%s check=%s measured=%lld limit=%lld\n",
        (unsigned long long)(until>now?(until-now)/1000:0),life->peak,status,last_stop,
        *proof.check?proof.check:heat?"cpu_drain_mc":"none",
        (long long)(*proof.check?proof.observed:heat),
        (long long)(*proof.check?proof.wanted:heat?S4_CPU_DRAIN_MC:0));
    if (n>0 && n<(int)sizeof buf)
        n+=s7_usage(buf+n,sizeof buf-n);
    if (n>0 && n<(int)sizeof buf && !access("/debian/slot/repair-needed",F_OK))
        n+=snprintf(buf+n,sizeof buf-n,"Interrupted dpkg. Inspect first. With authorization: sudo dpkg --configure -a\n");
    return n>0 && n<(int)sizeof buf?ram_replace(S6_RAM "status",buf,n):EIO;
}
static void s7_finish(void)
{
    s7_retire();
    operator_close();
    unlink(S6_RAM "allow");
    if (proof.samples&2) {s7_blocks=proof.blocks;s7_flushes=proof.flushes;}
    s7_banner(proof.rc?"RAM":"closed");
}
static int s7_prepare(int c)
{
    pid_t pid=fork();
    if (!pid) {
        if (fchdir(c) || close_range(3,~0U,0)) _exit(125);
        execl("/network/busybox","busybox","sh","/s7/configure",NULL);
        _exit(127);
    }
    int st;
    if (pid<0 || waitpid(pid,&st,0)!=pid) return problem("prepare_fork",errno,0);
    return st?problem("prepare_exit",st,0):0;
}
static int s7_budget(uint32_t *blocks,uint32_t *flushes)
{
    char line[196],more;
    unsigned sent,d,p,e,r,k;
    if (ro_text(WINDOW,line,sizeof line) ||
        sscanf(line,"%u %u %u %u %u %u %u %u %c",&sent,blocks,flushes,&d,&p,&e,&r,&k,&more)!=8)
        return problem("counters",0,1);
    if (d) return problem("denied",d,0);
    if (e) return problem("failed",e,0);
    if (k || r) return problem("gate_reason",k?k:r,0);
    return 0;
}
/* Query POSIX locks, never acquire, release or wait on a guest lock.
 * The owner's ext4 view is nodev. Do not follow guest links or mounts. */
static int s7_busy(int parent)
{
    static const char *paths[]={"C/var/lib/dpkg/lock-frontend","C/var/lib/dpkg/lock",
        "C/var/lib/apt/lists/lock","C/var/cache/apt/archives/lock"};
    for (unsigned i=0;i<sizeof paths/sizeof paths[0];i++) {
        int fd=slot_file(parent,paths[i],O_RDONLY|O_NOCTTY);
        if (fd<0) {
            if (errno==ENOENT) continue;
            return -1;
        }
        struct stat st;
        struct flock lock={.l_type=F_WRLCK,.l_whence=SEEK_SET};
        int ok=!fstat(fd,&st) && S_ISREG(st.st_mode) && !fcntl(fd,F_GETLK,&lock);
        if (close(fd) || !ok) return -1;
        if (lock.l_type!=F_UNLCK) return 1;
    }
    return 0;
}
#ifdef PAIR_VM
#include "thermal_vm.inc"
#endif
static int s7_run(int parent,int first,int replay)
{
    /* An interrupted-write profile cannot be enabled by a station command. */
    if (S7_CUT) return problem("cut_unqualified",0,1);

    if (s7_keys(parent) || operator_start())
        return EIO;
    if (s7_budget(&s7_blocks,&s7_flushes)) return EIO;
    if (s7_limit(s7_blocks,s7_flushes)!=S7_OPEN) {last_stop="budget";return 0;}
    last_stop=replay?"unclean":first?"first":"clean";
    if (first && ram_replace(S6_RAM "first","1",1)) return problem("first_flag",errno,0);
    if (replay && ram_replace(S6_RAM "replayed","1",1)) return problem("journal_flag",errno,0);
    while (!life->slot_utc && !life->slot_heat && active() && !life->slot_stop &&
           now_ms()<proof.epoch+300000) {
        if (s7_term_read(0)!=1) {last_stop="lease";s7_retire();return 0;}
        if (s7_banner("waiting-for-utc")) return problem("banner",errno,0);
        usleep(250000);
    }
    if (life->slot_heat) {last_stop="heat"; return 0;}
    if (life->slot_stop) {last_stop="operator";return 0;}
    if (!life->slot_utc) return problem("trusted_clock",0,1);
    if (!active() || life->slot_stop) return problem("start_cancelled",1,0);
    if (s7_term_read(0)!=1) {last_stop="lease";s7_retire();return 0;}
    if (!first && s7_upgrade(parent)) return EIO;
    if (s7_harden()) return EIO;
    if (ram_replace(S6_RAM "allow","1",1)) return problem("admit_apt",0,1);
    if (s7_banner("C")) return problem("start_banner",errno,0);
    pid_t manager=fork();
    if (!manager) {
        if (prctl(PR_SET_PDEATHSIG,SIGKILL) || close_range(3,~0U,0)) _exit(126);
        execl("/s7/manager","manager",NULL);
        _exit(127);
    }
    if (manager<0) return problem("manager",errno,0);
    uint64_t finish=proof.epoch+SLOT_SECONDS*1000ULL,next=0;
    int rc=0,st,closed=0;
    while (!life->slot_stop && active()) {
        if (waitpid(manager,&st,WNOHANG)==manager) return problem("manager_exit",st,0);
#ifdef PAIR_VM
        inject_heat(parent);
#endif
        if (life->slot_heat) {last_stop="heat";break;}
        if (s7_term_read(0)!=1) {last_stop="lease";break;}
        /* Account unsynced allocation, sparse preallocation and inode
         * exhaustion too. Don't depend on ext4 reserving blocks for uid 0. */
        struct statvfs fs;
        if (fstatvfs(parent,&fs)) {rc=problem("service_space",errno,0);break;}
        if (fs.f_bavail<=RESERVE_BLOCKS || fs.f_favail<=NITEMS) {
            last_stop="space";acm_note("available-blocks",fs.f_bavail);
            acm_note("available-inodes",fs.f_favail);break;
        }
        if ((rc=operator_poll(parent))) break;
        if ((rc=s7_budget(&s7_blocks,&s7_flushes))) break;
        enum s7_limit limit=s7_limit(s7_blocks,s7_flushes);
        if (limit==S7_CLOSE) {
            last_stop="budget";break;
        }
        uint64_t now=now_ms();
        /* Stop admitting apt before shutdown. An already-running dpkg
         * can finish during the reserve. Hard bounds remain in ufshcd. */
        if (!closed && (now+180000>=finish || limit==S7_NO_APT)) {
            if (unlink(S6_RAM "allow")) {rc=problem("apt_close",errno,0);break;}
            closed=1;
            next=0;
        }
        if (now+90000>=finish) {last_stop="timer";break;}
        if (now>=next) {
            if (s7_banner(closed?"C-apt-closed":"C")) {rc=problem("banner",errno,0);break;}
            next=now+1000;
        }
        usleep(100000);
    }
    s7_retire();
    unlink(S6_RAM "allow");
    if (life->slot_stop) last_stop="operator";
    s7_banner(life->slot_heat?"thermal-stop":"closing");
    ram_replace(S6_RAM "warn","1",1);
    uint64_t notice=now_ms(),deadline=notice+10000;
    /* At the shutdown watermark spend the remaining margin on stopping
     * writers and releasing ext4, with no additional notice delay. */
    while (!rc && s7_limit(s7_blocks,s7_flushes)!=S7_CLOSE && active() && now_ms()<deadline) {
        if (!access(S7_RAM "withdrawn",F_OK)) break;
        if ((life->slot_stop || !strcmp(last_stop,"lease") || !strcmp(last_stop,"space")) &&
            now_ms()-notice>=S7_NOTICE_MS && !s7_busy(parent)) break;
        if (life->slot_heat) {
            /* Preserve the final part of the thermal budget for systemd,
             * release, fresh read-only verification and final snapshot. */
            uint64_t elapsed=now_ms()-life->heat_at;
            if (elapsed>=S4_DRAIN_MS-S7_RELEASE_MS ||
                (elapsed>=S7_NOTICE_MS && !s7_busy(parent))) break;
        }
        usleep(S4_POLL_MS*1000);
    }
    kill(manager,SIGTERM);
    if (waitpid(manager,&st,0)!=manager) return problem("manager_wait",errno,0);
    if (st) return problem("shutdown",st,0);
    return rc;
}
