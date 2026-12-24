// SPDX-License-Identifier: GPL-2.0-only
/* Phase transitions and readback run outside the samples. No lease, panel,
 * time setter, charger, watchdog or return ownership. CLOCK_BOOTTIME only. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <sched.h>
#include <sys/wait.h>
#include <unistd.h>

#define PROBE "/sys/kernel/y2q_probe"
#define STATUS "/sys/kernel/y2q_status"
#define PANEL "/sys/kernel/y2q_panel"
enum { REF, WIFI, FABRIC, XO, CPU1 };
enum { FIRST=565, WINDOW=100, STRIDE=130, SAMPLES=100, NA=-9999 };
static const char *const names[]={"ref","wifi","fabric","display-xo","cpu1"};
static int table, acm=-1;

static void publish(const char *fmt,...)
{
    char buf[768];
    va_list args;
    va_start(args,fmt);
    int n=vsnprintf(buf,sizeof(buf)-1,fmt,args);
    va_end(args);
    if(n<=0 || (size_t)n>=sizeof(buf)-1) return;
    buf[n++]='\n';
    if(write(table,buf,n)!=n) _exit(2);
    if(acm>=0) {
        (void)!write(acm,buf,n);
    }
}

static long ms(void)
{
    struct timespec t;
    if(clock_gettime(CLOCK_BOOTTIME,&t)) _exit(3);
    return t.tv_sec*1000+t.tv_nsec/1000000;
}
static void until(long when)
{
    struct timespec t={when/1000,(when%1000)*1000000};
    int rc;
    do rc=clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&t,NULL); while(rc==EINTR);
    if(rc) _exit(4);
}
static bool readbuf(const char *path,char *buf)
{
    int fd=open(path,O_RDONLY|O_CLOEXEC);
    ssize_t n=fd<0?-1:read(fd,buf,4095);
    if(fd>=0) close(fd);
    buf[n>0?n:0]=0;
    return n>0;
}
static long get(const char *s,const char *key)
{
    const char *v=strstr(s,key);
    if(!v) return NA;
    v+=strlen(key);
    char *end;
    long n=strtol(v,&end,10);
    return v==end ? NA:n;
}
static int submit(const char *op)
{
    int fd=open(PROBE,O_WRONLY|O_CLOEXEC);
    if(fd<0) return -errno;
    ssize_t n=write(fd,op,strlen(op));
    int rc=n<0 ? -errno : (size_t)n!=strlen(op) ? -EIO:0;
    close(fd);
    return rc;
}

struct effect {
    long active,pm,xo,cpu,entries,usec,trim,polls,hits,bcm;
};
static struct effect observe(void)
{
    char buf[4096];
    readbuf(PROBE,buf);
    return (struct effect){
        get(buf,"active="),get(buf,"pm="),get(buf,"xo="),get(buf,"cpu1="),
        get(buf,"entries="),get(buf,"residency_us="),get(buf,"trim="),
        get(buf,"polls="),get(buf,"reduced="),get(buf,"bcm_errors=")};
}
struct row {
    struct effect a,b;
    long samples,missed,mean,min,max,sd,cell,batt,cool,signal,rssi,drops,since;
    long ddr,llcc,ag_ddr,ag_llcc,l3,bw,errors;
    bool wake;
};

static long vote(const char *s,const char *device,const char *field)
{
    const char *line=strstr(s,device);
    return line ? get(line,field):NA;
}

static void collect(struct row *r,long begin)
{
    char b[4096];
    long seq=NA,ua=0,ss=0;
    r->min=INT32_MAX;
    r->cool=r->max=r->batt=NA;
    r->since=readbuf("/run/reconnects",b)?get(b,""):0;
    r->a=observe();
    for(long i=0;i<SAMPLES;i++) {
        long t=begin+i*1000;
        until(t);
        if(ms()>=t+1000) { r->missed++; continue; }
        readbuf(STATUS,b);
        long current=get(b,"input_uA="),id=get(b,"sample=");
        long age=get(b,"now_s=")-get(b,"sampled_s=");
        long cooling=get(b,"cooling_level=");
        if(cooling>r->cool) r->cool=cooling;
        if(current>=0 && seq!=id && id>=0 && age>=0 && age<=2) {
            seq=id; ua+=current; ss+=current*current;
            if(current<r->min) r->min=current;
            if(current>r->max) r->max=current;
            r->cell+=get(b," ua=");
            r->samples++;
        }
        long d=vote(b,"\nddr ","icc_read_kBps=");
        long l=vote(b,"\nllcc ","icc_read_kBps=");
        if(get(b,"bw_rc=")==0 && d>0 && l>0) {
            r->ddr+=d; r->llcc+=l;
            r->ag_ddr+=vote(b,"\nddr ","aggregate_kBps=");
            r->ag_llcc+=vote(b,"\nllcc ","aggregate_kBps=");
            r->l3+=vote(b,"\nl3 ","icc_read_kBps=");
            r->bw++;
        }
        readbuf(PANEL,b);
        long mc=get(b,"battery_mC=");
        if(mc>r->batt) r->batt=mc;
        // Reuse station repair's five-second cache. No extra scan or ioctl.
        if(readbuf("/run/iw.current",b)) {
            long dbm=get(b,"signal:");
            if(dbm!=NA && labs(t/1000-get(b,""))<=12) {
                r->signal+=dbm; r->rssi++;
            }
        }
    }
    until(begin+1000*WINDOW);
    r->b=observe();
    if(r->samples) {
        r->mean=ua/r->samples;
        r->sd=lround(sqrt((double)ss/r->samples-pow((double)ua/r->samples,2)));
        r->cell/=r->samples;
    } else r->min=r->mean=r->sd=r->cell=NA;
    r->drops=readbuf("/run/reconnects",b)?get(b,""):0;
    if(r->bw) {
        r->ddr/=r->bw; r->llcc/=r->bw; r->ag_ddr/=r->bw;
        r->ag_llcc/=r->bw; r->l3/=r->bw;
    }
}

// A remotely disabled state does not prove the CPU actually came back.
static bool awake(void)
{
    pid_t pid=fork();
    if(pid<0) return false;
    if(!pid) {
        cpu_set_t one;
        CPU_ZERO(&one);
        CPU_SET(1,&one);
        _exit(sched_setaffinity(0,sizeof one,&one) || sched_getcpu()!=1);
    }
    long limit=ms()+2000;
    while(ms()<limit) {
        int status=0;
        if(waitpid(pid,&status,WNOHANG)==pid) return WIFEXITED(status) && !WEXITSTATUS(status);
        usleep(20000);
    }
    kill(pid,SIGKILL);
    return false;
}

static bool same(long a,long b,long expected) { return a==expected && b==expected; }
static bool confirmed(int id,struct row *r,struct row *left,struct row *right)
{
    struct effect a=r->a,b=r->b;
    if((id==WIFI && (left->errors || right->errors)) || !same(a.active,b.active,id) || !same(left->a.active,left->b.active,0) ||
       !same(right->a.active,right->b.active,0)) return false;
    switch(id) {
    case WIFI: {
        long base=left->b.pm;
        return (base==0 || base==2) && left->a.pm==base &&
            same(a.pm,b.pm,2-base) && same(right->a.pm,right->b.pm,base) &&
            left->rssi && r->rssi && right->rssi && left->since==right->drops;
    }
    case FABRIC:
        return same(a.trim,b.trim,1) && !left->b.trim && !right->a.trim &&
            b.polls>a.polls && b.hits>a.hits && left->bw && right->bw && r->bw &&
            left->a.bcm>=0 && left->a.bcm==right->b.bcm &&
            right->b.hits==right->a.hits && left->b.hits==left->a.hits &&
            r->ag_ddr<left->ag_ddr && r->ag_ddr<right->ag_ddr &&
            r->ag_llcc<left->ag_llcc && r->ag_llcc<right->ag_llcc &&
            left->b.polls>left->a.polls && right->b.polls>right->a.polls;
    case XO:
        return left->b.xo==1 && same(a.xo,b.xo,0) && same(right->a.xo,right->b.xo,1);
    case CPU1:
        return right->wake && left->b.cpu==0 && same(a.cpu,b.cpu,1) && same(right->a.cpu,right->b.cpu,0) &&
            b.entries>a.entries && b.usec>a.usec && right->b.entries==right->a.entries;
    default:
        return false;
    }
}

static void describe(int i,int id,struct row *r)
{
    publish("V13P row=%d %s start=%d n=%ld input_uA=%ld sd=%ld min=%ld max=%ld cell_uA=%ld batt_max_mC=%ld cool=%ld rssi_dBm=%ld reconnects=%ld..%ld pm=%ld/%ld xo=%ld/%ld cpu1=%ld/%ld entries=%ld residency_us=%ld trim=%ld/%ld reduced=%ld/%ld mean_DDR_LLCC=%ld/%ld aggregate=%ld/%ld l3=%ld kBps missed=%ld bcm_errors=%ld/%ld",
        i,names[id],FIRST+i*STRIDE,r->samples,r->mean,r->sd,r->min,r->max,r->cell,r->batt,r->cool,
        r->rssi?r->signal/r->rssi:NA,r->since,r->drops,r->a.pm,r->b.pm,r->a.xo,r->b.xo,
        r->a.cpu,r->b.cpu,r->b.entries-r->a.entries,r->b.usec-r->a.usec,r->a.trim,r->b.trim,
        r->b.hits-r->a.hits,r->b.polls-r->a.polls,r->ddr,r->llcc,r->ag_ddr,r->ag_llcc,r->l3,r->missed,r->a.bcm,r->b.bcm);
    if(r->samples<80)
        publish("V13P check=fresh_current row=%d value=%ld limit=80_of_100",i,r->samples);
}

int main(void)
{
    struct row rows[9]={0};
    char buf[4096];
    umask(022);
    table=open("/run/v13p.rows",O_CREAT|O_EXCL|O_APPEND|O_WRONLY|O_CLOEXEC,0644);
    if(table<0) return 1;
    publish("V13P waiting for dark admission and pulse at 553s. NA=-9999.");
    for(int i=0;i<9;i++) {
        int id=i%2?(i+1)/2:REF;
        struct row *r=rows+i;
        long begin=(FIRST+i*STRIDE)*1000L;
        // Enter two seconds inside the slot. ktime_get_seconds() can
        // trail the userspace boottime timestamp at the exact second.
        until(begin-10000);
        readbuf(PANEL,buf);
        if(get(buf,"pulse_valid=")!=1 || get(buf,"end_s=")!=1800 || ms()>=begin-4000) {
            publish("V13P check=admission pulse=%ld cap=%ld now_ms=%ld limit=1_1800_before_%ld",
                    get(buf,"pulse_valid="),get(buf,"end_s="),ms(),begin-4000);
            return 1;
        }
        int rc=0;
        if(i) {
            char op[2]={(char)('0'+i),0};
            publish("V13P transition=%d %s action=%s",i,names[(i+1)/2],id?"start":"restore");
            rc=submit(op);
        }
        if(i==8) {
            r->wake=awake();
            publish("V13P check=post_disable_cpu1 value=%d limit=1",r->wake);
        }
        r->errors=rc!=0;
        if(rc) publish("V13P check=switch phase=%d value=%d limit=0",i,rc);
        until(begin-6000);
        // A final gadget close can drain for 15 seconds even on a nonblocking FD.
        // Open once after the baseline witness, close only on process exit.
        if(!i) acm=open("/dev/ttyGS0",O_WRONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC);
        int pm=submit("sample");
        struct effect e=observe();
        if(pm) publish("V13P check=pm phase=%d value=%d limit=0",i,pm);
        publish("V13P ready=%d rc=%d active=%ld pm=%ld xo=%ld trim=%ld cpu1=%ld",i,rc,e.active,e.pm,e.xo,e.trim,e.cpu);
        if(!id && i && (rc || e.active!=0 || e.trim>0 || e.cpu>0 ||
                (i==2 && rows[0].b.pm>=0 && e.pm!=rows[0].b.pm) ||
                (i==4 && (rows[2].a.bcm<0 || e.bcm!=rows[2].a.bcm ||
                           e.trim!=0 || e.polls<=rows[3].b.polls)) ||
                (i==6 && rows[4].b.xo==1 && e.xo!=1))) {
            if(i==4)
                publish("V13P check=restore_bcm value=%ld limit=%ld polls=%ld previous=%ld",
                        e.bcm,rows[2].a.bcm,e.polls,rows[3].b.polls);
            publish("V13P check=restore phase=%d value=uncertain limit=baseline study_ended",i);
            publish("V13P result=%s NOT_TESTED check=restore value=uncertain limit=baseline",names[i/2]);
            break;
        }
        until(begin);
        collect(r,begin);
        int after=submit("sample");
        r->b.pm=observe().pm;
        if(pm || after) r->errors++;
        if(after) publish("V13P check=pm_end phase=%d value=%d limit=0",i,after);
        describe(i,id,r);
        if(i && !id) {
            struct row *mid=r-1,*left=r-2;
            int test=i/2;
            bool proof=!mid->errors && confirmed(test,mid,left,r);
            bool enough=left->samples>=80 && mid->samples>=80 && r->samples>=80;
            long delta=mid->mean-(left->mean+r->mean)/2;
            const char *result=!proof?"NOT_TESTED":!enough?"NO_ESTIMATE":
                labs(delta)<11000?"UNRESOLVED":delta<0?"LOWER":"HIGHER";
            publish("V13P result=%s %s delta_uA=%ld drift_uA=%ld limit=11000 check=readback value=%d limit=1",
                names[test],result,proof && enough?delta:NA,r->mean-left->mean,proof);
            if(i==4 && (r->b.bcm!=left->a.bcm || !r->bw ||
                        r->b.trim!=0 || r->b.polls<=r->a.polls)) {
                publish("V13P check=reference_bcm value=%ld limit=%ld samples=%ld polls_delta=%ld limit=positive study_ended",
                        r->b.bcm,left->a.bcm,r->bw,r->b.polls-r->a.polls);
                break;
            }
        }
    }
    publish("V13P end");
    return 0;
}
