/* HMAC is the already linked STA1 implementation with a per-boot subkey. */
static unsigned char boot[16];
static int ready;
static void sign_bytes(const void *data,size_t size,unsigned char *mac) { apt_mac(data,size,mac); }
static int unequal(const char *a,const char *b,size_t n)
{
    unsigned d=0;
    for (size_t j=0;j<n;j++) d|=(unsigned char)a[j]^(unsigned char)b[j];
    return d!=0;
}
static void check(int ok,const char *msg)
{
    if (!ok) { dprintf(2,"SOAK wire %s\n",msg); _exit(55); }
}
/* Single writer. Check BOTH original deadlines on arrival and again
 * after the last send. Neither a late reply nor a later good request
 * may clear a stop. Keep receipt time, never the end of a slow send. */
static int contact_window(uint64_t now)
{
    if (!life->stopped && !life->failed && !life->returning && life->epoch &&
        fresh(life->epoch,now,SOAK_DURATION*1000ULL+20000) && contacts_live(now))
        return 1;
    life->stopped=1;
    return 0;
}

static unsigned next_h, pulled;
static uint64_t complete_at;

/* Keep the last reply available for one bounded re-read if it was
 * sent but lost. No second credit, no new timer, all stops stay live. */
static void complete_pull(void)
{
    if (complete_at && !life->failed && !life->done) {
        uint64_t now=now_ms();
        if (now>=complete_at && contact_window(now)) life->done=1;
    }
}

static int record_contact(int op, unsigned cursor, unsigned head, uint64_t received)
{
    if (op=='A') return op;
    uint64_t now=now_ms();
    if (!contact_window(now) || now<received) { life->stopped=1; return 0; }
    unsigned due=(received-life->epoch)/60000*60;
    /* At most one credit per scheduled slot, in order. Diagnostic
     * reads (including W) cannot extend a deadline or finish the run. */
    if (cursor!=pulled || head!=due/30+1 || head!=life->head ||
        now-life->epoch>=due*1000ULL+30000) return 0;
    /* B is emitted only after two H misses and a valid WLAN SSH
     * banner. Credit the beginning of that slot, never USB arrival.
     * A lost H reply may already have advanced next_h. */
    if ((op=='H' || op=='B') && due==next_h) {
        life->lan=op=='H'?received:life->epoch+due*1000ULL;
        next_h+=60;
        if (op=='H') return op;
    }
    if ((op=='U' || op=='B') && next_h==due+60 && head>pulled &&
        (op=='B' || due%300==0 || due==SOAK_DURATION)) {
        life->usb=received;
        pulled=head;
        if (due==SOAK_DURATION) {
            uint64_t cap=life->epoch+SOAK_DURATION*1000ULL+18500;
            complete_at=received+3500<cap?received+3500:cap;
        }
    } else return 0;
    return op;
}
#include "endpoint.inc"

static void radio_wire(const char *address)
{
    unsigned char id[37], material[20]="SK02", key[32];
    check(!fixed_bytes("/wifi.key",apt_key,32) &&
          !fixed_bytes("/proc/sys/kernel/random/boot_id",id,sizeof id),"identity");
    id[36]=0;
    unsigned j=0;
    for (unsigned n=0;n<36;) {
        if (id[n]=='-') { n++;continue; }
        unsigned x;
        check(j<16 && sscanf((char *)id+n,"%2x",&x)==1,"boot");
        boot[j++]=x;n+=2;
    }
    check(j==16,"boot extent");
    memcpy(material+4,boot,16);
    apt_mac(material,sizeof material,key);
    memcpy(apt_key,key,32);
    struct pollfd polls[2]={{server("usb0",canary_device_ip),POLLIN,0},
                           {server("wlan0",address),POLLIN,0}};
    check(!drop(),"drop");
    dprintf(2,"SOAK wire ready\n");
    while (now_ms()<43349000) {
        complete_pull();
        int n=poll(polls,2,complete_at?50:1000);
        if (n<0 && errno==EINTR) continue;
        check(n>=0,"poll");
        for (int k=0;k<2;k++) if (polls[k].revents&POLLIN) {
            int c=accept4(polls[k].fd,NULL,NULL,SOCK_CLOEXEC);
            if (c<0) continue;
            int op=respond(c,k);
            close(c);
            if (op=='A') ready=1;
        }
    }
}
