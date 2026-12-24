/* Coordinator only. No receiver, ACK, retries or radio-based feed. */
#define OK MODEL_OK
#include "model.h"
#undef OK
static void air_send(const char *line)
{
    unsigned char frame[512];
    size_t n=strlen(line);
    if (n+32>sizeof frame) return;
    memcpy(frame,line,n);
    apt_mac(frame,n,frame+n);
    int fd=witness_socket();
    if (fd>=0) {
        (void)send(fd,frame,n+32,MSG_NOSIGNAL|MSG_DONTWAIT);
        close(fd);
    }
}

static void air_row(const struct sample *r, const struct battery_reading *b)
{
    /* No stop can be owned in this read-only study. Measure the predicates
     * needed for a future experiment without inferring control from detail. */
    struct result d=window((struct reading){
        .soc256=b->raw_soc,.battery_mc=b->battery_mc,.cpu_mc=r->cpu_mc,
        .voltage_uv=b->voltage_uv,.detail=b->detail,.mode=b->mode,
        .age_ms=(int64_t)now_ms()-b->end_ms,
        .wired=(b->ok&0x60)==0x40 && (b->input&0x60)==0x60,
        .protected_path_verified=(b->prot&12)==12
    });
    char msg[440];
    int len=snprintf(msg,sizeof msg,
        "AIR60ROW %.36s %u %lu %u %u %u %d %d %d %u %u %u %u %u %u %d %d %d %s %lld %lld",
        air_boot,r->seq,life->epoch,r->elapsed_ms,r->gauge_ms,b->raw_soc,
        b->battery_mc,r->cpu_mc,b->current_ua,b->voltage_uv,b->detail,b->ok,b->input,
        b->prot,b->mode,!!r->link,!!r->lease_s,d.action,d.check,(long long)d.value,(long long)d.limit);
    if (len>0 && len<(int)sizeof msg) {
        air_send(msg);
        s4_line(2+r->seq,strchr(msg+10,' ')+1);
    }
}

static void air_finish(unsigned kicks, uint64_t now, uint64_t last)
{
    char msg[224];
    snprintf(msg,sizeof msg,"AIR60END %.36s %u %lu %lu %lu %lu %u",
        air_boot,life->head,life->epoch,now,last,life->health,kicks);
    air_send(msg);
}
