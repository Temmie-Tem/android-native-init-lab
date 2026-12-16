/* Station coordinator. No watchdog descriptor exists when we fork helpers. */
#include "pc_power_calibration.h"
#include "zone_names.inc"
#include "watchdog.inc"
#include "radio_wire.inc"

static void helper(pid_t parent)
{
    if (prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent ||
        close_range(3,UINT_MAX,0)) _exit(56);
}
static void fail_helper(void) { life->failed=1; _exit(57); }

static void gauge(void)
{
#ifndef STATION_VM
    if (meter_load()) fail_helper();
#endif
    uint64_t base=now_ms();
    for (unsigned k=0; k<721; k++) {
        uint64_t due=base+60000ULL*k;
        struct timespec ts={due/1000,(due%1000)*1000000};
        if (clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&ts,NULL)) fail_helper();
        char line[128], extra;
        unsigned ordinal,soc,voltage,current;
        unsigned long long begin,end;
        int processed;
        uint64_t before=now_ms();
#ifdef STATION_VM
        size_t j=0;
        while (j<sizeof(pc_cal)/sizeof(pc_cal[0]) && pc_cal[j].deci<310) j++;
        if (j==sizeof(pc_cal)/sizeof(pc_cal[0])) fail_helper();
        snprintf(line,sizeof line,"P1 %u %llu %llu %d 24832 50000 40", k+1,
            (unsigned long long)before,(unsigned long long)before,pc_cal[j].processed);
#else
        if (meter_line(line,sizeof line)) fail_helper();
#endif
        if (sscanf(line,"P1 %u %llu %llu %d %u %u %u%c",&ordinal,&begin,&end,
            &processed,&soc,&voltage,&current,&extra)!=7 || ordinal!=k+1 ||
            begin<before || end<begin || end>now_ms() || end-before>3000 ||
            soc>65535 || voltage>65535 || current>65535) fail_helper();
        int deci=-1;
        for (size_t n=0; n<sizeof(pc_cal)/sizeof(pc_cal[0]); n++)
            if (pc_cal[n].processed==processed) { deci=pc_cal[n].deci; break; }
        life->battery=deci*100;
        if (deci<0 || deci>=450) fail_helper();
        life->soc=soc>25600?100:soc/256;
        life->current=(int64_t)(int16_t)current*78125/100;
        uint64_t published=now_ms();
        if (!fresh(end,published,65000) ||
            (k && !fresh(life->gauge_end,published,65000))) fail_helper();
        life->gauge_end=end;
    }
    for (;;) pause();
}

static int thermal(uint32_t *mc, int *skin)
{
#ifdef STATION_VM
    for (unsigned i=0;i<ZONES;i++) mc[i]=38000+i;
    *skin=30000;
    return 1;
#else
    static int ids[ZONES], mapped, surface=-1;
    char key[144], text[96], extra;
    uint64_t begin=now_ms();
    if (!mapped) {
        DIR *d=opendir("/sys/class/thermal");
        if (!d) return 0;
        unsigned seen=0;
        struct dirent *e;
        while ((e=readdir(d))) {
            unsigned id;
            if (sscanf(e->d_name,"thermal_zone%u%c",&id,&extra)!=1 || id>4095) continue;
            snprintf(key,sizeof key,"/sys/class/thermal/thermal_zone%u/type",id);
            if (parameter(key,text,sizeof text)) { closedir(d);return 0; }
            for (unsigned n=0;n<ZONES;n++) if (!strcmp(text,labels[n])) {
                if (seen&(1u<<n)) { closedir(d);return 0; }
                seen|=1u<<n;
                ids[n]=id;
            }
            if (!strcmp(text,"skin-thermal") || !strcmp(text,"skin")) surface=id;
        }
        closedir(d);
        if (seen!=(1u<<ZONES)-1) return 0;
        mapped=1;
    }
    for (unsigned n=0;n<ZONES;n++) {
        snprintf(key,sizeof key,"/sys/class/thermal/thermal_zone%d/type",ids[n]);
        if (parameter(key,text,sizeof text) || strcmp(text,labels[n])) return 0;
        snprintf(key,sizeof key,"/sys/class/thermal/thermal_zone%d/temp",ids[n]);
        if (parameter(key,text,sizeof text) || sscanf(text,"%u%c",&mc[n],&extra)!=1 ||
            mc[n]<1000 || mc[n]>125000) return 0;
    }
    *skin=-1;
    if (surface>=0) {
        int v;
        snprintf(key,sizeof key,"/sys/class/thermal/thermal_zone%d/temp",surface);
        if (!parameter(key,text,sizeof text) && sscanf(text,"%d%c",&v,&extra)==1 &&
            v>=0 && v<=125000) *skin=v;
    }
    return now_ms()-begin < 200;
#endif
}

static int lease_info(struct meter *m, char address[16], uint64_t t)
{
    static unsigned previous;
    char ip[16], mask[16], gateway[16], server_id[16], extra;
    unsigned issued,seconds,generation;
    FILE *f=fopen("/run/lease.active","re");
    if (!f) return 0;
    int n=fscanf(f,"%15s %15s %15s %15s %u %u %u %c",ip,mask,gateway,server_id,
                 &issued,&seconds,&generation,&extra);
    fclose(f);
    if (n!=7 || !generation || seconds<120 || seconds>604800 || issued>t/1000 ||
        t/1000>=issued+seconds || address_matches(ip) || !access("/run/lease.stop",F_OK)) return 0;
    if (generation!=previous) {
        uint32_t tuple[4];
        if (generation!=previous+1 || inet_pton(AF_INET,ip,tuple)!=1 ||
            inet_pton(AF_INET,mask,tuple+1)!=1 || inet_pton(AF_INET,gateway,tuple+2)!=1 ||
            inet_pton(AF_INET,server_id,tuple+3)!=1) return 0;
        if (previous && now_ms()/1000>=m->expiry) return 0;
        lease(m,issued,seconds,tuple,previous!=0);
        if (m->current.reason) return 0;
        previous=generation;
    }
    strcpy(address,ip);
    return 1;
}

static void events(struct meter *m, int kfd, FILE *log)
{
    char line[2049];
    if (kfd>=0) for (int n=0;n<64;n++) {
        ssize_t got=read(kfd,line,sizeof line-1);
        if (got<=0) {
            if (errno==EPIPE) m->current.overruns++;
            break;
        }
        line[got]=0; message(m,line);
    }
    if (log) {
        clearerr(log);
        for (int n=0;n<64 && fgets(line,sizeof line,log);n++) message(m,line);
    }
}

static uint64_t radio_until;
static int read_radio(struct meter *m)
{
#ifdef STATION_VM
    radio(m,"Connected to station\nsignal: -55 dBm\ntx bitrate: 72.2 MBit/s");
    radio_until=now_ms()+36000;
#else
    char buf[2049]={0};
    int f=open("/run/iw.current",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if (f<0) return 0;
    ssize_t n=read(f,buf,sizeof buf-1); close(f);
    char *p=strchr(buf,'\n');
    unsigned stamp;
    uint64_t now=now_ms();
    if (n<=0 || !p || sscanf(buf,"%u",&stamp)!=1 || now/1000-stamp>35 ||
        (radio_until && (now>=radio_until || stamp*1000ULL+36000<radio_until))) return 0;
    radio_until=stamp*1000ULL+36000;
    radio(m,p+1);
#endif
    return m->current.link && !m->current.reason;
}

/* A write (including 'V') pings. Releasing an active watchdog also
 * pings in watchdog_release. Notify the independent return owner and
 * retain the descriptor until Download or the existing bite. */
static _Noreturn void stop_armed(int reason)
{
    life->stopped=1;
    park(reason);
}

static int within_limits(const struct meter *, uint64_t *);
static int arm_watchdog(const struct meter *m)
{
#ifdef STATION_VM
    return open("/dev/null",O_WRONLY|O_CLOEXEC);
#else
    if (get_nprocs()!=8 || now_ms()>=105000 || load_once("/reg.ko") || !registration(-1) ||
        !read_state(-1,BEFORE_DRIVER,0,0,0) || load_once("/driver.ko") || !check_device() ||
        !read_state(-1,BEFORE_OPEN,0,0,0) || get_nprocs()!=8 || !guardian_alive() ||
        !within_limits(m,NULL)) return -1;
    int fd=open("/dev/watchdog0",O_WRONLY|O_CLOEXEC);
    if (fd<0) return -1;
    struct watchdog_info w={0};
    int timeout=0;
    if (ioctl(fd,WDIOC_GETSUPPORT,&w) || strncmp((char *)w.identity,"Gunyah Watchdog",sizeof w.identity) ||
        !(w.options&WDIOF_MAGICCLOSE) || ioctl(fd,WDIOC_GETTIMEOUT,&timeout) || timeout!=32)
        stop_armed(63);
    return fd;
#endif
}
static int within_limits(const struct meter *m, uint64_t *checked)
{
    /* Sample time after asynchronous producers, never compare a new
     * publication with a clock taken before it. */
    uint64_t start=life->epoch, gauge=life->gauge_end, lan=life->lan, usb=life->usb;
    int battery=life->battery, peak=life->peak;
    uint64_t now=now_ms();
    if (checked) *checked=now;
    return life->permitted && !m->current.reason &&
        battery>=0 && battery<45000 && peak>0 && peak<70000 &&
        fresh(life->last_cpu,now,750) && fresh(gauge,now,65000) &&
        now<radio_until && now/1000<m->expiry && now<43349000 &&
        (start ? fresh(start,now,SOAK_DURATION*1000ULL+20000) : now<105000) &&
        fresh(lan,now,90000) && fresh(usb,now,330000) &&
        !life->failed && !life->returning && !life->stopped;
}

static int kick(int fd, unsigned step, uint64_t previous, const struct meter *m)
{
    if (!guardian_alive()) return 0;
    uint64_t now;
    if (!life->armed || step>=8700 || !within_limits(m,&now) ||
        !in_window(previous,now) || life->done) return 0;
#ifndef STATION_VM
    int zero=0;
    if (ioctl(fd,WDIOC_KEEPALIVE,&zero) ||
        !read_state(-1,ACTIVE,step,previous,now)) return 0;
#endif
    life->last_ping=now;
    return 1;
}

static int finish_watchdog(int fd, int result, const struct meter *m)
{
    if (!guardian_alive()) stop_armed(71);
    uint64_t now;
    if (result || !life->armed || !life->done || !life->epoch ||
        life->head!=SOAK_DURATION/30+1 || !within_limits(m,&now) ||
        now<life->epoch+SOAK_DURATION*1000ULL || !in_window(life->last_ping,now)) stop_armed(72);
#ifndef STATION_VM
    /* Only a complete healthy observation can disarm. DISABLECARD
     * clears WDOG_ACTIVE on success, so release cannot add a ping. */
    int options=WDIOS_DISABLECARD;
    if (ioctl(fd,WDIOC_SETOPTIONS,&options) || !read_state(-1,DISABLED,0,0,0))
        stop_armed(65);
#endif
    life->armed=0;
    return close(fd) ? 66 : 0;
}

static int sk02(void)
{
    struct meter m={0};
    uint32_t zones[ZONES];
    char addr[16];
    int skin;
    if (!lease_info(&m,addr,now_ms())) return 61;
    pid_t parent=getpid(),ssh=fork();
    if (!ssh) {
        helper(parent);
        char bind[48];
        snprintf(bind,sizeof bind,"ListenAddress=%s",addr);
        execl("/usr/sbin/sshd","/usr/sbin/sshd","-D","-e","-f","/ssh.conf","-o",bind,(char *)NULL);
        _exit(52);
    }
    if (ssh<0) return 62;
    pid_t wire=fork();
    if (!wire) { helper(parent); radio_wire(addr); _exit(53); }
    if (wire<0) return 63;
    while (!life->permitted && now_ms()<103000) {
        if (waitpid(wire,NULL,WNOHANG) || waitpid(ssh,NULL,WNOHANG)) return 64;
        usleep(20000);
    }
    if (!life->permitted || now_ms()>=103000) return 65;
    while (now_ms()<60000) usleep(20000);
    pid_t battery=fork();
    if (!battery) { helper(parent); gauge(); _exit(54); }
    if (battery<0) return 66;
    while (!life->gauge_end && !life->failed && now_ms()<104000) usleep(10000);
    uint64_t last=now_ms();
    if (!life->gauge_end || life->failed || last>=104000 ||
        !thermal(zones,&skin) || !read_radio(&m) || access("/run/sshd.pid",F_OK)) return 67;
    for (unsigned j=0;j<ZONES;j++) if (zones[j]>=70000) return 68;
    FILE *log=fopen("/run/wpa-root/run/wpa.log","re");
    int kfd=open("/dev/kmsg",O_RDONLY|O_NONBLOCK|O_CLOEXEC);
    if (kfd>=0) lseek(kfd,0,SEEK_END);
    life->peak=zones[0];
    for (unsigned j=1;j<ZONES;j++) if (zones[j]>(unsigned)life->peak) life->peak=zones[j];
    life->last_cpu=last;
    uint64_t previous;
    if (!guardian_alive() || !within_limits(&m,&previous)) return 69;
    int fd=arm_watchdog(&m);
    if (fd<0) return 69;
    life->armed=1;
    unsigned pings=0;
    uint64_t start=0, sample_at=0;
    int result=70;
    for (;;) {
        uint64_t now=now_ms();
        if (!guardian_alive() || life->stopped || now>=43349000 || life->failed || !fresh(last,now,750) ||
            now>=life->gauge_end+65000 || !thermal(zones,&skin) ||
            waitpid(wire,NULL,WNOHANG) || waitpid(ssh,NULL,WNOHANG) ||
            waitpid(battery,NULL,WNOHANG) || !lease_info(&m,addr,now_ms())) break;
        int soc=life->soc, current=life->current;
        power(&m,life->battery,skin<0?0:skin,soc,current,soc==100?2:current>0,zones);
        m.current.skin_mc=skin; /* -1 means that no skin channel was present */
        if (m.current.reason) break;
        if (!fresh(last,now_ms(),750)) break;
        life->peak=m.current.cpu_mc;
        life->last_cpu=last=now;
        if (life->done && life->head==SOAK_DURATION/30+1) { result=0; break; }
        if (!within_limits(&m,NULL)) break;
        if (!start) {
            if (!kick(fd,pings,previous,&m)) break;
            previous=life->last_ping;
            pings++;
            m.current.kick_ok=1;
            if (!select_long_timer() || !within_limits(&m,&start)) break;
            sample_at=start;
            m.last_kick=previous/1000;
            life->epoch=start;
        }
        now=now_ms();
        if (now>=sample_at && sample_at<=start+SOAK_DURATION*1000ULL) {
            if (!read_radio(&m)) break;
            events(&m,kfd,log);
            struct sample row;
            snapshot(&m,now,&row);
            row.elapsed_ms=now-start;
            row.lease_s=m.expiry-now/1000;
            if (row.reason || !row.lease_s) break;
            life->ring[(row.seq-1)%SLOTS]=row;
            life->head=row.seq;
            sample_at+=30000;
        }
        if (life->done && life->head==SOAK_DURATION/30+1) { result=0; break; }
        /* Poll all due inputs first. Re-read BOOTTIME inside kick as
         * acquisition itself can cross a silence or freshness deadline. */
        now=now_ms();
        if (now>=previous+5000) {
            if (!read_radio(&m) || !lease_info(&m,addr,now_ms()) ||
                !kick(fd,pings,previous,&m)) break;
            previous=life->last_ping;
            pings++;
            watchdog(&m,previous/1000,1,1);
        }
        uint64_t due=now+200;
        if (previous+5000<due) due=previous+5000;
        if (sample_at<due) due=sample_at;
        struct timespec ts={due/1000,(due%1000)*1000000};
        if (clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&ts,NULL)) break;
    }
    int rc=finish_watchdog(fd,result,&m);
    dprintf(2,"SOAK stopped reason=%d disarm=%d kicks=%u\n",result,rc,pings);
    return rc?rc:result;
}
