/* Station-model-only. Reuse the RAM sampler's latch and deadline.
 * The operator shell, the controller and the disk have no such trigger. */
#include "server_heat.h"
static void s4_end(const char *name,int measured,int limit,uint64_t when)
{
    dprintf(2,"HEAT_END check=%s measured=%d limit=%d\n",name,measured,limit);
}
#include "thermal.inc"
static void inject_heat(int parent)
{
    static int begun;
    int revoke=!access("/withdraw-apt",F_OK);
    if(revoke || !access("/withdraw-idle",F_OK)){
        if (!access(revoke?"/heat-unpack":"/heat-rest",F_OK) && s7_busy(parent)==revoke) {
            /* The kernel latch must work without owner credentials other
             * than real RAM root. Confirm counts cannot advance afterwards. */
            pid_t p=fork();
            OK(p>=0);
            if(!p){
                close(handle(S7_RAM "withdrawn",O_WRONLY|O_CREAT));
                put(WINDOW,"withdraw");
                _exit(0);
            }
            successful(p);
            unsigned sent;
            char line[200];
            get(WINDOW,line,sizeof line);
            EQ(sscanf(line,"%u",&sent),1);
            dprintf(2,"WITHDRAW_NOW busy=%d sent=%u\n",revoke,sent);
        }
        return;
    }
    if(!access("/silent",F_OK))return;
    if (!access("/with-renew",F_OK) && now_ms()-s7_lease.issued>=RENEW_SECONDS*1000) EQ(vm_permit(),0);
    int apt=!access("/heat-apt",F_OK);
    if (!begun && (apt || !access("/heat-idle",F_OK))) {
        int busy=s7_busy(parent);
        if (apt && !access("/heat-unpack",F_OK) && busy==1) begun=1;
        if (!apt && !access("/heat-rest",F_OK) && !busy) begun=1;
    }
    if (!begun || life->slot_heat) return;
    life->peak=S4_CPU_DRAIN_MC;
    heat_close(life->peak);
    if (life->slot_heat) {
        int busy=s7_busy(parent);
        EQ(busy,apt);
        dprintf(2,"HEAT_LATCH start=%llu busy=%d limit=%d\n",
                (unsigned long long)life->heat_at,busy,S4_DRAIN_MS);
    }
}
