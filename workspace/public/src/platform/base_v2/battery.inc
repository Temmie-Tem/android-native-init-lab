/* A single writer publishes each immutable acquisition once. The coordinator
 * consumes ordinal i only for ring row i, even if polling crosses a sample. */
struct battery_reading {
    unsigned end_ms, voltage_uv, detail;
    int battery_mc, current_ua, soc, charging;
};

static int battery_decode(struct battery_reading *out, const char *line,
                          unsigned expected, uint64_t before, uint64_t after)
{
    unsigned ordinal, soc, voltage, current, detail;
    unsigned long long begin, end;
    int processed;
    char extra;
    if (sscanf(line,"P2 %u %llu %llu %d %u %u %u %u%c",&ordinal,&begin,&end,
               &processed,&soc,&voltage,&current,&detail,&extra)!=8 ||
        ordinal!=expected || begin<before || end<begin || end>after ||
        end-before>3000 || end>UINT32_MAX || soc>65535 || voltage>65535 ||
        current>65535 || detail>255) return 0;
    int deci=-1;
    for (size_t i=0;i<sizeof(pc_cal)/sizeof(pc_cal[0]);i++)
        if (pc_cal[i].processed==processed) { deci=pc_cal[i].deci; break; }
    unsigned uv=voltage*625U/8U, code=detail&15U;
    /* FYG8 get_charger_state. Preserve the byte, including the upper nibble.
     * Reserved states and watchdog expiry are not healthy observations. */
    if (deci<0 || deci>=450 || uv<2000000 || uv>5000000 ||
        code==9 || code>=11) return 0;
    *out=(struct battery_reading){
        .end_ms=end, .voltage_uv=uv, .detail=detail, .battery_mc=deci*100,
        .current_ua=(int64_t)(int16_t)current*78125/100,
        .soc=soc>25600?100:soc/256, .charging=code<=2?1:code<=4?2:0
    };
    return 1;
}

#ifdef STATION_VM
static void battery_fixture(char *line, size_t cap, unsigned k, uint64_t now)
{
    size_t j=0;
    while (j<sizeof(pc_cal)/sizeof(pc_cal[0]) && pc_cal[j].deci<310) j++;
    if (j==sizeof(pc_cal)/sizeof(pc_cal[0])) fail_helper();
    /* Positive current, taper, zero and discharge. FULL below 100% checks
     * that the decoder consumes charger state instead of guessing from SOC. */
    static const unsigned state[]={1,2,4,5,8};
    static const unsigned current[]={40,8,0,0,65528};
    snprintf(line,cap,"P2 %u %llu %llu %d %u %u %u %u",k+1,
        (unsigned long long)now,(unsigned long long)now,pc_cal[j].processed,
        (96+k%3)*256,50000+16*k,current[k%5],0x30|state[k%5]);
}
#endif
