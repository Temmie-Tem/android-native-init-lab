/* One authenticated endpoint writes this RAM mailbox. Never mount it in C.
 * Neither this reader nor the kernel can invent the next deadline. */
#define S7_RAM "/debian/slot/"
static struct s7_term s7_lease;
static char lease_consent[65];
static int lease_ended;

static void s7_retire(void)
{
    lease_ended=1;
    int fd=open(S7_RAM "closed",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if (fd>=0) close(fd);
}
static int s7_term_read(int opening)
{
    char line[384],boot[38],local[38],scope[65],consent[65],extra;
    unsigned long long issue,end;
    unsigned blocks,flushes;
    if (lease_ended || !access(S7_RAM "withdrawn",F_OK) || errno!=ENOENT) return -1;
    int e=ro_text(S7_RAM "permit",line,sizeof line);
    if (e==ENOENT && !s7_lease.until) return 0;
    if (e || sscanf(line,"%37s %llu %llu %u %u %64s %64s %c",boot,&issue,&end,&blocks,&flushes,
                    scope,consent,&extra)!=7 || strcmp(scope,S7_SCOPE_HASH) ||
        strlen(consent)!=64 || (*lease_consent && strcmp(consent,lease_consent)) ||
        ro_text("/proc/sys/kernel/random/boot_id",local,sizeof local) ||
        strlen(boot)!=36 || memcmp(boot,local,36)) return -1;
    uint64_t now=now_ms();
    if (now>=proof.epoch+S7_STAY_MS || (s7_lease.until && now+S7_DRAIN_MS>=s7_lease.until)) return -1;
    if ((s7_lease.issued==issue || s7_lease.until==s7_lease.hard) && s7_lease.until) return 1;
    if (issue>now || end<=now+S7_DRAIN_MS) return -1;
    /* A slow census may have consumed a challenge interval. Only a
     * newly authenticated renewal can admit the first mount. */
    if (opening && now-issue>S7_FRESH_MS) return 0;
    if (!s7_lease.hard) s7_lease.hard=proof.epoch+S7_STAY_MS;
    if (!s7_term_set(&s7_lease,now,issue,end,blocks,flushes) ||
        s7_lease.until<=now+(opening?45000:S7_DRAIN_MS)) return -1;
    char cmd[128];
    snprintf(cmd,sizeof cmd,"permit %llu %llu %u %u",issue,s7_lease.until,blocks,flushes);
    if (control(cmd,91)) return -1;
    memcpy(lease_consent,consent,65);
    acm_note("lease-ms",(int)(s7_lease.until-now));
    return 1;
}
static int s7_wait_term(void)
{
    while (active() && !life->slot_stop && !life->slot_heat && now_ms()<proof.epoch+300000) {
        int n=s7_term_read(1);
        if (n>0) return 0;
        if (n<0) return problem("permit",n,1);
        usleep(100000);
    }
    return problem("permit_wait_ms",now_ms()-proof.epoch,300000);
}

#ifdef PAIR_VM
/* Simulate the RAM operator endpoint in isolated VM fixtures only. */
static int vm_permit(void)
{
    if (!access("/withdraw-before",F_OK)) {
        close(handle(S7_RAM "withdrawn",O_WRONLY|O_CREAT));
        return control("withdraw",92);
    }
    char boot[40];
    if (ro_text("/proc/sys/kernel/random/boot_id",boot,sizeof boot)) return EIO;
    boot[36]=0;
    int fd=open(S7_RAM "vm.next",O_CREAT|O_EXCL|O_WRONLY,0600);
    if (fd<0) return errno;
    unsigned long long now=now_ms();
    if (dprintf(fd,"%s %llu %llu %u %u %s %064u\n",boot,now,now+S7_LEASE_MS,
                S7_BLOCKS,S7_FLUSHES,S7_SCOPE_HASH,1)<0) return EIO;
    return close(fd) || rename(S7_RAM "vm.next",S7_RAM "permit");
}
#endif
