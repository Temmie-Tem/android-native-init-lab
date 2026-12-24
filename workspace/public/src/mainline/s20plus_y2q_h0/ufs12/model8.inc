// SPDX-License-Identifier: GPL-2.0-only
/* Only the UIC registers are synthetic. DMA, sd, list ownership, clocks
 * in the guardian and the timeouts still use the ordinary guest paths. */
struct y8_reg { u16 id; u32 v; };
#ifdef Y9
static const struct y8_reg cold_pa[] = {
#else
static struct y8_reg model_pa[] = {
#endif
    {PA_TXGEAR,1},{PA_RXGEAR,1},{PA_CONNECTEDTXDATALANES,2},{PA_CONNECTEDRXDATALANES,2},
    {PA_ACTIVETXDATALANES,1},{PA_ACTIVERXDATALANES,1},{PA_HSSERIES,1},{PA_PWRMODE,0x55},
    {PA_TXTERMINATION,0},{PA_RXTERMINATION,0},
#ifdef Y9
    {PA_MAXRXHSGEAR,3},{PA_GRANULARITY,6},{PA_TACTIVATE,2},{PA_HIBERN8TIME,2},
    {0xd002,0x12c0200},{0x9007,12},{PA_PACPFRAMECOUNT,3},{PA_PACPERRORCOUNT,0},
#else
    {PA_MAXRXHSGEAR,4},
    {PA_GRANULARITY,6},{PA_TACTIVATE,10},{PA_HIBERN8TIME,2},
    {0xd002,0x12c0200},{0x9007,12},{PA_PACPFRAMECOUNT,0},{PA_PACPERRORCOUNT,0},
#endif
};
static u32 sim_regs[64] = {[0x30/4]=15,[0xc0/4]=300,[0xdc/4]=0x1c00052c};
#ifdef Y9
static struct y8_reg model_pa[ARRAY_SIZE(cold_pa)];
static u32 sim_peer_ta;
static void y9_cold_regs(void)
{
    memcpy(model_pa,cold_pa,sizeof(model_pa));
    sim_peer_ta = 1;
    sim_regs[0x30/4] = 15;
    sim_regs[0x20/4] = 0;
}
#else
static u32 sim_peer_ta = 10;
#endif

static u32 y8_reg_read(u32 reg)
{
    return sim_regs[reg/4];
}

static void y8_reg_write(u32 val, u32 reg)
{
    u32 *is = sim_regs+8, *ret = sim_regs+0x98/4, *data = sim_regs+0x9c/4;
    u16 id;
    if (reg == 0x20) {
        if (!inject("stuck-uic")) *is &= ~val;
        return;
    }
    sim_regs[reg/4] = val;
    if (reg != 0x90) return;
    id = sim_regs[0x94/4] >> 16;
    *is |= UIC_COMMAND_COMPL;
    for (int i = 0; i < ARRAY_SIZE(model_pa); i++) {
        if (id != model_pa[i].id) continue;
        if (val == 1 || val == 3) *data = model_pa[i].v;
        if (val == 2) model_pa[i].v = *data;
    }
    if (val == 3 && id == PA_TACTIVATE) *data = sim_peer_ta;
    if (val == 4 && id == PA_TACTIVATE) sim_peer_ta = *data;
    if (inject("low-gear") && val == 3 && id == PA_MAXRXHSGEAR) *data = 2;
    if (inject("bad-timing") && val == 3 && id == PA_GRANULARITY) *data = 0;
    if (inject("no-counter") && id == PA_PACPERRORCOUNT) *ret = 1;
    if (inject("set-fail") && id == PA_HSSERIES && val == 2) *ret = 2;
    if (id == PA_PWRMODE && val == 2) {
#ifdef Y9
        for (int i=0; i<ARRAY_SIZE(model_pa); i++)
            if (model_pa[i].id == PA_PACPFRAMECOUNT) model_pa[i].v = 10;
        if (inject("recover-pm") && y9_second) *ret = 9;
#endif
        if (!inject("no-upms")) *is |= UIC_POWER_MODE;
        if (inject("upms-only")) *is &= ~UIC_COMMAND_COMPL;
        if (inject("pm-ue")) *is |= UIC_ERROR;
        if (inject("pm-result")) *ret = 9;
        sim_regs[0x30/4] = inject("remote") ? 0x20f : 0x10f;
    }
    if (id == PA_ACTIVETXDATALANES && val == 1 && inject("one-tx"))
        *data = 1;
}
