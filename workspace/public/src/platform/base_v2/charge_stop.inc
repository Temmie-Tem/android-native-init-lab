/* FYG8 H0. The non-restarting coordinator decides once per meter row.
 * Only the meter can perform the reserved bus transaction. */
enum { BUCK = 4, BUCK_CHARGE = 5 };
enum {
    OFF_POSITIVE_LIMIT_UA = 30000,
    OFF_DISCHARGE_LIMIT_UA = 300000,
    OFF_LIMIT_ROWS = 3,
    RESUME_ROWS = 3
};
struct charge_state {
    unsigned seq, stamp;
    uint8_t expected;
    unsigned positive_rows, discharge_rows, resume_left;
    int failed, inconclusive;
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
                       const struct sample *r, const struct battery_reading *b,
                       int trial, unsigned stop, unsigned resume)
{
    char request[64];
    if (s->failed) return 0;
    s->failed=1; /* Includes a lost ACK, failed readback or lost log. */
    if (!r || !b || r->gauge_ms!=b->end_ms) return 0;
    unsigned raw_soc=b->raw_soc, old=b->mode;
    if (r->seq!=s->seq+1 || r->gauge_ms<=s->stamp ||
        r->reason || r->battery_mc<18000 || r->battery_mc>=42000 ||
        r->cpu_mc<=0 || r->cpu_mc>=70000 || r->voltage_uv<2000000 ||
        r->voltage_uv>5000000 || raw_soc>100*256 || r->soc!=(int)(raw_soc/256) ||
        stop>100 || resume>=stop || !charge_ready(m,r)) return 0;

    /* No WDTEN or unknown high bits. Never enable an unexpected mode. */
    int valid=(old==BUCK || old==BUCK_CHARGE) &&
              (!s->expected || old==s->expected) &&
              (b->prot&0x0c)==0x0c && (b->ok&0x60)==0x40 && (b->input&0x60)==0x60 &&
              (r->charger_detail&0xf0)==0x30;
    /* With CHGIN valid, only the OFF detail may precede re-enable.
     * Never treat a suspension, timer fault or watchdog expiry as idle. */
    if (old==BUCK && r->charger_detail!=0x38) valid=0;
    if (old==BUCK_CHARGE && (r->charger_detail&15)==0x0b) valid=0;
    s->positive_rows=old==BUCK && r->current_ua>OFF_POSITIVE_LIMIT_UA ?
                     s->positive_rows+1 : 0;
    s->discharge_rows=old==BUCK && r->current_ua < -OFF_DISCHARGE_LIMIT_UA ?
                      s->discharge_rows+1 : 0;
    if (s->positive_rows>=OFF_LIMIT_ROWS || s->discharge_rows>=OFF_LIMIT_ROWS) valid=0;
    unsigned target=old;
    if (trial) {
        /* Baseline, off at 30 s, on at 900 s, observe through 1800 s. */
        if (raw_soc>=stop*256 || r->seq>61 ||
            (r->seq<=2 && (old!=BUCK_CHARGE || (r->charger_detail&15)!=1 ||
                           r->current_ua<=0 || raw_soc<40*256 || raw_soc>75*256)) ||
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
            int size=snprintf(request,sizeof request,"%u %u %u %u %u",
                              r->seq,r->gauge_ms,r->boot_ms,old,raw_soc);
            if (size<=0 || (size_t)size>=sizeof request) return 0;
            attempted=1;
            /* The meter returns success only after exact readback. */
            if (!put("/sys/module/pc_service_power/parameters/charge_once",request)) {
                readback=target;
                result=1;
            }
        }
    }
    /* The switch row measures pre-write current. Count only the next
     * three fresh rows, even if mode readback was immediately successful. */
    if (trial && result) {
        if (old==BUCK && target==BUCK_CHARGE) s->resume_left=RESUME_ROWS;
        else if (s->resume_left) {
            if (r->current_ua>0) s->resume_left=0;
            else if (!--s->resume_left) {
                s->inconclusive=1;
                result=0;
            }
        }
    }
    char line[288];
    int n=snprintf(line,sizeof line,
        "<6>BV2 charge seq=%u ms=%u mode=%02x want=%02x attempt=%d rb=%d pass=%d "
        "ua=%d uv=%u soc256=%u batt_mc=%d cpu_mc=%d skin_mc=%d "
        "b2=%02x b3=%02x b4=%02x bd=%02x%s\n",
        r->seq,r->elapsed_ms,old,target,attempted,readback,result,r->current_ua,
        r->voltage_uv,raw_soc,r->battery_mc,r->cpu_mc,r->skin_mc,
        b->ok,b->input,r->charger_detail,b->prot,
        s->inconclusive?" resume=INCONCLUSIVE":s->resume_left?" resume=PENDING":"");
    if (n<=0 || (size_t)n>=sizeof line || !charge_log(line,n) || !result) return 0;
    s->seq=r->seq;
    s->stamp=r->gauge_ms;
    s->expected=target;
    s->failed=0;
    return 1;
}

#ifndef CHARGE_MODEL
static int charge_row(const struct meter *m, const struct sample *r,
                      const struct battery_reading *b)
{
    static struct charge_state state;
    int ok=charge_step(&state,m,r,b,CHARGE_TRIAL,CHARGE_STOP,CHARGE_RESUME);
    if (!ok) acm_note(state.inconclusive?"charge-inconclusive":"charge-stop-failed",r->seq);
    return ok;
}
#endif
