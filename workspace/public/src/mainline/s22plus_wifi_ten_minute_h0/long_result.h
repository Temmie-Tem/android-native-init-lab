#include "thermal.h"
struct lw_trial {
    struct m2_state service;
    unsigned offered, acknowledged, completed, first, last;
    unsigned slot_end, offer_ms, n_events, done, stopped;
    uint32_t ip,gw,mask;
    struct m2_msg slots[LW_SLOTS], stop, finish;
    struct wifi_entry events[WIFI_EVENTS_MAX];
    uint8_t ack[LW_ACK_BODY+32];size_t ack_used;
};

static int lw_event(struct lw_trial *t,int peer,unsigned phase,unsigned reason,uint32_t cutoff){
    uint8_t f[LW_EVENT_BODY+32]={0};
    memcpy(f,"G0QLWE01",8);memcpy(f+8,ml030_result_digest,32);
    g_put32(f+40,phase);g_put32(f+44,reason);g_put32(f+48,now_ms());g_put32(f+52,cutoff);
    g_put32(f+56,t->first);g_put32(f+60,t->last);g_put32(f+64,sampler.count);
    memcpy(f+68,&t->ip,4);memcpy(f+72,&t->gw,4);memcpy(f+76,&t->mask,4);
    g_tag(f+LW_EVENT_BODY,canary_key,canary_id,61,f,LW_EVENT_BODY);
    if(send(peer,f,sizeof(f),MSG_NOSIGNAL|MSG_DONTWAIT)!=sizeof(f))return EIO;
    m2_chain(f,sizeof(f));return 0;
}
static int lw_peer_ack(struct lw_trial *t,int peer){
    struct pollfd p={peer,POLLIN|POLLRDHUP,0};
    if(poll(&p,1,0)<0 || (p.revents&(POLLHUP|POLLERR|POLLRDHUP)))return EPIPE;
    if(!(p.revents&POLLIN))return 0;
    if(t->acknowledged>=t->offered)return EPROTO;
    ssize_t n=recv(peer,t->ack+t->ack_used,sizeof(t->ack)-t->ack_used,MSG_DONTWAIT);
    if(n<=0)return EIO;
    t->ack_used+=n;if(t->ack_used!=sizeof(t->ack))return 0;
    uint8_t tag[32],zero[32]={0};g_tag(tag,canary_key,canary_id,62,t->ack,LW_ACK_BODY);
    if(memcmp(t->ack,"G0QLWA01",8)||!g_equal(t->ack+8,ml030_result_digest,32)||
       g_equal(t->ack+44,zero,32)||!g_equal(tag,t->ack+LW_ACK_BODY,32))return EPROTO;
    if(g_u32(t->ack+40)!=1)lw_stop(LW_SSH);
    t->acknowledged++;t->ack_used=0;m2_chain(t->ack,sizeof(t->ack));return 0;
}
static int lw_station_stopped(struct m2_state *s){
    struct pollfd p={s->watch_fd,POLLIN,0};return s->watch_fd<0 || poll(&p,1,0)!=0;
}
static int lw_offer(struct lw_trial *t,int peer,const struct m2_msg *m){
    struct m2_state *s=&t->service;unsigned k=t->offered,now=now_ms();
    if(k>=LW_SLOTS||m->v[0]!=k||t->completed!=k||t->acknowledged!=k||
       m->v[1]!=lw_limit(k,t->first,t->last)||now>=m->v[1]||m->v[1]>=m->v[5]||m->v[5]>M2_STOP_MS||sampler.count<2)return EINVAL;
    if(k==0){t->ip=m->v[2];t->gw=m->v[3];t->mask=m->v[4];}
    if(m->v[2]!=t->ip||m->v[3]!=t->gw||m->v[4]!=t->mask||!t->ip||!t->gw||!t->mask)return EINVAL;
    uint32_t due=t->first+60000U*lw_minute(k);
    if(k && !lw_usb(k) && (now<due||now>due+2000))return ETIMEDOUT;
    struct m2_msg phase={.type=M2_PHASE};
    phase.v[P_PHASE]=M2_BASELINE_READY;phase.v[P_IP]=t->ip;phase.v[P_MASK]=t->mask;
    if(m2_checks(s,&phase)!=m2_required(s,M2_BASELINE_READY))return EPROTO;
    uint32_t lock_limit=now_ms()+50;
    while(flock(s->watch_fd,LOCK_EX|LOCK_NB)){
        if((errno!=EWOULDBLOCK && errno!=EINTR) || now_ms()>=lock_limit ||
           now_ms()>=m->v[1] || !lw_fresh() || lw_station_stopped(s))return EBUSY;
        usleep(1000);
    }
    now=now_ms();
    pthread_mutex_lock(&sampler.lock);
    unsigned ok=now<m->v[1] && (!k||lw_usb(k)||now<=due+2000) && lw_fresh() && !lw_station_stopped(s) && !lw_event(t,peer,k,LW_OK,m->v[1]);
    pthread_mutex_unlock(&sampler.lock);
    if(flock(s->watch_fd,LOCK_UN)||!ok)return EIO;
    t->slot_end=m->v[1];t->offer_ms=now;t->offered++;return 0;
}
static int lw_record_slot(struct lw_trial *t,int peer,const struct m2_msg *m){
    unsigned k=t->completed;if(k>=LW_SLOTS||k+1!=t->offered||k!=m->v[S_INDEX])return EINVAL;
    t->slots[k]=*m;
    unsigned start=m->v[S_OPEN_MS],end=m->v[S_CLOSE_MS],wait=m->v[S_WAIT];
    if(start<t->offer_ms||end<start||end>t->slot_end||m->v[S_OPENED]!=1||m->v[S_ELIGIBLE]!=1||
       m->v[S_WRONG]||m->v[S_SURVIVORS]||(wait!=0&&wait!=(255U<<8)))return EPROTO;
    if(k && !lw_usb(k) && start>t->first+60000U*lw_minute(k)+2000)return ETIMEDOUT;
    while(t->acknowledged<t->offered && now_ms()<t->slot_end && !sampler.fault){
        if(lw_peer_ack(t,peer))return EPIPE;
        if(t->acknowledged<t->offered)usleep(5000);
    }
    if(t->acknowledged!=t->offered||sampler.fault)return EPROTO;
    if(!k)t->first=end;
    t->last=end;t->completed++;return 0;
}
static uint8_t lw_final[LW_FINAL_BODY+32];
static int lw_final_exchange(struct lw_trial *t,int peer,unsigned exited,unsigned remaining){
    if(t->offered!=t->acknowledged){
        while(t->offered!=t->acknowledged && now_ms()<t->slot_end && now_ms()<M2_FINAL_MS){
            if(lw_peer_ack(t,peer))return EPROTO;
            if(t->offered!=t->acknowledged)usleep(5000);
        }
        if(t->offered!=t->acknowledged)return ETIMEDOUT;
    }
    if(now_ms()>=M2_FINAL_MS || lw_event(t,peer,LW_SLOTS,sampler.fault,M2_FINAL_MS))return EIO;
    uint8_t finish[72],tag[32];
    deadline=M2_FINAL_MS;if(transfer(peer,finish,sizeof(finish),0))return EIO;
    g_tag(tag,canary_key,canary_id,63,finish,40);
    if(memcmp(finish,"G0QLWF01",8)||!g_equal(finish+8,ml030_result_digest,32)||!g_equal(tag,finish+40,32))return EPROTO;
    m2_chain(finish,sizeof(finish));
    uint8_t *f=lw_final;
#ifdef LW_CPU_45_50
    memcpy(f,"G0QLWZ02",8);
#else
    memcpy(f,"G0QLWZ01",8);
#endif
    memcpy(f+8,ml030_result_digest,32);
    unsigned count=sampler.count;
    g_put32(f+40,now_ms());g_put32(f+44,sampler.fault);g_put32(f+48,count);g_put32(f+52,t->n_events);
    g_put32(f+56,t->offered);g_put32(f+60,t->acknowledged);g_put32(f+64,t->completed);g_put32(f+68,t->stopped);
    g_put32(f+72,t->done);g_put32(f+76,exited);g_put32(f+80,remaining);g_put32(f+84,t->finish.v[D_OWNER_WAIT]);
    g_put32(f+88,t->stop.v[T_STATUS]);g_put32(f+92,t->stop.v[T_MONITOR_ERRNO]);g_put32(f+96,t->stop.v[T_SURVIVORS]);
    g_put32(f+100,t->stop.v[T_ORPHANS]);g_put32(f+104,t->stop.v[T_ASSOC_TOTAL]);
    g_put32(f+108,t->first);g_put32(f+112,t->last);
    g_put32(f+116,t->stop.v[T_STATION]|t->stop.v[T_USB_LISTENER]|t->stop.v[T_LAN_LISTENER]);
    unsigned at=LW_FINAL_HEAD;
    for(unsigned j=0;j<LW_SLOTS;j++,at+=28)
        for(unsigned k=0;k<7;k++)g_put32(f+at+4*k,t->slots[j].v[S_OPENED+k]);
    for(unsigned i=0;i<t->n_events;i++){
        g_put32(f+at+8*i,t->events[i].ms);g_put32(f+at+8*i+4,t->events[i].kind);
    }
    at+=WIFI_EVENTS_MAX*8;memcpy(f+at,sampler.rows,count*LW_ROW);at+=LW_SETS*LW_ROW;
#ifdef CANARY_H0_VM
    int err=base1_gate_words("/vm-final-gate",f+at);
#else
    int err=base1_gate_words("/sys/module/g0q_ml030/parameters/handoff_final_gate",f+at);
#endif
    g_put32(f+120,err);
    g_tag(f+LW_FINAL_BODY,canary_key,canary_id,64,f,LW_FINAL_BODY);
    if(transfer(peer,f,sizeof(lw_final),1))return EIO;
    m2_chain(f,sizeof(lw_final));deadline=M2_RETURN_MS;return 0;
}
static int lw_result(int peer,const uint8_t *witness){
    struct lw_trial t={0};struct m2_state *s=&t.service;s->conn=s->pidfd=s->watch_fd=-1;
    struct in_addr ip;char name[INET_ADDRSTRLEN];int sampling=0;
    if(!network_root_dev)lw_stop(LW_ADMISSION);
    else if(lw_start_sampling(peer))lw_stop(LW_SENSOR);
    else{
        sampling=1;
        while(sampler.count<2&&!sampler.fault&&now_ms()<M2_ADMIT_MS)usleep(5000);
        if(sampler.count<2)lw_stop(LW_SENSOR);
    }
    if(!sampler.fault){
        s->usb_errno=base1_usb_peer(peer,name);
        if(inet_pton(AF_INET,canary_device_ip,&ip)==1)s->usb_ip=ip.s_addr;
        s->module_errno=installed_modules();
        if(s->usb_errno||s->module_errno||!s->usb_ip)lw_stop(LW_ADMISSION);
    }
    if(!sampler.fault && m2_admit(s,peer,witness))lw_stop(LW_ADMISSION);
    while(s->conn>=0&&!t.done&&now_ms()<M2_DONE_MS){
        if(sampler.count>=2 && !sampler.fault){
            struct pollfd timer={sampler.timer,POLLIN,0};
            if(poll(&timer,1,0)!=0)lw_stop(LW_TIMING);
        }
        if(lw_peer_ack(&t,peer))lw_stop(LW_PEER);
        struct pollfd p={s->conn,POLLIN,0};
        int ready=poll(&p,1,30);if(ready<0&&errno==EINTR)continue;
        if(ready<0)break;
        if(!ready)continue;
        struct m2_msg m,reply={.type=M2_ACK};
        if(recv(s->conn,&m,sizeof(m),MSG_DONTWAIT)!=sizeof(m))break;
        if(m.type==M2_OWNER&&!s->owner){s->owner=m.v[0];s->ns=m2_pidns(s->owner);continue;}
        if(m.type==M2_WATCH&&s->watch_fd<0){s->watch_fd=m2_receive_watch(s->conn);if(s->watch_fd<0)lw_stop(LW_ADMISSION);}
        else if(m.type==LW_FD && s->watch_fd>=0 && sampler.timer>=0){
            if(lw_pass_timer(s->conn,sampler.timer))break;
            continue;
        }else if(m.type==LW_OFFER){if(!sampler.fault&&lw_offer(&t,peer,&m))lw_stop(LW_STATION);}
        else if(m.type==LW_SLOT){if(!sampler.fault&&lw_record_slot(&t,peer,&m))lw_stop(LW_SSH);}
        else if(m.type==LW_EVENTS){
            unsigned idx=m.v[0],n=m.v[1];
            if(idx!=t.n_events||n>20||idx+n>WIFI_EVENTS_MAX)lw_stop(LW_STATION);
            else for(unsigned j=0;j<n;j++)t.events[t.n_events++]=(struct wifi_entry){m.v[2+2*j],m.v[3+2*j]};
        }else if(m.type==M2_STOPPED&&!t.stopped){
            t.stop=m;t.stopped=1;if(m.v[T_STATUS]||m.v[T_MONITOR_ERRNO])lw_stop(LW_STATION);
        }else if(m.type==M2_DONE){t.finish=m;t.done=1;break;}
        else lw_stop(LW_ADMISSION);
        reply.v[0]=sampler.fault;
        if(send(s->conn,&reply,sizeof(reply),MSG_NOSIGNAL|MSG_DONTWAIT)!=sizeof(reply))break;
    }
    if(!t.done||!t.stopped)lw_stop(LW_CLEANUP);
    if(t.completed!=LW_SLOTS)lw_stop(LW_SSH);
    while(!sampler.fault && t.completed==LW_SLOTS && now_ms()<M2_STOP_MS){
        unsigned n=sampler.count;
        if(n && g_u32(sampler.rows[n-1]+4)>=t.last)break;
        if(!lw_fresh()){lw_stop(LW_TIMING);break;}
        usleep(10000);
    }
    pthread_mutex_lock(&sampler.lock);sampler.finish=1;pthread_mutex_unlock(&sampler.lock);
    if(sampling){
        /* A wedged reader cannot delay fallback or race a final payload. */
        struct timespec limit;clock_gettime(CLOCK_MONOTONIC,&limit);limit.tv_sec+=1;
        if(pthread_clockjoin_np(sampler.thread,NULL,CLOCK_MONOTONIC,&limit))lw_stop(LW_TIMING);
    }
    struct pollfd alive={s->pidfd,POLLIN,0};unsigned exited=s->pidfd>=0&&poll(&alive,1,1000)==1;
    unsigned left=m2_ns_tasks(s->ns);
    if(!exited||left||t.finish.v[D_OWNER_WAIT]||t.stop.v[T_SURVIVORS]||t.stop.v[T_ORPHANS])lw_stop(LW_CLEANUP);
    int err=lw_final_exchange(&t,peer,exited,left);
    if(sampler.timer>=0)close(sampler.timer);
    if(s->watch_fd>=0)close(s->watch_fd);
    if(s->pidfd>=0)close(s->pidfd);
    if(s->conn>=0)close(s->conn);
    return err;
}
