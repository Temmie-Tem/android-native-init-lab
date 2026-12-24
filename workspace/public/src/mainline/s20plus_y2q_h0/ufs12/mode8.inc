// SPDX-License-Identifier: GPL-2.0-only
/* Fixed transition shared by the PCI guest, phone replay and board. No
 * PA readout is used as a gear request. No Query, UTP or reset here. */
struct y8_pa {
    u32 tx, rx, connected_tx, connected_rx, active_tx, active_rx;
    u32 series, power, term_tx, term_rx;
};

static int y8_exact(const char *name, u32 value, u32 expected)
{
    if (value == expected) return 0;
    return y8_fail(name,value,expected,expected,-ERANGE);
}

static int y8_pa_read(struct y8_pa *a)
{
    int rc;
#define GET(field, attr) do { rc = y8_cmd(UIC_CMD_DME_GET,attr,0,&a->field); if (rc) return rc; } while (0)
    GET(tx,PA_TXGEAR);
    GET(rx,PA_RXGEAR);
    GET(connected_tx,PA_CONNECTEDTXDATALANES);
    GET(connected_rx,PA_CONNECTEDRXDATALANES);
    GET(active_tx,PA_ACTIVETXDATALANES);
    GET(active_rx,PA_ACTIVERXDATALANES);
    GET(series,PA_HSSERIES);
    GET(power,PA_PWRMODE);
    GET(term_tx,PA_TXTERMINATION);
    GET(term_rx,PA_RXTERMINATION);
#undef GET
    return 0;
}

static int y8_tuple(const struct y8_pa *a, bool hs)
{
    int rc;
    if ((rc = y8_exact("connected_tx",a->connected_tx,2)) ||
        (rc = y8_exact("connected_rx",a->connected_rx,2)) ||
        (rc = y8_exact("gear_tx",a->tx,hs ? 3 : 1)) ||
        (rc = y8_exact("gear_rx",a->rx,hs ? 3 : 1)))
        return rc;
    /* Series and termination do not select the PWM speed. */
    if (!hs) {
        if ((a->power == 0x55 || a->power == 0x22 ||
             a->power == 0x25 || a->power == 0x52)) return 0;
        return y8_fail("slow_mode_22_25_52_55",a->power,0x22,0x55,-ERANGE);
    }
    if ((rc = y8_exact("active_tx",a->active_tx,2)) ||
        (rc = y8_exact("active_rx",a->active_rx,2)) ||
        (rc = y8_exact("series",a->series,PA_HS_MODE_B)) ||
        (rc = y8_exact("power",a->power,0x11)) ||
        (rc = y8_exact("term_tx",a->term_tx,1)) ||
        (rc = y8_exact("term_rx",a->term_rx,1)))
        return rc;
    return 0;
}

static int y8_timings(u32 g, u32 pg, u32 ta, u32 pta, u32 h8,
                      u32 *target, u32 *sleep)
{
    static const u32 units[] = {0,1,4,8,16,32,100};
    if (!g || g > 6) return y8_fail("granularity",g,1,6,-ERANGE);
    if (!pg || pg > 6) return y8_fail("peer_granularity",pg,1,6,-ERANGE);
    if (!ta || ta > 10000) return y8_fail("tactivate",ta,1,10000,-ERANGE);
    if (!pta || pta > 10000) return y8_fail("peer_tactivate",pta,1,10000,-ERANGE);
    if (h8 > 10000) return y8_fail("hibern8",h8,0,10000,-ERANGE);
    /* Samsung HOST_PA_TACTIVATE quirk. Use physical time, even if the
     * endpoints use different granularities. Never shorten a larger value. */
    *target = ta*units[g]/units[pg]+1;
    if (*target < pta) *target = pta;
    if (*target > 10000) return y8_fail("peer_target",*target,1,10000,-ERANGE);
    /* IYC2 sets 3 at 100us. Preserve larger minima, add a local quantum
     * as in 7.2.11, respecting the maximum representable value. */
    *sleep = (300+units[g]-1)/units[g];
    if (*sleep <= h8) *sleep = h8 < 10000 ? h8+1 : h8;
    return 0;
}

static int y8_transition(void)
{
    static const struct { u16 id, val; } settings[] = {
        {PA_TXHSADAPTTYPE,PA_NO_ADAPT},
        {PA_RXGEAR,3}, {PA_ACTIVERXDATALANES,2}, {PA_RXTERMINATION,1},
        {PA_TXGEAR,3}, {PA_ACTIVETXDATALANES,2}, {PA_TXTERMINATION,1},
        {PA_HSSERIES,PA_HS_MODE_B},
        {PA_PWRMODEUSERDATA0,DL_FC0ProtectionTimeOutVal_Default},
        {PA_PWRMODEUSERDATA1,DL_TC0ReplayTimeOutVal_Default},
        {PA_PWRMODEUSERDATA2,DL_AFC0ReqTimeOutVal_Default},
        {PA_PWRMODEUSERDATA3,DL_FC1ProtectionTimeOutVal_Default},
        {PA_PWRMODEUSERDATA4,DL_TC1ReplayTimeOutVal_Default},
        {PA_PWRMODEUSERDATA5,DL_AFC1ReqTimeOutVal_Default},
        {DME_LocalFC0ProtectionTimeOutVal,DL_FC0ProtectionTimeOutVal_Default},
        {DME_LocalTC0ReplayTimeOutVal,DL_TC0ReplayTimeOutVal_Default},
        {DME_LocalAFC0ReqTimeOutVal,DL_AFC0ReqTimeOutVal_Default},
    };
    struct y8_pa a;
    u32 max_rx, max_tx, g, pg, ta, pta, h8, ph8, target, sleep, v;
    int rc;
#define TRY(expr) do { rc = (expr); if (rc) return rc; } while (0)
#define LOCAL(attr,dst) TRY(y8_cmd(UIC_CMD_DME_GET,attr,0,&dst))
#define PEER(attr,dst) TRY(y8_cmd(UIC_CMD_DME_PEER_GET,attr,0,&dst))
    TRY(y8_stage("slow-pa"));
    TRY(y8_pa_read(&a));
    y8_report_pa("slow",&a);
    TRY(y8_tuple(&a,false));
    LOCAL(PA_MAXRXHSGEAR,max_rx);
    PEER(PA_MAXRXHSGEAR,max_tx);
    if (max_rx < 3) return y8_fail("max_rx",max_rx,3,0xff,-ERANGE);
    if (max_tx < 3) return y8_fail("peer_max_rx",max_tx,3,0xff,-ERANGE);
    LOCAL(PA_GRANULARITY,g);
    PEER(PA_GRANULARITY,pg);
    LOCAL(PA_TACTIVATE,ta);
    PEER(PA_TACTIVATE,pta);
    LOCAL(PA_HIBERN8TIME,h8);
    PEER(PA_HIBERN8TIME,ph8);
    TRY(y8_timings(g,pg,ta,pta,h8,&target,&sleep));
    y8_report_time(g,pg,ta,pta,h8,ph8,target,sleep);
    TRY(y8_stage("hs-prepare"));
    TRY(y8_clocks());
    if (target != pta)
        TRY(y8_cmd(UIC_CMD_DME_PEER_SET,PA_TACTIVATE,target,NULL));
    if (sleep != h8)
        TRY(y8_cmd(UIC_CMD_DME_SET,PA_HIBERN8TIME,sleep,NULL));
    PEER(PA_TACTIVATE,v);
    if (v < target) return y8_fail("peer_tactivate_read",v,target,10000,-ERANGE);
    LOCAL(PA_HIBERN8TIME,v);
    if (v < sleep) return y8_fail("hibern8_read",v,sleep,10000,-ERANGE);
    for (unsigned int i = 0; i < ARRAY_SIZE(settings); i++)
        TRY(y8_cmd(UIC_CMD_DME_SET,settings[i].id,settings[i].val,NULL));
    TRY(y8_stage("power-mode"));
    TRY(y8_cmd(UIC_CMD_DME_SET,PA_PWRMODE,0x11,NULL));
    TRY(y8_stage("hs-pa"));
    TRY(y8_pa_read(&a));
    y8_report_pa("hs",&a);
    TRY(y8_tuple(&a,true));
#undef PEER
#undef LOCAL
#undef TRY
    return 0;
}
