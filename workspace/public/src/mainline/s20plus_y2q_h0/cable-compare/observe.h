/* SPDX-License-Identifier: MIT */
/* Three electrical observations and a subsequent configured sample; memory lasts one boot. */
#include <limits.h>
#include <linux/i2c.h>
#include <linux/i2c-dev.h>
#include <poll.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <time.h>

#define ADAPTER "/sys/firmware/devicetree/base/soc@0/geniqup@9c0000/i2c@980000"
#define USBC 0x25
#define UNREAD 256
enum { INITIAL, REMOVED, REATTACHED, CONFIGURED, SAMPLE_COUNT };
struct sample {
    unsigned ms;
    char udc;
    unsigned bc, cc, ctl;
};
static struct sample samples[SAMPLE_COUNT];
static int bus = -1, id_checked, chip_ok, mailbox_ok = 1;
static unsigned stage, stable, ticks;
static int last_power = -1, saw_source, lost_return;
static long long next_due;
static long long started;

static long long now_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) park("CLOCK", errno);
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static void start_observation(void)
{
    started = now_ms();
}

static char udc_state(void)
{
    static const struct { const char *name; char code; } states[] = {
        {"not attached\n",'N'}, {"attached\n",'A'}, {"powered\n",'P'}, {"default\n",'D'},
        {"addressed\n",'B'}, {"configured\n",'C'}, {"suspended\n",'S'},
        {"reconnecting\n",'R'}, {"unauthenticated\n",'U'}
    };
    char buf[32];
    int fd = open("/sys/class/udc/" UDC "/state", O_RDONLY | O_CLOEXEC);
    if (fd < 0) return '?';
    ssize_t n = read(fd, buf, sizeof(buf));
    close(fd);
    for (size_t i=0; i<sizeof(states)/sizeof(states[0]); ++i)
        if (n == (ssize_t)strlen(states[i].name) && !memcmp(buf,states[i].name,(size_t)n))
            return states[i].code;
    return '?';
}

static int i2c_transfer(struct i2c_msg *m, unsigned n)
{
    struct i2c_rdwr_ioctl_data io = {.msgs=m, .nmsgs=n};
    return ioctl(bus, I2C_RDWR, &io) == (int)n;
}

static int read_regs(unsigned addr, unsigned char reg, unsigned char *out, unsigned n)
{
    struct i2c_msg msgs[] = {{addr,0,1,&reg},{addr,I2C_M_RD,n,out}};
    return i2c_transfer(msgs,2);
}

static void discover_bus(void)
{
    if (id_checked) return;
    char path[PATH_MAX];
    if (!realpath("/sys/class/i2c-dev/i2c-0/device/of_node",path) || strcmp(path,ADAPTER))
        return;
    bus = open("/dev/i2c-0",O_RDWR | O_NOFOLLOW | O_CLOEXEC);
    if (bus < 0) return;
    id_checked = 1;
    unsigned char id[2];
    if (read_regs(0x66,0,id,2)) {
        unsigned rev = id[1] & 7;
        chip_ok = (id[0] == 0x15 && rev == 2) || (id[0] == 5 && (rev == 3 || rev == 4));
    }
}

static unsigned read_control1(void)
{
    unsigned char irq, args[] = {0x21,5}, strobe[] = {0x41,0}, reply[2];
    struct i2c_msg msg = {USBC,0,sizeof(args),args};
    if (!mailbox_ok) return UNREAD;
    /* Any uncertainty retires this mailbox for the boot. Only the read opcode exists. */
    mailbox_ok = 0;
    if (!read_regs(USBC,2,&irq,1) || (irq & ~0x80) || !i2c_transfer(&msg,1))
        return UNREAD;
    msg.buf=strobe; msg.len=sizeof(strobe);
    if (!i2c_transfer(&msg,1)) return UNREAD;
    for (unsigned i=0; i<100; ++i) {
        if (!read_regs(USBC,2,&irq,1) || (irq & ~0x80)) break;
        if (irq & 0x80) {
            if (!read_regs(USBC,0x51,reply,2) || reply[0] != 5) break;
            mailbox_ok=1;
            return reply[1];
        }
        usleep(1500);
    }
    return UNREAD;
}

static int levels(unsigned char *bc, unsigned char *cc)
{
    return chip_ok && read_regs(USBC,8,bc,1) && read_regs(USBC,10,cc,1);
}

static int cable_power(unsigned char bc, unsigned char cc)
{
    if ((bc & 0x80) && (cc & 7) == 1) return 1;
    if (!(bc & 0x80) && !(cc & 7)) return 0;
    return -1;
}

static void observe_tick(void)
{
    long long elapsed = now_ms()-started;
    if (stage>=SAMPLE_COUNT || ticks>=480 || elapsed>=120000 || elapsed<next_due) return;
    next_due=elapsed+250;
    ++ticks;
    if (elapsed<15000) discover_bus();
    unsigned char bc=0, cc=0;
    int valid=levels(&bc,&cc);
    int power=valid ? cable_power(bc,cc) : -1;
    char udc=udc_state();
    if (power<0 || power!=last_power) stable=0;
    last_power=power;
    if (power>=0 && stable<2) ++stable;
    /* No detached/re-attached label on gadget state alone. */
    if (stage==CONFIGURED && power!=1) lost_return=1;
    if (lost_return) return;
    if (stage==INITIAL) {
        /* Capture the untouched baseline even when the expected cable state is missing. */
        if (elapsed<1000 || (!valid && !id_checked && elapsed<5000)) return;
    } else if (stage==REMOVED) {
        if (power==1 && stable>=2) saw_source=1;
        if (!saw_source || power!=0 || stable<2) return;
    } else if (stable<2 || power!=1 || (stage==CONFIGURED && udc!='C')) return;
    if (stage==INITIAL && power==1 && stable>=2) saw_source=1;
    struct sample *s=&samples[stage++];
    *s=(struct sample){(unsigned)elapsed, udc, valid?bc:UNREAD, valid?cc:UNREAD, UNREAD};
    if (!valid) return;
    unsigned value=read_control1();
    unsigned char bc2,cc2;
    if (levels(&bc2,&cc2) && bc==bc2 && cc==cc2 && udc_state()==udc)
        s->ctl=value;
}

static int return_tty(void)
{
    int fd=open("/dev/ttyGS0", O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC);
    struct termios mode;
    if (fd<0) return -1;
    if (tcgetattr(fd,&mode)==0) {
        cfmakeraw(&mode);
        if (tcsetattr(fd,TCSANOW,&mode)==0) return fd;
    }
    close(fd);
    return -1;
}

static void serve_nonce(const char *ready, size_t ready_size)
{
    char line[96], reply[256];
    size_t used=0;
    int discarded=0;
    long long announce=0, configured_since=-1;
    int advertised=0, fd=-1;
    unsigned opens=0;
    while (now_ms()-started<120000) {
        long long now=now_ms();
        observe_tick();
        if (udc_state()!='C') {
            if (fd>=0) { close(fd); fd=-1; }
            used=0; discarded=0; configured_since=-1; advertised=0; announce=0;
            usleep(50000); continue;
        }
        if (configured_since<0) configured_since=now;
        int eligible=now-configured_since>=1500 && stage>INITIAL &&
            (stage==SAMPLE_COUNT || now-started>=55000);
        if (!eligible) { usleep(50000); continue; }
        if (fd<0) {
            if (opens++>=4) park("RETURN_TTY",0);
            fd=return_tty();
            if (fd<0) { usleep(250000); continue; }
        }
        if (now>=announce) {
            /* Announcements can race the deliberate cable removal. */
            advertised=write(fd,ready,ready_size)==(ssize_t)ready_size;
            announce=now+1000;
            if (!advertised) { close(fd); fd=-1; used=0; discarded=0; usleep(250000); continue; }
        }
        struct pollfd p={.fd=fd,.events=POLLIN};
        if (poll(&p,1,80)<=0) continue;
        if (p.revents&(POLLHUP|POLLERR|POLLNVAL)) {
            close(fd); fd=-1; advertised=0; announce=0; used=0; discarded=0;
            usleep(250000); continue;
        }
        if (!(p.revents&POLLIN)) continue;
        char ch;
        if (read(fd,&ch,1)!=1) continue;
        if (ch!='\n') {
            if (used+1<sizeof(line) && ch) line[used++]=ch;
            else discarded=1;
            continue;
        }
        line[used]=0;
        static const char prefix[]="Y2QC Q " Y2Q_BUILD_ID " ";
        if (eligible && advertised && !discarded && used==sizeof(prefix)-1+32 && !memcmp(line,prefix,sizeof(prefix)-1) &&
            strspn(line+sizeof(prefix)-1,"0123456789abcdef")==32 && udc_state()=='C') {
            long long report_ms=now_ms()-started;
            if (report_ms>=120000) park("REPORT_DEADLINE",0);
            int n=snprintf(reply,sizeof(reply),"\nY2QC R " Y2Q_BUILD_ID " %s %d %u C",line+sizeof(prefix)-1,
                           chip_ok?2:id_checked?1:0, (unsigned)report_ms);
            for (unsigned i=0;i<stage;i++) {
                const struct sample *s=&samples[i];
                n+=snprintf(reply+n,sizeof(reply)-(size_t)n," %u,%c,%03x,%03x,%03x",
                            s->ms,s->udc,s->bc,s->cc,s->ctl);
            }
            reply[n++]='\n';
            if (write(fd,reply,(size_t)n)!=n) park("REPORT_WRITE",errno);
            park("REPORT_COMPLETE",0);
        }
        used=0; discarded=0;
    }
    park("REPORT_DEADLINE",0);
}
