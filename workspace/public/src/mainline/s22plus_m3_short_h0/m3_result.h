/* The original RAM observer signs the data. Neither the SSH child nor the
 * load child has access to its key or a reset/control primitive. */
#include "m3_proto.h"
struct m3_trial {
    struct m2_state service;
    uint32_t origin, count, offered, accepted, status, reference[17];
    uint8_t samples[M3_COUNT][M3_SAMPLE_BYTES], ack[M3_ACK_BODY+32];
    size_t ack_used;
    struct m2_msg end;
    uint32_t ended, done, owner_wait;
    int watch_writer;
};
static void m3_stop(struct m3_trial *t, unsigned error) { if(!t->status) {
    t->status=error;
    if(t->watch_writer>=0) {close(t->watch_writer);t->watch_writer=-1;}
} }
static int m3_event(struct m3_trial *t, int fd, uint32_t phase, uint32_t cutoff)
{
    uint8_t f[M3_EVENT_BODY+32]={0};
    memcpy(f,"G0QM3EV1",8);memcpy(f+8,ml030_result_digest,32);
    g_put32(f+40,phase);g_put32(f+44,t->status);g_put32(f+48,t->origin);
    g_put32(f+52,now_ms());g_put32(f+56,cutoff);g_put32(f+60,t->count);g_put32(f+64,t->offered);
    g_tag(f+M3_EVENT_BODY,canary_key,canary_id,M3_EVENT_KIND,f,M3_EVENT_BODY);
    /* A phase is small and atomic with respect to the single writer. Partial
     * publication ends this stream; it can never be offered a second time. */
    if(send(fd,f,sizeof(f),MSG_NOSIGNAL|MSG_DONTWAIT)!=(ssize_t)sizeof(f))return EIO;
    m2_chain(f,sizeof(f));return 0;
}
static void m3_check_peer(struct m3_trial *t,int client)
{
    struct pollfd p={client,POLLIN|POLLRDHUP,0};
    if(poll(&p,1,0)<0 || (p.revents&(POLLHUP|POLLRDHUP|POLLERR))) {m3_stop(t,M3_PEER);return;}
    if(!(p.revents&POLLIN))return;
    if(t->accepted==t->offered) {m3_stop(t,M3_PEER);return;}
    ssize_t n=recv(client,t->ack+t->ack_used,sizeof(t->ack)-t->ack_used,MSG_DONTWAIT);
    if(n<=0) {m3_stop(t,M3_PEER);return;}
    t->ack_used+=(size_t)n;
    if(t->ack_used<sizeof(t->ack))return;
    uint8_t tag[32], zero[32]={0};
    g_tag(tag,canary_key,canary_id,M3_ACK_KIND,t->ack,M3_ACK_BODY);
    if(memcmp(t->ack,"G0QM3AK1",8) || !g_equal(t->ack+8,ml030_result_digest,32) ||
       g_equal(t->ack+44,zero,32) || !g_equal(tag,t->ack+M3_ACK_BODY,32)) {m3_stop(t,M3_PEER);return;}
    if(g_u32(t->ack+40)!=1)m3_stop(t,M3_SSH);
    m2_chain(t->ack,sizeof(t->ack));t->accepted++;t->ack_used=0;
}
static unsigned m3_diag_check(const uint8_t *d,unsigned index,uint32_t *ref)
{
    const uint32_t masks[]={15,112,128};
    static const char driver[32]="qcom-cpufreq-hw";
    for(unsigned i=0;i<3;i++,d+=52)
        if(g_u32(d)||g_u32(d+4)!=masks[i]||g_u32(d+8)||memcmp(d+12,driver,32)||
           g_u32(d+44)||!g_u32(d+48))return M3_SENSOR;
    for(unsigned i=0;i<17;i++,d+=8) {
        uint32_t temp=g_u32(d+4);
        if(g_u32(d)||temp>100000)return M3_SENSOR;
        if(temp>=40000 || (index>=12 && temp>=ref[i]+3000))return M3_HOT;
        if((index==10||index==11) && temp>38000)return M3_WARM;
        if(index==11)ref[i]=temp;
    }
    return M3_OK;
}
#ifdef CANARY_H0_VM
static void m3_model_diag(uint8_t *d,unsigned index)
{
    const uint32_t masks[]={15,112,128};
    for(unsigned i=0;i<3;i++) {
        g_put32(d+52*i+4,masks[i]);memcpy(d+52*i+12,"qcom-cpufreq-hw",15);
        g_put32(d+52*i+48,307200U*(i+1));
    }
    for(unsigned i=0;i<17;i++)g_put32(d+156+8*i+4,35000+30*i);
    char name[32]; size_t n=0;
    if(!read_small("/network/m3-case",name,sizeof(name)-1,&n)) {
        name[n]=0;
        if(index==16 && !strcmp(name,"hot"))g_put32(d+160,38100);
        if(index==16 && !strcmp(name,"missing")) {g_put32(d+156,ENOENT);g_put32(d+160,0);}
        if(index==16 && !strcmp(name,"stale"))usleep(1600000);
        if(index==11 && !strcmp(name,"admission"))g_put32(d+160,38001);
    }
}
#endif
static void m3_measure(struct m3_trial *t,const struct m2_msg *m,struct m2_msg *reply)
{
    unsigned i=t->count;uint32_t begin=(uint32_t)now_ms();
    if(i>=M3_COUNT || m->v[0]!=i || (!i && begin>180000)) {m3_stop(t,M3_TIMING);return;}
    if(!i)t->origin=begin;
    if(begin<t->origin+1000*i || begin>t->origin+1000*i+499 ||
       (i && begin-g_u32(t->samples[i-1]+4)>1500)) {m3_stop(t,M3_TIMING);return;}
    if((i==12 && t->accepted!=1) || (i==24 && t->accepted!=2)) {m3_stop(t,M3_SSH);return;}
    uint8_t *s=t->samples[i];g_put32(s,begin);g_put32(s+8,m->v[1]);g_put32(s+12,i);
#ifdef CANARY_H0_VM
    m3_model_diag(s+16,i);
#else
    smp_diagnostics(s+16,0xff);
#endif
    uint32_t end=(uint32_t)now_ms();g_put32(s+4,end);t->count++;
    unsigned diag=m3_diag_check(s+16,i,t->reference);
    if(diag)m3_stop(t,diag);
    if(end<begin || end-begin>500 || (i && end-g_u32(t->samples[i-1]+4)>1500))m3_stop(t,M3_TIMING);
    reply->v[1]=t->origin;reply->v[2]=end;
}
static int installed_m3_result(int client,const uint8_t *witness)
{
    struct m3_trial trial={0}, *t=&trial;
    struct m2_state *s=&t->service;
    s->conn=s->pidfd=s->watch_fd=-1;t->watch_writer=-1;
    struct in_addr addr;char peer[INET_ADDRSTRLEN];
    s->module_errno=network_root_dev?(uint32_t)installed_modules():ENODEV;
    s->usb_errno=network_root_dev?(uint32_t)base1_usb_peer(client,peer):ENODEV;
    if(inet_pton(AF_INET,canary_device_ip,&addr)==1)s->usb_ip=addr.s_addr;
    if(!network_root_dev || m2_admit(s,client,witness))m3_stop(t,M3_ADMISSION);
    while(s->conn>=0 && !t->done && now_ms()<M2_DONE_MS) {
        struct pollfd p={s->conn,POLLIN,0};
        int ready=poll(&p,1,100);
        if(ready<0 && errno==EINTR)continue;
        if(ready<0){m3_stop(t,M3_PEER);break;}
        m3_check_peer(t,client);
        if(!ready) {
            if(t->count && !t->ended && now_ms()>g_u32(t->samples[t->count-1]+4)+1500 &&
               t->count<M3_COUNT)m3_stop(t,M3_TIMING);
            continue;
        }
        struct m2_msg m,reply={.type=M2_ACK};
        if(recv(s->conn,&m,sizeof(m),0)!=sizeof(m)){m3_stop(t,M3_PEER);break;}
        if(m.type==M2_OWNER && !s->owner) {s->owner=m.v[O_OWNER_PID];s->ns=m2_pidns(s->owner);continue;}
        if(m.type=='v' && s->owner>0 && t->watch_writer<0 && !t->status) {
            int pipefd[2];
            if(pipe2(pipefd,O_CLOEXEC|O_NONBLOCK)){m3_stop(t,M3_PEER);break;}
            t->watch_writer=pipefd[1];int error=m3_watch_send(s->conn,pipefd[0]);close(pipefd[0]);
            if(error){m3_stop(t,M3_PEER);break;}
            continue;
        }
        if(m.type==M3_MEASURE && !t->status) {
            int parent=0;
            if(t->watch_writer<0||!m2_supervisor_ok(s)||!s->ns||s->ns==m2_pidns(getpid())||m2_pidns(s->owner)!=s->ns||
               m2_stat_fields(s->owner,&parent,NULL)||parent!=s->sup)m3_stop(t,M3_ADMISSION);
            else m3_measure(t,&m,&reply);
        } else if(m.type==M3_OFFER && !t->status) {
            unsigned k=t->offered;uint32_t now=(uint32_t)now_ms();
            if(k>=3||m.v[0]!=k||t->count!=2+12*k||t->accepted!=k||s->usb_errno||s->module_errno||
               now-g_u32(t->samples[t->count-1]+4)>1500||m2_listening(s->usb_ip)!=1||
               (k==1 && (!m.v[2]||m.v[2]>3000000)) || (k==2 && !m.v[1]))m3_stop(t,M3_ADMISSION);
            else if(m3_event(t,client,k+1,t->origin+(k+1)*12000)){m3_stop(t,M3_PEER);break;}
            else t->offered++;
        } else if(m.type==M3_END && !t->ended) {
            t->end=m;t->ended=1;if(m.v[0])m3_stop(t,m.v[0]);
        } else if(m.type==M2_DONE) {
            t->owner_wait=m.v[D_OWNER_WAIT];t->done=1;break;
        } else if(!t->status)m3_stop(t,M3_PEER);
        reply.v[0]=t->status;
        if(send(s->conn,&reply,sizeof(reply),MSG_NOSIGNAL|MSG_DONTWAIT)!=sizeof(reply)){m3_stop(t,M3_PEER);break;}
    }
    if(!t->done)m3_stop(t,M3_PEER);
    if(t->watch_writer>=0){close(t->watch_writer);t->watch_writer=-1;}
    struct pollfd alive={s->pidfd,POLLIN,0};
    int exited=s->pidfd>=0 && poll(&alive,1,2000)==1;
    uint32_t remaining=m2_ns_tasks(s->ns);
    if(!t->done||!t->ended||t->owner_wait||remaining||!exited||t->end.v[6]||t->end.v[7])m3_stop(t,M3_CLEANUP);
    if(t->count!=M3_COUNT||t->accepted!=3||t->offered!=3)m3_stop(t,M3_SSH);
    if(t->offered!=t->accepted) {
        /* End only after the unique outstanding acknowledgement, so both peers
         * agree on the chain even for a thermal stop during an SSH attempt. */
        uint64_t until=now_ms()+12000;
        while(t->accepted<t->offered && now_ms()<until && now_ms()<M2_FINAL_MS) {
            m3_check_peer(t,client); if(t->accepted<t->offered)usleep(10000);
        }
        if(t->offered!=t->accepted)return EPROTO;
    }
    if(m3_event(t,client,4,M2_FINAL_MS))return EIO;
    uint8_t finish[M3_FINISH_BODY+32],tag[32];
    deadline=M2_FINAL_MS;
    if(transfer(client,finish,sizeof(finish),0))return EIO;
    g_tag(tag,canary_key,canary_id,M3_FINISH_KIND,finish,M3_FINISH_BODY);
    if(memcmp(finish,"G0QM3FN1",8)||!g_equal(finish+8,ml030_result_digest,32)||
       !g_equal(tag,finish+M3_FINISH_BODY,32))return EPROTO;
    m2_chain(finish,sizeof(finish));
    uint8_t final[M3_FINAL_BODY+32]={0};
    memcpy(final,"G0QM3FL1",8);memcpy(final+8,ml030_result_digest,32);
    g_put32(final+40,now_ms());g_put32(final+44,t->status);g_put32(final+48,t->count);g_put32(final+52,t->origin);
    g_put32(final+56,t->offered);g_put32(final+60,t->accepted);
    g_put32(final+64,exited);g_put32(final+68,remaining);g_put32(final+72,t->owner_wait);
    g_put32(final+76,t->ended);g_put32(final+80,t->done);
    for(unsigned i=0;i<29;i++)g_put32(final+84+4*i,t->end.v[i]);
    uint8_t *gate=final+M3_FINAL_HEADER+sizeof(t->samples);
    memcpy(final+M3_FINAL_HEADER,t->samples,sizeof(t->samples));
#ifdef CANARY_H0_VM
    int gate_error=base1_gate_words("/vm-final-gate",gate);
#else
    int gate_error=base1_gate_words("/sys/module/g0q_ml030/parameters/handoff_final_gate",gate);
#endif
    g_put32(final+200,gate_error);
    g_tag(final+M3_FINAL_BODY,canary_key,canary_id,M3_FINAL_KIND,final,M3_FINAL_BODY);
    if(transfer(client,final,sizeof(final),1))return EIO;
    m2_chain(final,sizeof(final));deadline=M2_RETURN_MS;
    if(t->watch_writer>=0)close(t->watch_writer);
    if(s->conn>=0)close(s->conn);
    if(s->pidfd>=0)close(s->pidfd);
    return 0;
}
