/* Base v1 uses the already authenticated, same-boot USB stream. */
#define BASE1_READY_SIZE 200
#define BASE1_FINISH_SIZE 144
#define BASE1_FINAL_SIZE 324
#define BASE1_GATE_WORDS 25
#define BASE1_SSH_END_MS 505000

#ifdef CANARY_H0_VM
/* VM-only console diagnostics (never in a handset build): child wait status and /run capacity. */
#include <sys/stat.h>
#include <sys/statvfs.h>
static void base1_vm_run(const char *when)
{
    struct statvfs s;
    if (statvfs("/proc/1/root/run",&s)) { dprintf(2,"G0Q_VM_BASE1_RUN %s errno=%d\n",when,errno); return; }
    dprintf(2,"G0Q_VM_BASE1_RUN %s bsize=%lu blocks=%lu bfree=%lu files=%lu ffree=%lu\n",when,
            (unsigned long)s.f_bsize,(unsigned long)s.f_blocks,(unsigned long)s.f_bfree,
            (unsigned long)s.f_files,(unsigned long)s.f_ffree);
}

/* VM-only S3 fixture: fill the installed root's 256 KiB /run tmpfs until ENOSPC before the
 * Wi-Fi stage. It models an exhausted /run, not wpa_supplicant log growth. */
static void base1_vm_prefill(void)
{
    static const char zero[4096];
    struct stat marker;
    size_t bytes=0;
    int error=0;
    if (stat("/vm-run-prefill",&marker)) return;
    int fd=openat(AT_FDCWD,"/proc/1/root/run/g0q-vm-prefill",O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
    if (fd<0) error=errno;
    while (fd>=0 && !error) {
        ssize_t n=write(fd,zero,sizeof(zero));
        if (n>0) bytes+=(size_t)n;
        else error=n<0?errno:ENOSPC;
    }
    if (fd>=0) close(fd);
    dprintf(2,"G0Q_VM_BASE1_PREFILL bytes=%zu errno=%d\n",bytes,error);
}

/* VM-only listener-failure fixture: exhaust the /run tmpfs inodes (empty files) before the Wi-Fi
 * stage, so the forked serve fails its /run/sshd mkdir after fork and before announcing "R". */
static void base1_vm_prefill_inodes(void)
{
    struct stat marker;
    char name[64];
    unsigned files=0;
    int error=0;
    if (stat("/vm-run-prefill-inodes",&marker)) return;
    while (!error) {
        snprintf(name,sizeof(name),"/proc/1/root/run/g0q-vm-inode-%u",files);
        int fd=openat(AT_FDCWD,name,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
        if (fd<0) error=errno;
        else { close(fd); files++; }
    }
    dprintf(2,"G0Q_VM_BASE1_PREFILL_INODES files=%u errno=%d\n",files,error);
}
#endif

/* A read failure is a separately signed errno, never a synthetic sample. */
static int base1_gate_words(const char *path, uint8_t *fields)
{
    static const char magic[]="g0q-final-gate-v1";
    char buf[sizeof(magic)-1+9*(1+BASE1_GATE_WORDS)+1];
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if (fd<0) return errno;
    ssize_t n=read(fd,buf,sizeof(buf));
    int error=n<0?errno:0;
    if (!error) {
        char extra;
        if (n!=sizeof(buf) || read(fd,&extra,1)!=0 || buf[n-1]!='\n' ||
            memcmp(buf,magic,sizeof(magic)-1)) error=EBADMSG;
    }
    close(fd);
    if (error) return error;
    uint32_t words[1+BASE1_GATE_WORDS];
    const char *p=buf+sizeof(magic)-1;
    for (size_t i=0;i<1+BASE1_GATE_WORDS;i++) {
        uint32_t value=0;
        if (*p++!=' ') return EBADMSG;
        for (unsigned j=0;j<8;j++) {
            unsigned char c=*p++;
            if (c>='0' && c<='9') value=(value<<4)|(c-'0');
            else if (c>='a' && c<='f') value=(value<<4)|(c-'a'+10);
            else return EBADMSG;
        }
        words[i]=value;
    }
    for (size_t i=0;i<1+BASE1_GATE_WORDS;i++) g_put32(fields+4*i,words[i]);
    return 0;
}

static int base1_finish_valid(const uint8_t finish[BASE1_FINISH_SIZE],
                              const uint8_t ready[BASE1_READY_SIZE], const int errors[2])
{
    uint8_t hash[32], tag[32];
    g_hash(ready,BASE1_READY_SIZE,hash);
    g_tag(tag,canary_key,canary_id,34,finish,BASE1_FINISH_SIZE-32);
    if (memcmp(finish,"G0QFIN01",8) || !g_equal(finish+8,hash,32) ||
        !g_equal(finish+BASE1_FINISH_SIZE-32,tag,32)) return 0;
    for (unsigned i=0;i<2;i++) {
        const uint8_t *slot=finish+40+36*i;
        uint32_t disposition=g_u32(slot);
        static const uint8_t empty[32];
        if (disposition>2 || (disposition==0)!=(errors[i]!=0) || g_equal(slot+4,empty,32)) return 0;
    }
    return 1;
}

static int base1_usb_peer(int client, char peer[INET_ADDRSTRLEN])
{
    struct sockaddr_in remote={0}, local={0};
    socklen_t size=sizeof(remote);
    if (getpeername(client,(void *)&remote,&size) || size!=sizeof(remote) || remote.sin_family!=AF_INET ||
        !inet_ntop(AF_INET,&remote.sin_addr,peer,INET_ADDRSTRLEN) || strcmp(peer,canary_host_ip)) return ENODEV;
    size=sizeof(local);
    char address[INET_ADDRSTRLEN];
    if (getsockname(client,(void *)&local,&size) || size!=sizeof(local) || local.sin_family!=AF_INET ||
        local.sin_port!=htons(CANARY_PORT) ||
        !inet_ntop(AF_INET,&local.sin_addr,address,sizeof(address)) || strcmp(address,canary_device_ip)) return ENODEV;
    return 0;
}

static int base1_listener(const char *peer, pid_t *child)
{
    char text[8];
    int error=installed_net_start("/run/net/serve",peer,text,sizeof(text),1,BASE1_SSH_END_MS,child);
    return error ? error : strcmp(text,"R") ? EIO : 0;
}

/* A verified slot's inetd sshd ends a client-closed session through cleanup_exit(255)
 * (an orderly SSH_MSG_DISCONNECT is reported as SSH_ERR_DISCONNECTED). Exit 0 or 255 is a clean close. */
static int base1_clean_close(int status)
{
    /* Same strict test as base1_wire.clean_close: only bits 8..15 may be set, code 0 or 255. */
    unsigned raw=(unsigned)status;
    return !(raw & ~0xff00U) && ((raw>>8)==0 || (raw>>8)==255);
}

/* After a valid finish, a listener whose slot is not verified (disposition 0 or 1) has no further
 * purpose: end it promptly instead of letting serve poll until BOOTTIME 505 s. The bound is a
 * fixed iteration count so it never depends on the clock source. */
static void base1_stop(pid_t child)
{
    if (child <= 0) return;
    kill(child,SIGTERM);
    for (unsigned n=0;n<100;n++) {
        siginfo_t info={0};
        if (waitid(P_PID,(id_t)child,&info,WEXITED|WNOHANG|WNOWAIT)==0 && info.si_pid==child) return;
        usleep(20000);
    }
    kill(child,SIGKILL);
}

static int base1_reap(pid_t child, int *result)
{
    if (child <= 0) return 0;
    while (now_ms()<deadline) {
        int status;
        pid_t got=waitpid(child,&status,WNOHANG);
        if (got==child) {
#ifdef CANARY_H0_VM
            dprintf(2,"G0Q_VM_BASE1_CHILD pid=%d status=0x%x\n",(int)child,(unsigned)status);
#endif
            *result=status; /* raw wait status, carried unchanged in the final record */
            return 0;
        }
        if (got<0 && errno!=EINTR) return errno;
        usleep(20000);
    }
    return ETIMEDOUT;
}

static int installed_base1_result(int client, const uint8_t *witness)
{
    uint8_t ready[BASE1_READY_SIZE]={0}, finish[BASE1_FINISH_SIZE], final[BASE1_FINAL_SIZE]={0};
    struct in_addr ip={0}, gw={0}, mask={0};
    pid_t children[2]={0};
    int closed[2]={0}, errors[2]={ENODEV,ENODEV}; /* USB, LAN */
    char peer[INET_ADDRSTRLEN];
#ifdef CANARY_H0_VM
    if (network_root_dev) { base1_vm_prefill(); base1_vm_prefill_inodes(); }
#endif
    int wifi=installed_wifi(&ip,&gw,&mask);
    if (network_root_dev) {
        errors[0]=base1_usb_peer(client,peer);
        if (!errors[0]) errors[0]=base1_listener(peer,&children[0]);
        errors[1]=wifi ? wifi : base1_listener(NULL,&children[1]);
    }
    memcpy(ready,"G0QRDY01",8);
    memcpy(ready+8,witness+8,128);
    g_put64(ready+136,now_ms());
    g_put32(ready+144,wifi);
    g_put32(ready+148,errors[0]);
    g_put32(ready+152,errors[1]);
    if (!wifi) {
        memcpy(ready+156,&ip,4);
        memcpy(ready+160,&gw,4);
        memcpy(ready+164,&mask,4);
    }
    g_tag(ready+168,canary_key,canary_id,33,ready,168);
#ifdef CANARY_H0_VM
    base1_vm_run("ready");
#endif
    int rc=transfer(client,ready,sizeof(ready),1);
    if (rc) return rc;
    rc=transfer(client,finish,sizeof(finish),0);
    if (rc) return rc;
#ifdef CANARY_H0_VM
    dprintf(2,"G0Q_VM_BASE1_FINISH valid=%d\n",base1_finish_valid(finish,ready,errors));
#endif
    if (!base1_finish_valid(finish,ready,errors)) return EPROTO;
    for (unsigned i=0;i<2;i++)
        if (g_u32(finish+40+36*i)!=2) base1_stop(children[i]);
    for (unsigned i=0;i<2;i++) {
        rc=base1_reap(children[i],&closed[i]);
        if (rc) return rc;
        if (g_u32(finish+40+36*i)==2 && !base1_clean_close(closed[i])) return EPROTO;
    }
#ifdef CANARY_H0_VM
    base1_vm_run("reaped");
#endif
    memcpy(final,"G0QGAT01",8);
    memcpy(final+8,witness+8,128);
    g_hash(finish,sizeof(finish),final+144);
    g_put32(final+176,closed[0]);
    g_put32(final+180,closed[1]);
#if defined(CANARY_H0_VM) && defined(G0Q_BASE_V1_VM_GATE)
    int sample=base1_gate_words("/vm-final-gate",final+188);
#else
    int sample=base1_gate_words("/sys/module/g0q_ml030/parameters/handoff_final_gate",final+188);
#endif
    g_put32(final+184,sample);
    g_put64(final+136,now_ms());
    g_tag(final+292,canary_key,canary_id,35,final,292);
    rc=transfer(client,final,sizeof(final),1);
    if (!rc) {
        uint8_t hashes[128];
        memcpy(hashes,ml030_result_digest,32);
        g_hash(ready,sizeof(ready),hashes+32);
        g_hash(finish,sizeof(finish),hashes+64);
        g_hash(final,sizeof(final),hashes+96);
        g_hash(hashes,sizeof(hashes),ml030_result_digest);
    }
    return rc;
}
