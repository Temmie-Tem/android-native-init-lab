static int lw_call(int fd,struct m2_msg *m,struct m2_msg *reply,uint64_t until){
    int err=msg_send(fd,m);
    if(!err)err=msg_recv(fd,reply,until);
    if(err||reply->type!=M2_ACK)return EPROTO;
    return reply->v[0]?ECANCELED:0;
}
static int lw_run_slots(struct owner *o,struct m2_msg lease){
    struct in_addr peer;
    if(inet_pton(AF_INET,G0Q_LAN_PEER,&peer)!=1)return EINVAL;
    uint32_t first=0,last=0;
    lease.type=LW_OFFER;
    /* The signed observer rechecks these retained lease coordinates for
     * every individual offer, using the actual USB and WLAN listeners. */
    struct m2_msg req,reply;
    for(unsigned k=0;k<LW_SLOTS;k++){
        uint32_t due=k && !lw_usb(k)?first+60000U*lw_minute(k):0;
        while(now_ms()<due && !station_stopped())usleep(10000);
        uint32_t end=lw_limit(k,first,last);
        if(station_stopped()||now_ms()+2500>=end || (due && now_ms()>due+1800))return ETIMEDOUT;
        if(checkpoint(o,M2_BASELINE_READY,now_ms()+1000))return ENOLINK;
        req=make(LW_OFFER);req.v[0]=k;req.v[1]=end;
        req.v[2]=lease.v[3];req.v[3]=lease.v[4];req.v[4]=lease.v[5];
#ifdef M2_WIRED_FIXTURE
        char fixture[32];
        if(k==0 && !read_line("/run/net/lw-case",fixture,sizeof(fixture)) &&
           !strcmp(fixture,"lease-cutoff")){
            struct itimerspec short_lease={.it_value={0,5000000}};
            if(timerfd_settime(lw_lease_fd,0,&short_lease,NULL))return errno;
        }
#endif
        req.v[5]=lw_lease_end();
        if(!req.v[5] || end>=req.v[5])return ESTALE;
        if(lw_call(o->obs,&req,&reply,end))return EPROTO;
        req=make('S');
        req.v[0]=end-1700;req.v[1]=end-1000;req.v[2]=end-400;
        if(station_stopped() || end>=lw_lease_end() || ask(lw_usb(k)?&o->usb:&o->lan,&req,&reply,end) || reply.type!='S')return EPROTO;
        req=reply;req.type=LW_SLOT;req.v[S_INDEX]=k;
        last=req.v[S_CLOSE_MS];if(!k)first=last;
        if(lw_call(o->obs,&req,&reply,end) || station_stopped())return EPROTO;
    }
    req=make(LW_SEAL);
    if(ask(&o->station,&req,&reply,now_ms()+1000)||reply.type!=LW_SEAL||reply.v[0])return EPROTO;
    return 0;
}
static int lw_send_journal(int obs){
    for(unsigned i=0;i<lw_station->count;i+=20){
        struct m2_msg m=make(LW_EVENTS),ack;
        m.v[0]=i;m.v[1]=lw_station->count-i>20?20:lw_station->count-i;
        for(unsigned k=0;k<m.v[1];k++){m.v[2+k*2]=lw_station->events[i+k].ms;m.v[3+k*2]=lw_station->events[i+k].kind;}
        if(msg_send(obs,&m)||msg_recv(obs,&ack,now_ms()+1000)||ack.type!=M2_ACK)return EIO;
    }
    return 0;
}
