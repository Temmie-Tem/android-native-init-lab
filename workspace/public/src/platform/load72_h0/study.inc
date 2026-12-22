/* Inactive FYG8 station overlay. A child of the coordinator, created before
 * watchdog open. The PC cannot command a phase, extend time or earn credit. */
#include <assert.h>
#include <stddef.h>
#include <netinet/tcp.h>
#include "evidence.inc"

static void study_key(void)
{
    unsigned char material[104] = "BV2AUX01", derived[32];
    memcpy(material+8, challenge, 64); /* the same BV2ALLOW boot and nonce */
    if (fixed_bytes("/identity/binding", material+72, 32) ||
        fixed_bytes("/wifi.key", apt_key, 32)) _exit(81);
    apt_mac(material, sizeof material, derived);
    memcpy(apt_key, derived, 32);
    memcpy(record.boot, challenge+8, sizeof record.boot);
}

static int study_socket(void)
{
    struct sockaddr_in peer = {.sin_family=AF_INET, .sin_port=htons(18080)};
    int s = socket(AF_INET, SOCK_STREAM|SOCK_CLOEXEC, 0), one = 1;
    struct timeval timeout = {3, 0};
    if (s<0 || inet_pton(AF_INET, APT_HOST_IP, &peer.sin_addr)!=1 ||
        setsockopt(s,SOL_SOCKET,SO_BINDTODEVICE,APT_NET_IF,sizeof(APT_NET_IF)) ||
        setsockopt(s,SOL_SOCKET,SO_DONTROUTE,&one,sizeof one) ||
        setsockopt(s,IPPROTO_TCP,TCP_NODELAY,&one,sizeof one) ||
        setsockopt(s,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout) ||
        setsockopt(s,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof timeout) ||
        connect(s,(void *)&peer,sizeof peer)) _exit(82);
    return s;
}

#ifdef LOAD_STUDY
#define CHUNK (1U<<20)
#define SLOT_MS (SOAK_DURATION*1000U/6)
#define WORK_MS (SLOT_MS-5000U)
static unsigned char payload[CHUNK], received[CHUNK];

static int healthy_load(void)
{
    uint64_t stamp=life->last_cpu, gauge=life->gauge_end, now=now_ms();
    return !life->failed && !life->returning && !life->stopped &&
        life->battery>=0 && life->battery<42000 && life->peak>0 && life->peak<65000 &&
        fresh(stamp,now,750) && fresh(gauge,now,35000);
}

static void cpu_step(pid_t parent, unsigned i, uint64_t end)
{
    helper(parent);
    if (nice(5)<0) _exit(83);
    volatile unsigned x=i+1;
    while (now_ms()<end && healthy_load()) {
        for (unsigned j=0;j<65536;j++) x=x*1664525U+1013904223U;
        struct timespec t;
        if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t)) _exit(84);
        life->busy[i]=t.tv_sec*1000+t.tv_nsec/1000000;
        life->work[i]++;
    }
    _exit(0);
}

static void transfer(int direction)
{
    unsigned char ack=0;
    send_all(output,direction==1?"T":"R",1);
    if (direction==1) {
        send_all(output,payload,CHUNK);
        if (recv(output,&ack,1,MSG_WAITALL)!=1 || ack!='K') _exit(85);
    } else if (recv(output,received,CHUNK,MSG_WAITALL)!=CHUNK ||
               memcmp(received,payload,CHUNK)) _exit(86);
}

static void run_load(void)
{
    study_key();
    while (!life->epoch && !life->returning && !life->stopped) usleep(10000);
    if (!life->epoch || !healthy_load()) _exit(87);
    output=study_socket();
    if (drop()) _exit(88);
    unsigned char hello[32], response[32];
    apt_mac("phone",5,hello);
    send_all(output,hello,sizeof hello);
    apt_mac("lab-pc",6,hello);
    if (recv(output,response,32,MSG_WAITALL)!=32 ||
        unequal((char *)hello,(char *)response,32)) _exit(89);
    for (unsigned i=0;i<CHUNK;i++) payload[i]=record.boot[i%36];
    const unsigned steps[][2]={{1,0},{2,0},{0,1},{0,2},{1,2},{2,2}};
    for (unsigned n=0;n<6;n++) {
        uint64_t start=life->epoch+3000+n*SLOT_MS, end=start+WORK_MS;
        unsigned dir=steps[n][0], cpus=steps[n][1], whole=0, attempts=0, worst=0;
        while (now_ms()<start && healthy_load()) usleep(5000);
        if (!healthy_load() || now_ms()>=start+250) _exit(90);
        pid_t parent=getpid(), jobs[2];
        for (unsigned i=0;i<cpus;i++) {
            life->work[i]=life->busy[i]=0;
            jobs[i]=fork();
            if (jobs[i]<0) _exit(91);
            if (!jobs[i]) cpu_step(parent,i,end);
        }
        uint64_t last=start;
        life->load_deadline=start+5000;
        life->workers=cpus;
        while (now_ms()<end) {
            if (!healthy_load()) _exit(92);
            if (dir) {
                if (++attempts>100000) _exit(93);
                transfer(dir);
            } else usleep(20000);
            uint64_t at=now_ms();
            if (at-last>=5000) _exit(94);
            if (dir && at-last>worst) worst=at-last;
            if (dir && at<=end) whole++;
            life->load_deadline=at+5000;
            last=at;
        }
        life->workers=0;
        for (unsigned i=0;i<cpus;i++) {
            int status;
            if (waitpid(jobs[i],&status,0)!=jobs[i] || status || !life->busy[i]) _exit(95);
        }
        if (dir && whole*8ULL*CHUNK<5000ULL*WORK_MS) _exit(96);
        record.seq=n+1;
        record.boot_ms=now_ms();
        record.elapsed_ms=record.boot_ms-start;
        uint32_t result[]={dir,cpus,WORK_MS,0,life->peak,life->battery,attempts,whole,worst,
            cpus?life->work[0]:0,cpus>1?life->work[1]:0,cpus?life->busy[0]:0,cpus>1?life->busy[1]:0,
            dir?record.boot_ms-last:0,cpus?life->worker_gap:0,life->gauge_end};
        memcpy(record.body,result,sizeof result);
        emit("LD72",sizeof result);
        life->load_deadline=start+SLOT_MS+5000;
        acm_note("load-phase",n+1);
    }
    close(output);
    life->load_done=1;
    for (;;) pause();
}

/* Runs on the original health tick even while the traffic worker blocks. */
static int load_current(pid_t child)
{
    static unsigned prev[2];
    static uint64_t changed[2];
    unsigned workers=life->workers;
    uint64_t now=now_ms(), start=life->epoch;
    if (waitpid(child,NULL,WNOHANG) || !healthy_load()) return 0;
    if (!start) return 1;
    if (!life->load_done && now>=(life->load_deadline?life->load_deadline:start+8000)) return 0;
    for (unsigned i=0;i<2;i++) {
        unsigned work=life->work[i];
        if (i>=workers) { changed[i]=0; continue; }
        if (!changed[i]) changed[i]=now;
        unsigned gap=now-changed[i];
        if (gap>=1000) return 0;
        if (gap>life->worker_gap) life->worker_gap=gap;
        if (work!=prev[i]) { prev[i]=work; changed[i]=now; }
    }
    return !life->done || life->load_done;
}
#else
static void run_slab(int fd)
{
    study_key();
    for (unsigned i=0;i<=72;i++) {
        struct sample row;
        if (recv(fd,&row,sizeof row,0)!=sizeof row || row.seq!=1+i*120) _exit(97);
        output=study_socket();
        slab_sample(&row);
        close(output);
    }
}
#endif
