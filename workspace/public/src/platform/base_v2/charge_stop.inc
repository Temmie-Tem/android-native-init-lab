/* FYG8 H0 only. One non-restarting BV21 coordinator, after the meter has
 * released its dummy clients. The route mailbox has already closed. */
enum { CHARGER = 0x69, CNFG00 = 0xb7, BUCK = 4, BUCK_CHARGE = 5 };
struct charge_state {
    unsigned seq, stamp;
    uint8_t expected;
    int failed;
};

#ifndef CHARGE_MODEL
static int charge_log(const char *line, size_t n)
{
    int fd=open("/dev/kmsg",O_WRONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
    if (fd<0) return 0;
    ssize_t sent=write(fd,line,n);
    return !close(fd) && sent==(ssize_t)n;
}
#endif

static int charge_ready(const struct meter *m, const struct sample *r)
{
    uint64_t now;
    return guardian_alive() && life->armed && !life->done &&
           within_limits(m,&now) && fresh(r->gauge_ms,now,5000) &&
           fresh(r->boot_ms,now,750);
}

static int charge_step(struct charge_state *s, const struct meter *m,
                       const struct sample *r, unsigned raw_soc,
                       int trial, unsigned stop, unsigned resume)
{
    uint8_t id, rev, ok, input, prot, old, seen;
    if (s->failed) return 0;
    s->failed=1; /* Includes a lost ACK, failed readback or lost log. */
    if (!r || r->seq!=s->seq+1 || r->gauge_ms<=s->stamp ||
        r->reason || r->battery_mc<18000 || r->battery_mc>=42000 ||
        r->cpu_mc<=0 || r->cpu_mc>=70000 || r->voltage_uv<2000000 ||
        r->voltage_uv>5000000 || raw_soc>100*256 || r->soc!=(int)(raw_soc/256) ||
        stop>100 || resume>=stop || !charge_ready(m,r)) return 0;

    if (mx_raw_read(0x66,0,&id,1) || id!=0x15 ||
        mx_raw_read(0x66,1,&rev,1) || rev!=0x02 ||
        mx_raw_read(CHARGER,0xb2,&ok,1) ||
        mx_raw_read(CHARGER,0xb3,&input,1) ||
        mx_raw_read(CHARGER,0xbd,&prot,1) ||
        mx_raw_read(CHARGER,CNFG00,&old,1)) return 0;

    /* No WDTEN or unknown high bits. Never enable an unexpected mode. */
    int valid=(old==BUCK || old==BUCK_CHARGE) &&
              (!s->expected || old==s->expected) &&
              (prot&0x0c)==0x0c && (ok&0x60)==0x40 && (input&0x60)==0x60 &&
              (r->charger_detail&0xf0)==0x30;
    uint8_t target=old;
    if (trial) {
        /* Baseline, off at 30 s, on at 900 s, observe through 1800 s. */
        if ((!s->seq && old!=BUCK_CHARGE) || r->seq>61 ||
            r->elapsed_ms<(r->seq-1)*30000 || r->elapsed_ms>=(r->seq-1)*30000+5000)
            valid=0;
        if (r->seq==2) target=BUCK;
        if (r->seq==31) target=BUCK_CHARGE;
    } else if (raw_soc>=stop*256) target=BUCK;
    else if (raw_soc<=resume*256) target=BUCK_CHARGE;

    int result=0, attempted=0, readback=-1;
    if (valid && charge_ready(m,r)) {
        if (target==old) result=1;
        else if ((old^target)==1) {
            const uint8_t cmd[]={CNFG00, old^1};
            /* A single two-byte transfer. Never retry or compensate. */
            attempted=1;
            if (!mx_raw_write(CHARGER,cmd,sizeof cmd) &&
                !mx_raw_read(CHARGER,CNFG00,&seen,1)) {
                readback=seen;
                result=seen==target;
            }
        }
    }
    char line[256];
    int n=snprintf(line,sizeof line,
        "<6>BV2 charge seq=%u ms=%u mode=%02x want=%02x attempt=%d rb=%d pass=%d "
        "ua=%d uv=%u soc256=%u batt_mc=%d cpu_mc=%d skin_mc=%d "
        "b2=%02x b3=%02x b4=%02x bd=%02x\n",
        r->seq,r->elapsed_ms,old,target,attempted,readback,result,r->current_ua,
        r->voltage_uv,raw_soc,r->battery_mc,r->cpu_mc,r->skin_mc,
        ok,input,r->charger_detail,prot);
    if (n<=0 || (size_t)n>=sizeof line || !charge_log(line,n) || !result) return 0;
    s->seq=r->seq;
    s->stamp=r->gauge_ms;
    s->expected=target;
    s->failed=0;
    return 1;
}

#ifndef CHARGE_MODEL
static int charge_row(const struct meter *m, const struct sample *r, unsigned raw_soc)
{
    static struct charge_state state;
    unsigned adapter=mx.adapter_number;
    if (mx_open_adapter()) return 0;
    /* I2C_RDWR alone does not check for an existing client. */
    char path[80];
    struct stat st;
    snprintf(path,sizeof path,"/sys/bus/i2c/devices/%u-0069",adapter);
    int good=mx.adapter_number==adapter && lstat(path,&st)<0 && errno==ENOENT &&
             !ioctl(mx.fd,I2C_SLAVE,CHARGER) &&
             charge_step(&state,m,r,raw_soc,CHARGE_TRIAL,CHARGE_STOP,CHARGE_RESUME);
    return !close(mx.fd) && good;
}
#endif
