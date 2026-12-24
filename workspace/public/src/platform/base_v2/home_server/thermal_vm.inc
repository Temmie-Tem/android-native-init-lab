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
