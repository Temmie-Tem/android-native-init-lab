/* Original RAM observer only. Sysfs reads run independently of module loads,
 * authentication and service teardown. Each lease expires in kernel time. */
#include <pthread.h>
#include <stdatomic.h>
#include "long_proto.h"
struct lw_sampler {
    uint8_t rows[LW_SETS][LW_ROW];
    uint32_t reference[17],origin;
    atomic_uint count, fault, finish;
    int timer,peer;
    pthread_t thread;
    pthread_mutex_t lock;
};
static struct lw_sampler sampler={.timer=-1,.peer=-1,.lock=PTHREAD_MUTEX_INITIALIZER};

static int lw_arm(uint64_t absolute_ms){
    struct itimerspec t={.it_value={absolute_ms/1000,(long)(absolute_ms%1000)*1000000}};
    return timerfd_settime(sampler.timer,TFD_TIMER_ABSTIME,&t,NULL);
}
static void lw_stop(unsigned why){
    pthread_mutex_lock(&sampler.lock);
    if(!sampler.fault)sampler.fault=why;
    if(sampler.timer>=0)lw_arm(1);
    pthread_mutex_unlock(&sampler.lock);
}
static int lw_fresh(void){
    struct pollfd p={sampler.timer,POLLIN,0};
    return !sampler.fault && sampler.count>=2 && sampler.timer>=0 && poll(&p,1,0)==0;
}
static unsigned lw_evaluate(const uint8_t *d,unsigned index){
    const unsigned masks[]={15,112,128};
    static const char driver[32]="qcom-cpufreq-hw";
    for(unsigned i=0;i<3;i++,d+=52)
        if(g_u32(d)||g_u32(d+4)!=masks[i]||g_u32(d+8)||memcmp(d+12,driver,32)||g_u32(d+44)||!g_u32(d+48))
            return LW_SENSOR;
    for(unsigned i=0;i<17;i++,d+=8){
        uint32_t temp=g_u32(d+4);
        if(g_u32(d)||temp>100000)return LW_SENSOR;
#ifdef LW_CPU_45_50
        if(temp>=50000 || (index<2 && temp>45000))return LW_THERMAL;
#else
        if(temp>=40000||(index<2 && temp>38000)||(index>=2 && temp>=sampler.reference[i]+3000))return LW_THERMAL;
        if(index==1)sampler.reference[i]=temp;
#endif
    }
    return LW_OK;
}
#ifdef CANARY_H0_VM
static void lw_vm_read(uint8_t *d,unsigned i){
    unsigned masks[]={15,112,128};
    for(unsigned k=0;k<3;k++){g_put32(d+52*k+4,masks[k]);memcpy(d+52*k+12,"qcom-cpufreq-hw",15);g_put32(d+52*k+48,307200U*(k+1));}
    for(unsigned k=0;k<17;k++)g_put32(d+160+8*k,35000+k);
    char v[32];size_t n=0;
    if(!read_small("/network/lw-case",v,sizeof(v)-1,&n)){v[n]=0;
#ifdef LW_CPU_45_50
        /* Exercise exact entry and running boundaries in the disposable VM. */
        g_put32(d+160,i<2?45000:49000);
        if(!strcmp(v,"hot") && i==12)g_put32(d+160,50000);
        if(!strcmp(v,"warm-entry") && i==0)g_put32(d+160,45001);
#else
        if(!strcmp(v,"hot")&&i==8)g_put32(d+160,38000);
#endif
        if(!strcmp(v,"missing")&&i==0){g_put32(d+156,ENOENT);g_put32(d+160,0);}
        if(!strcmp(v,"stale")&&i==8)usleep(1600000);
        if(!strcmp(v,"stuck")&&i==8)for(;;)pause();}
}
#endif
static void *lw_sample_loop(void *unused){
    (void)unused;
    unsigned previous=0;sampler.origin=now_ms();
    for(unsigned i=0;i<LW_SETS && !sampler.finish && !sampler.fault;i++){
        uint32_t due=sampler.origin+i*1000;
        while(now_ms()<due && !sampler.finish && !sampler.fault){
            struct pollfd peer={sampler.peer,POLLRDHUP,0};
            if(poll(&peer,1,20)<0 || peer.revents&(POLLHUP|POLLRDHUP|POLLERR|POLLNVAL))lw_stop(LW_PEER);
        }
        if(sampler.finish||sampler.fault)break;
        unsigned begin=now_ms();if(begin>=M2_STOP_MS || begin>due+499){lw_stop(LW_TIMING);break;}
        uint8_t row[LW_ROW]={0};g_put32(row,begin);
#ifdef CANARY_H0_VM
        lw_vm_read(row+8,i);
#else
        smp_diagnostics(row+8,0xff);
#endif
        unsigned end=now_ms();g_put32(row+4,end);
        unsigned why=lw_evaluate(row+8,i);
        if(end<begin||end-begin>500||(i&&end-previous>1500))why=LW_TIMING;
        previous=end;
        pthread_mutex_lock(&sampler.lock);
        if(sampler.finish){pthread_mutex_unlock(&sampler.lock);break;}
        if(i>=2 && !sampler.fault && !lw_fresh())why=LW_TIMING;
        if(!sampler.fault && !why && i>=1 && lw_arm(end+1500<M2_STOP_MS?end+1500:M2_STOP_MS))why=LW_SENSOR;
        memcpy(sampler.rows[i],row,sizeof(row));
        if(why && !sampler.fault){sampler.fault=why;lw_arm(1);}
        sampler.count=i+1;
        pthread_mutex_unlock(&sampler.lock);
    }
    if(!sampler.finish&&!sampler.fault)lw_stop(LW_TIMING);
    return NULL;
}
static int lw_start_sampling(int peer){
    sampler.peer=peer;sampler.timer=timerfd_create(CLOCK_BOOTTIME,TFD_CLOEXEC|TFD_NONBLOCK);
    if(sampler.timer<0||lw_arm(1))return EIO;
    if(pthread_create(&sampler.thread,NULL,lw_sample_loop,NULL))return EAGAIN;
    return 0;
}
