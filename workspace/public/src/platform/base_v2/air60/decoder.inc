/* P3 is private between the read-only module and its sole consumer. */
struct battery_reading {
    unsigned end_ms, voltage_uv, detail, raw_soc, ok, input, prot, mode;
    int battery_mc, current_ua, soc, charging;
};

static void s4_end(const char *, int64_t, int64_t, uint64_t);
static int battery_decode(struct battery_reading *out, const char *line,
                          unsigned expected, uint64_t before, uint64_t after)
{
    unsigned ordinal,soc,voltage,current,detail,ok,input,prot,mode;
    unsigned long long begin,end;
    int processed,stage,rc;
    char extra;
#define NEED(cond,name,value,limit) do { if (!(cond)) { \
    s4_end(name,value,limit,after); return 0; } } while (0)
    if (sscanf(line,"E1 %d %d%c",&stage,&rc,&extra)==2) {
        NEED(0,stage==4 ? "gauge_charger_io" : "meter_io",rc,0);
    }
    int n=sscanf(line,"P3 %u %llu %llu %d %u %u %u %u %u %u %u %u%c",&ordinal,
        &begin,&end,&processed,&soc,&voltage,&current,&detail,&ok,&input,&prot,&mode,&extra);
    NEED(n==12,"meter_fields",n,12);
    NEED(ordinal==expected,"meter_seq",ordinal,expected);
    NEED(begin>=before,"meter_begin",begin,before);
    NEED(end>=begin,"meter_end_min",end,begin);
    NEED(end<=after,"meter_end_max",end,after);
    NEED(end-before<=3000,"meter_ms",end-before,3000);
    NEED(end<=UINT32_MAX,"meter_ms_range",end,UINT32_MAX);
#define WIDTH(x,max) NEED((x)<=max,#x "_range",x,max)
    WIDTH(soc,65535); WIDTH(voltage,65535); WIDTH(current,65535);
    WIDTH(detail,255); WIDTH(ok,255); WIDTH(input,255); WIDTH(prot,255); WIDTH(mode,255);
#undef WIDTH
    int deci=-1;
    for (size_t i=0;i<sizeof(pc_cal)/sizeof(pc_cal[0]);i++)
        if (pc_cal[i].processed==processed) { deci=pc_cal[i].deci; break; }
    unsigned uv=voltage*625U/8U, code=detail&15U;
    NEED(deci>=0,"temperature_map_member",processed,1);
    NEED(deci<450,"battery_mc_lt",deci*100,45000);
    NEED(uv>=2000000,"voltage_uv_min",uv,2000000);
    NEED(uv<=5000000,"voltage_uv_max",uv,5000000);
    NEED(code!=9,"charger_code_ne",code,9);
    NEED(code<11,"charger_code_lt",code,11);
#undef NEED
    *out=(struct battery_reading){
        .end_ms=end,.voltage_uv=uv,.detail=detail,.battery_mc=deci*100,
        .current_ua=(int64_t)(int16_t)current*78125/100,
        .soc=soc>25600?100:soc/256,.charging=code<=2?1:code<=4?2:0,
        .raw_soc=soc,.ok=ok,.input=input,.prot=prot,.mode=mode
    };
    return 1;
}
