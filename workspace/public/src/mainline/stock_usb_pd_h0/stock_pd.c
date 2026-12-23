// SPDX-License-Identifier: MIT
// Offline-built stock Android observer. Only the exclusive RAM log is writable.
// Do not dump uevents, arbitrary sysfs attributes, device strings or raw printk.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <time.h>
#include <unistd.h>
#include <linux/magic.h>

static FILE *out;
static long long start;
static unsigned gaps, samples;
static const char *logpath;
static long long ms(clockid_t clock)
{
    struct timespec t;
    if (clock_gettime(clock, &t)) _exit(2);
    return 1000LL*t.tv_sec + t.tv_nsec/1000000;
}

static void emit(const char *fmt, ...)
{
    va_list ap;
    fprintf(out, "%lld ", ms(CLOCK_BOOTTIME)-start);
    va_start(ap,fmt);
    vfprintf(out,fmt,ap);
    va_end(ap);
    fputc('\n',out);
    if (ferror(out) || ftell(out)<0) _exit(3);
    if (ftell(out)>4*1024*1024) {
        fputs("STOP full incomplete\n",out);
        _exit(4);
    }
}

static int field(const char *dir, const char *key, char *s, size_t size)
{
    char path[512];
    if (snprintf(path,sizeof path,"%s/%s",dir,key)>=(int)sizeof path) return 0;
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if (fd<0) return 0;
    ssize_t n=read(fd,s,size-1);
    close(fd);
    if (n<=0 || n==(ssize_t)size-1) return 0;
    s[n]=0;
    s[strcspn(s,"\r\n")]=0;
    // Preserve active-role brackets. Allow only single-line enum/decimal fields.
    return *s && !s[strspn(s,"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_ []+./-")];
}

static void row(const char *tag, unsigned index, const char *dir, const char *keys)
{
    char buf[640]="", names[256], value[80], *save;
    size_t used=0;
    if (access(dir,F_OK)) return;
    snprintf(names,sizeof names,"%s",keys);
    for (char *k=strtok_r(names," ",&save);k;k=strtok_r(NULL," ",&save)) {
        if (!field(dir,k,value,sizeof value)) strcpy(value,"?");
        int n=snprintf(buf+used,sizeof buf-used," %s=%s",k,value);
        if (n<0 || (size_t)n>=sizeof buf-used) break;
        used+=n;
    }
    emit("%s%u%s",tag,index,buf);
}

static void roles(void)
{
    glob_t g={0};
    if (!glob("class/typec/port[0-9]*",0,NULL,&g)) {
        for (size_t i=0;i<g.gl_pathc;i++) {
            char *dir=g.gl_pathv[i], partner[256], *id=strrchr(dir,'t')+1;
            if (!*id || strspn(id,"0123456789")!=strlen(id)) continue;
            unsigned p=(unsigned)atoi(id);
            snprintf(partner,sizeof partner,"%s-partner",dir);
            int exists=access(partner,F_OK)==0 ? 1 : errno==ENOENT ? 0 : -1;
            emit("port%u partner=%d",p,exists);
            row("port",p,dir,"power_role data_role power_operation_mode");
            if (exists==1) row("partner",p,partner,"supports_usb_power_delivery usb_power_delivery_revision accessory_mode");
        }
    }
    globfree(&g);
    g=(glob_t){0};
    if (!glob("class/usb_role/*",0,NULL,&g))
        for (size_t i=0;i<g.gl_pathc;i++) row("usb_role",i,g.gl_pathv[i],"role");
    globfree(&g);
    row("otg",0,"class/power_supply/otg","online");
    row("max_otg",0,"class/power_supply/max77705-otg","online");
}

static void slow(void)
{
    // MAX77705 STATUS1 voltage bin. Neither a direction nor an exact voltage.
    row("muic",0,"class/sec/switch","vbus_value");
    row("ccic",0,"class/sec/ccic","state cc_pin_status water");
    row("battery",0,"class/power_supply/battery","status type online charging_type current_now voltage_now");
    row("usb",0,"class/power_supply/usb","online type usb_type current_now voltage_now current_max voltage_max pd_active pd_current_max pd_voltage_max");
    row("ac",0,"class/power_supply/ac","online type current_max voltage_max");
    row("max_input",0,"class/power_supply/max77705-charger","online type");
    glob_t g={0};
    unsigned net=0;
    if (!glob("bus/usb/devices/[0-9]*-*",0,NULL,&g)) {
        for (size_t i=0;i<g.gl_pathc;i++) {
            char *dir=g.gl_pathv[i], path[512], dest[512];
            if (!strchr(dir,':')) {
                row("usbdev",i,dir,"idVendor idProduct bcdDevice speed");
                continue;
            }
            if (snprintf(path,sizeof path,"%s/net/*",dir)>=(int)sizeof path) continue;
            glob_t n={0};
            if (!glob(path,0,NULL,&n)) {
                snprintf(path,sizeof path,"%s/driver",dir);
                ssize_t len=readlink(path,dest,sizeof dest-1);
                dest[len<0?0:len]=0;
                const char *base=strrchr(dest,'/');
                const char *driver=base && !strcmp(base,"/r8152")?"r8152":
                                   base && !strcmp(base,"/cdc_ether")?"cdc_ether":
                                   base && !strcmp(base,"/cdc_ncm")?"cdc_ncm":"other";
                for (size_t j=0;j<n.gl_pathc;j++,net++) {
                    emit("net%u driver=%s",net,driver);
                    row("net",net,n.gl_pathv[j],"operstate carrier statistics/rx_packets statistics/tx_packets");
                }
            }
            globfree(&n);
        }
    }
    globfree(&g);
    emit("usb_net_count=%u",net);
}

// Only fixed vocabulary and explicitly parsed measurements cross the log boundary.
// Keep printk time separately. It need not advance in suspend like BOOTTIME.
static void event(unsigned long long us, const char *s)
{
    static const struct { const char *token,*label; } table[]={
        {"ccstat : cc_SOURCE","CC_SOURCE"},{"ccstat : cc_SINK","CC_SINK"},
        {"ccstat : cc_No_Connection","CC_DETACH"},{"ccstat : cc_Error","CC_ERROR"},
        {"DR_SWAP received","DR_SWAP_RX"},{"PR_SWAP received","PR_SWAP_RX"},
        {"PRSWAP_SNKTOSRC","PR_TO_SOURCE"},{"PRSWAP_SWAPTOSNK","PR_TO_SINK"},
        {"Data Role: DFP Power Role: SNK State: ATTACHED","DFP_SINK"},
        {"Data Role: DFP Power Role: SRC State: ATTACHED","DFP_SOURCE"},
        {"Data Role: UFP Power Role: SNK State: ATTACHED","UFP_SINK"},
        {"Data Role: UFP Power Role: SRC State: ATTACHED","UFP_SOURCE"},
        {"reserved vbus turn on","RESERVED_BOOST_REQUEST"},
        {"Turn On Host(DFP)","AP_HOST"},{"Turn On Device(UFP)","AP_DEVICE"},
        {"turn on host","DWC_HOST_REQUEST"},{"turn off host","DWC_HOST_STOP"},
        {"CHGIN-OTG on","OTG_ON_REQUEST"},{"CHGIN-OTG off","OTG_OFF_REQUEST"},
        {"otg_on(1)","OTG_ON"},{"otg_on(0)","OTG_OFF"},
        {"PSRDY COMPLETION TIMEOUT","PS_RDY_TIMEOUT"},{"blocked by WATER","WATER"},
        {"Sent PDO Request","PDO_REQUEST"},{"Sent APDO Request","APDO_REQUEST"},
        {"vbus_type=HIGH","VBUS_HIGH"},{"vbus_type=LOW","VBUS_LOW"},
        {"vbvolt:0x1 ","VBUS_DETECT"},{"vbvolt:0x0 ","VBUS_ABSENT"},
        {"fake vbus status : enable","VBUS_FAKE"},
        {"VBUS ON","VBUS_ON"},{"VBUS OFF","VBUS_OFF"},
    };
    for (size_t i=0;i<sizeof table/sizeof *table;i++)
        if (strstr(s,table[i].token)) emit("k_us=%llu %s",us,table[i].label);
    static const char *const fields[]={
        "psrdy_received=","cc_status=","current_pdo_num(","selected_pdo_num(",
        "snk pdo(","available_pdo_num(","PPS PDO(","CURRENT PDO NUM(",
        "PDO_Num[","PDO[","MAX_CURR(","MAX_VOLT(","max_vol(","max_cur(","input_voltage:",
        "vbvolt(","vbusdet(","auto_vbus_en=","pd_support=",
    };
    for (size_t i=0;i<sizeof fields/sizeof *fields;i++) {
        const char *p=strstr(s,fields[i]);
        if (!p) continue;
        p+=strlen(fields[i]);
        char *tail;
        long v=strtol(p,&tail,10);
        if (tail!=p && v>=0 && v<=100000 && (!*tail || strchr("),] ",*tail) ||
            !strncmp(tail,"mV",2) || !strncmp(tail,"mA",2)))
            emit("k_us=%llu %.*s=%ld",us,(int)strlen(fields[i])-1,fields[i],v);
    }
    const char *p=strstr(s,"PPS PDO(");
    unsigned slot,mv,ma;
    if (p && sscanf(p,"PPS PDO(%u), voltage(%u), current(%u)",&slot,&mv,&ma)==3 &&
        slot<=7 && mv<=50000 && ma<=10000)
        emit("k_us=%llu PPS_REQUEST slot=%u mV=%u mA=%u",us,slot,mv,ma);
    p=strstr(s,"max77705_vbus_turn_on_ctrl");
    if (!p) p=strstr(s,"otg_accessory_power");
    int en;
    if (p && (p=strstr(p,"enable=")) && sscanf(p,"enable=%d",&en)==1 && (en==0||en==1))
        emit("k_us=%llu VBUS_REQUEST=%d",us,en);
    // Both drivers log this *before* I2C submission. Never emit the payload.
    unsigned op, arg;
    if ((p=strstr(s,"max77705: opcode_write: ")) &&
        sscanf(p,"max77705: opcode_write: 00000000: %2x %2x",&op,&arg)==2) {
        const char *intent=NULL;
        if (op==0x37) intent=arg==1?"DR_SWAP":arg==2?"PR_SWAP":arg==4?"MANUAL_SWAP":NULL;
        if (op==0x54) intent=arg==0?"AUTO_VBUS_OFF":arg==2?"AUTO_VBUS_ON":NULL;
        if (op==0x06 && arg==9) intent="MUX_USB";
        if (intent) emit("k_us=%llu AP_INTENT=%s",us,intent);
    }
    unsigned mode;
    if (((p=strstr(s,"CHG_CNFG_00(")) && sscanf(p,"CHG_CNFG_00(0x%x)",&mode)==1) ||
        ((p=strstr(s,"CNFG_00 (")) && sscanf(p,"CNFG_00 (0x%x)",&mode)==1) ||
        ((p=strstr(s,"[CHG] MODE(")) && sscanf(p,"[CHG] MODE(0x%x)",&mode)==1))
        emit("k_us=%llu MAX_MODE=%x",us,mode&15);
}

static void collect(int *fd)
{
    for (int i=0;*fd>=0 && i<128;i++) {
        char msg[8192];
        ssize_t n=read(*fd,msg,sizeof msg-1);
        if (n<0 && (errno==EAGAIN || errno==EINTR)) return;
        if (n<0 && errno==EPIPE) { ++gaps; emit("kmsg_overrun"); continue; }
        if (n<=0) { emit("kmsg_lost"); ++gaps; close(*fd); *fd=-1; return; }
        msg[n]=0;
        unsigned long long us;
        char *payload=strchr(msg,';');
        if (payload && sscanf(msg,"%*u,%*u,%llu,",&us)==1) event(us,payload+1);
    }
}

static int run(int ready,int seconds)
{
    int fd=-1;
#ifndef FIXTURE
    fd=open("/dev/kmsg",O_RDONLY|O_NONBLOCK|O_CLOEXEC);
    if (fd>=0 && lseek(fd,0,SEEK_END)<0) { close(fd); fd=-1; }
#else
    fd=open("events",O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
#endif
    start=ms(CLOCK_BOOTTIME);
    long long end=start+1000LL*seconds;
    emit("BEGIN seconds=%d kmsg=%d monotonic_ms=%lld",seconds,fd>=0,ms(CLOCK_MONOTONIC));
    if (fd<0) emit("kmsg_unavailable");
    long long next=start, detail=start, prev=start, worst=0;
    alarm(seconds+5);
    while (ms(CLOCK_BOOTTIME)<end) {
        long long now=ms(CLOCK_BOOTTIME);
        if (now>=next) {
            if (now-prev>worst) worst=now-prev;
            if (now-prev>250) { emit("sample_gap_ms=%lld",now-prev); ++gaps; }
            prev=now;
            emit("sample=%u",++samples);
            roles();
            if (now>=detail) { slow(); detail=now+1000; }
            if (ready>=0) {
                if (write(ready,"R",1)!=1) return 1;
                close(ready); ready=-1;
            }
            next=now+100;
        }
        collect(&fd);
        long long wait=(next<end?next:end)-ms(CLOCK_BOOTTIME);
        struct pollfd p={.fd=fd,.events=POLLIN};
        if (wait>0) poll(&p,1,(int)wait);
    }
    collect(&fd);
    long long last=ms(CLOCK_BOOTTIME)-prev;
    if (last>worst) worst=last;
    if (last>250) { emit("sample_gap_ms=%lld",last); ++gaps; }
    emit("END samples=%u max_gap_ms=%lld gaps=%u kmsg=%d",samples,worst,gaps,fd>=0);
    return fclose(out)!=0;
}

int main(int argc,char **argv)
{
    if (argc!=3 || (strcmp(argv[1],"S22") && strcmp(argv[1],"S20")) ||
        !*argv[2] || strlen(argv[2])>2 || strspn(argv[2],"0123456789")!=strlen(argv[2])) return 2;
    int minutes=atoi(argv[2]);
    if (minutes<1 || minutes>10) return 2;
#ifdef FIXTURE
    logpath="capture";
    int seconds=minutes;
#else
    struct statfs fs;
    if (geteuid()!=0 || statfs("/dev",&fs) || fs.f_type!=TMPFS_MAGIC || chdir("/sys")) return 2;
    logpath=!strcmp(argv[1],"S22")?"/dev/stock-pd-s22.log":"/dev/stock-pd-s20.log";
    int seconds=minutes*60;
#endif
    int pipefd[2];
    if (pipe2(pipefd,O_CLOEXEC)) return 2;
    pid_t pid=fork();
    if (pid<0) return 2;
    if (pid) {
        close(pipefd[1]);
        struct pollfd p={.fd=pipefd[0],.events=POLLIN};
        char b;
        if (poll(&p,1,5000)<=0 || read(pipefd[0],&b,1)!=1) return 1;
        puts("READY");
        return 0;
    }
    close(pipefd[0]);
    signal(SIGHUP,SIG_IGN);
    signal(SIGALRM,SIG_DFL);
    if (setsid()<0) _exit(2);
    pid=fork();
    if (pid!=0) _exit(pid<0?2:0);
    int null=open("/dev/null",O_RDWR);
    if (null<0) _exit(2);
    for (int i=0;i<3;i++) if (dup2(null,i)<0) _exit(2);
    for (int i=3;i<1024;i++) if (i!=pipefd[1]) close(i);
    umask(077);
    int log=open(logpath,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if (log<0 || !(out=fdopen(log,"w"))) _exit(2);
    setvbuf(out,NULL,_IOLBF,0);
    _exit(run(pipefd[1],seconds));
}
