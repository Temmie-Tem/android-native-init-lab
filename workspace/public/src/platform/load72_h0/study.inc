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

static int study_connect(void)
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
        connect(s,(void *)&peer,sizeof peer)) {
        if (s>=0) close(s);
        return -1;
    }
    return s;
}

#ifdef LOAD_STUDY
#include "load_diag.inc"
#define CHUNK (1U<<20)
#define SLOT_MS (SOAK_DURATION*1000U/6)
#define WORK_MS (SLOT_MS-5000U)
/* Longer than one refused block: 3 s to send and 3 s for its answer. */
#define STALL_MS 10000
/* Shed CPU work here, well below the 65 C stop that ends the run. */
#define SHED_MC 60000
static unsigned char payload[CHUNK], received[CHUNK];

static int healthy_load(void)
{
    uint64_t stamp=life->last_cpu, gauge=life->gauge_end, now=now_ms();
    return !life->failed && !life->returning && !life->stopped &&
        life->battery>=0 && life->battery<42000 && life->peak>0 && life->peak<65000 &&
        fresh(stamp,now,750) && fresh(gauge,now,35000);
}

/* Normal class and priority, like a server process. No affinity. */
static void cpu_step(pid_t parent, unsigned i, uint64_t end)
{
    helper(parent);
    volatile unsigned x=i+1;
    while (now_ms()<end && healthy_load()) {
        for (unsigned j=0;j<65536;j++) x=x*1664525U+1013904223U;
        struct timespec t;
        if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t)) _exit(84);
        life->busy[i]=t.tv_sec*1000+t.tv_nsec/1000000;
        life->work[i]++;
        if (life->peak>=SHED_MC) {
            life->shed++;
            usleep(20000);
        }
    }
    _exit(0);
}

static int take(void *data, size_t n)
{
    return recv(output,data,n,MSG_WAITALL)==(ssize_t)n;
}

/* 0, or the loss code. Nothing here may end the worker. */
static int transfer(int direction)
{
    unsigned char ack=0;
    if (!send_ok(output,direction==1?"T":"R",1)) return LOSS_SEND;
    if (direction==1)
        return !send_ok(output,payload,CHUNK) ? LOSS_SEND :
               !take(&ack,1) || ack!='K' ? LOSS_REPLY : 0;
    return !take(received,CHUNK) || memcmp(received,payload,CHUNK) ? LOSS_REPLY : 0;
}

static int greet(void)
{
    unsigned char hello[32], response[32];
    if (output<0) return LOSS_CONNECT;
    apt_mac("phone",5,hello);
    if (!send_ok(output,hello,sizeof hello)) return LOSS_SEND;
    apt_mac("lab-pc",6,hello);
    return !take(response,32) || unequal((char *)hello,(char *)response,32) ? LOSS_REPLY : 0;
}

/* Paced by TCP itself, never a 1 MiB burst at line rate. */
static void set_rate(unsigned mbit)
{
    uint32_t bytes=mbit*125000;
    life->load_mbit=mbit;
    (void)setsockopt(output,SOL_SOCKET,SO_MAX_PACING_RATE,&bytes,sizeof bytes);
}

static void run_load(void)
{
    study_key();
    signal(SIGPIPE,SIG_IGN);
    while (!life->epoch && !life->returning && !life->stopped) usleep(10000);
    if (!life->epoch || !healthy_load()) _exit(87);
    pid_t owner=getppid(), self=getpid(), trace=fork();
    if (!trace) { helper(self); load_trace(); }
    output=study_connect();
    /* A uid change clears PDEATHSIG. */
    if (drop() || prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=owner) _exit(88);
    wlan_lost(greet());
    for (unsigned i=0;i<CHUNK;i++) payload[i]=record.boot[i%36];
    /* The PC checks direction and at most two workers per summary. The
     * last two steps run four and eight, reported on the console. */
    static const struct { unsigned dir, told, jobs, mbit; } steps[6]=
        {{1,0,0,0},{2,0,0,0},{0,1,1,0},{0,2,2,0},{1,2,4,32},{2,2,8,32}};
    for (unsigned n=0;n<6;n++) {
        uint64_t start=life->epoch+3000+n*SLOT_MS, end=start+WORK_MS, due=start;
        unsigned dir=steps[n].dir, told=steps[n].told, cpus=steps[n].jobs;
        unsigned whole=0, attempts=0, worst=0;
        life->load_deadline=start+STALL_MS;
        while (now_ms()<start && healthy_load()) usleep(5000);
        if (!healthy_load() || (!life->wlan_loss && now_ms()>=start+250)) _exit(90);
        life->load_stage=n+1;
        pid_t parent=getpid(), jobs[LOAD_JOBS];
        for (unsigned i=0;i<cpus;i++) {
            life->work[i]=life->busy[i]=0;
            jobs[i]=fork();
            if (jobs[i]<0) _exit(91);
            if (!jobs[i]) cpu_step(parent,i,end);
        }
        uint64_t last=start, at;
        life->workers=cpus;
        while ((at=now_ms())<end) {
            if (!healthy_load()) _exit(92);
            life->load_deadline=at+STALL_MS;
            if (!dir || life->wlan_loss || at<due) {
                usleep(dir && !life->wlan_loss ? 2000 : 20000);
                continue;
            }
            /* 8, 16, 32, 64 Mbit/s in the two network-only steps. */
            unsigned mbit=steps[n].mbit;
            if (!mbit) mbit=8U<<((at-start)*4/WORK_MS);
            if (mbit!=life->load_mbit) set_rate(mbit);
            due=at+CHUNK*8ULL/(mbit*1000);
            attempts++;
            if (wlan_lost(transfer(dir))) continue;
            at=now_ms();
            if (at-last>worst) worst=at-last;
            if (at<=end) whole++;
            life->load_blocks++;
            last=at;
        }
        life->workers=0;
        life->load_mbit=0;
        for (unsigned i=0;i<cpus;i++) {
            int status;
            if (waitpid(jobs[i],&status,0)!=jobs[i] || status || !life->busy[i]) _exit(95);
        }
        record.seq=n+1;
        record.boot_ms=now_ms();
        record.elapsed_ms=record.boot_ms-start;
        uint32_t result[]={dir,told,WORK_MS,0,life->peak,life->battery,attempts,whole,worst,
            told?life->work[0]:0,told>1?life->work[1]:0,told?life->busy[0]:0,told>1?life->busy[1]:0,
            dir?record.boot_ms-last:0,told?life->worker_gap:0,life->gauge_end};
        memcpy(record.body,result,sizeof result);
        if (!life->wlan_loss && !emit("LD72",sizeof result)) wlan_lost(LOSS_SEND);
        life->load_deadline=start+SLOT_MS+STALL_MS;
        life->load_stage=n+11;
    }
    if (output>=0) close(output);
    life->load_done=1;
    for (;;) pause();
}

/* Runs on the original health tick even while the traffic worker blocks. */
static int load_current(pid_t child)
{
    static unsigned prev[LOAD_JOBS];
    static uint64_t changed[LOAD_JOBS];
    unsigned workers=life->workers;
    uint64_t now=now_ms(), start=life->epoch;
    if (waitpid(child,NULL,WNOHANG) || !healthy_load()) return 0;
    if (!start) return 1;
    if (!life->load_done && now>=(life->load_deadline?life->load_deadline:start+3000+STALL_MS)) return 0;
    for (unsigned i=0;i<LOAD_JOBS;i++) {
        unsigned work=life->work[i];
        if (i>=workers) { changed[i]=0; continue; }
        if (!changed[i]) changed[i]=now;
        unsigned gap=now-changed[i];
        if (gap>=5000) return 0; /* a stuck CPU, not a busy one */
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
        output=study_connect();
        if (output<0) _exit(82);
        slab_sample(&row);
        close(output);
    }
}
#endif
