/* Only the station process writes this shared page. The owner reads the
 * terminal journal after reaping it. Blocked workers cannot clear a stop. */
#include <sys/mman.h>
#include "mlme_watch.h"
static struct wifi_watch *lw_station;


static int lw_expired(void){
    struct pollfd p={lw_deadman,POLLIN,0};
    struct pollfd lease={lw_lease_fd,POLLIN,0};
    return lw_deadman<0 || poll(&p,1,0)!=0 || (lw_lease_fd>=0 && poll(&lease,1,0)!=0) || now_ms()>=M2_STOP_MS;
}
static uint32_t lw_lease_end(void){
    /* Use the time before gettime and round down for a conservative absolute bound. */
    uint64_t before=now_ms();
    struct itimerspec t;
    if(lw_lease_fd<0 || timerfd_gettime(lw_lease_fd,&t))return 0;
    uint64_t span=(uint64_t)t.it_value.tv_sec*1000U+t.it_value.tv_nsec/1000000;
    if(!span)return 0;
    return before+span>M2_STOP_MS?M2_STOP_MS:(uint32_t)(before+span);
}
static int lw_valid_lease(void){
    struct itimerspec t;
    return lw_lease_fd>=0 && timerfd_gettime(lw_lease_fd,&t)==0 &&
           (t.it_value.tv_sec || t.it_value.tv_nsec);
}
static int lw_station_note(enum wifi_event event){
    return wifi_note(lw_station,event,(uint32_t)now_ms());
}
static int lw_station_events(struct station *s){
    if(lw_station->sealed)return 0;
    if(lw_expired()||!lw_station->count)return ECANCELED;
    if(wifi_drain(lw_station,(uint32_t)now_ms()))return EPROTO;
#ifndef M2_WIRED_FIXTURE
    int err=mlme_drain(lw_station,(uint32_t)now_ms());
    if(err){lw_station_note(err==ENOLINK?WIFI_DISCONNECTED:WIFI_MONITOR_LOST);return err;}
#endif
    if(!lw_station->bound)return 0;
    if(!lw_valid_lease()){lw_station_note(WIFI_LEASE_CHANGED);return ESTALE;}
    if (s->dhcp<=0) return ECHILD;
    siginfo_t stat={0};
    if(waitid(P_PID,s->dhcp,&stat,WEXITED|WNOHANG|WNOWAIT)||stat.si_pid){
        LOG("DHCP exited code=%d status=%d\n",stat.si_code,stat.si_status);return ECHILD;
    }
    char line[512];
    int rc;
    for(unsigned j=0;j<32;j++){
        rc=dhcp_line(s,line,sizeof(line));
        if(!rc)return 0;
        if(rc<0){LOG("DHCP stream ended, buffered=%zu errno=%d\n",s->used,errno);return EPROTO;}
        if(strncmp(line,"G0QLEASE ",9))continue;
        int gen;char nonce[64],event[32],ip[32],mask[32],gw[32],extra;
        int n=sscanf(line,"G0QLEASE %d %63s %31s %31s %31s %31s %c",&gen,nonce,event,ip,mask,gw,&extra);
        struct in_addr a,b,c;
        if(n!=6||gen!=1||strcmp(nonce,s->nonce[0])||strcmp(event,"renew")||
           inet_pton(AF_INET,ip,&a)!=1||inet_pton(AF_INET,mask,&b)!=1||inet_pton(AF_INET,gw,&c)!=1||
           a.s_addr!=s->ip.s_addr||b.s_addr!=s->mask.s_addr||c.s_addr!=s->gw.s_addr){
            lw_station_note(WIFI_LEASE_CHANGED);return ESTALE;
        }
        if(lw_station_note(WIFI_RENEWED))return EOVERFLOW;
    }
    return EOVERFLOW;
}
static int lw_wpa_datagram(const char *b){
    if(lw_station->sealed)return 0;
    const char *event=strchr(b,'>');
    if(b[0]!='<'||!event)return EPROTO;
    event++;
#define EVENT(name) (!strncmp(event,name,sizeof(name)-1) && (event[sizeof(name)-1]==' ' || event[sizeof(name)-1]=='\n' || !event[sizeof(name)-1]))
    if(EVENT("CTRL-EVENT-CONNECTED")){
#ifdef M2_WIRED_FIXTURE
        /* The VM wired backend has no physical cfg80211 MLME point. */
        if(lw_mlme.connects++ || lw_station_note(WIFI_MLME_CONNECTED))return ENOLINK;
#endif
        return lw_station_note(WIFI_ASSOCIATED)?ENOLINK:0;
    }
    if(EVENT("CTRL-EVENT-DISCONNECTED")||EVENT("CTRL-EVENT-ASSOC-REJECT")||
       EVENT("CTRL-EVENT-TERMINATING")||EVENT("CTRL-EVENT-INTERFACE-DISABLED")){
        lw_station_note(WIFI_DISCONNECTED);return ENOLINK;
    }
#undef EVENT
    return 0;
}
