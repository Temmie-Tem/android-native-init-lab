/* Replay the unmodified server5 P2 decoder. No bus, kernel or device access. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "pc_power_calibration.h"
#include "battery.inc"

static void same(const char *name, long value, long limit)
{
    if (value==limit) return;
    fprintf(stderr,"check=%s value=%ld limit=%ld\n",name,value,limit);
    exit(1);
}

static void sample(unsigned seq, unsigned stamp, unsigned raw, int processed,
                   int temp, unsigned uv, int ua, unsigned detail)
{
    char text[160];
    struct battery_reading b;
    /* The archives carry decoded engineering units, not the original P2 line. */
    unsigned voltage=(uv*8+624)/625;
    int current=(abs(ua)*100+78124)/78125;
    if (ua<0) current=-current;
    snprintf(text,sizeof text,"P2 %u %u %u %d %u %u %u %u",seq,stamp,stamp,processed,
             raw,voltage,(uint16_t)current,detail);
    same("decode",battery_decode(&b,text,seq,stamp,stamp),1);
    same("soc",b.soc,raw>25600 ? 100 : raw/256);
    same("temperature_mc",b.battery_mc,temp);
    same("voltage_uv",b.voltage_uv,uv);
    same("current_ua",b.current_ua,ua);
    same("detail",b.detail,detail);
}

int main(void)
{
    unsigned seq,stamp,pct,uv,detail,count=0;
    int temp,ua;
    while (scanf("%u %u %u %d %u %d %u",&seq,&stamp,&pct,&temp,&uv,&ua,&detail)==7) {
        size_t j=0,n=sizeof pc_cal/sizeof *pc_cal;
        while (j<n && pc_cal[j].deci*100!=temp) j++;
        same("temperature_in_map",j<n,1);
        sample(seq,stamp,pct*256,pc_cal[j].processed,temp,uv,ua,detail);
        sample(seq,stamp,pct==100 ? UINT16_MAX : pct*256+255,pc_cal[j].processed,temp,uv,ua,detail);
        if (!count)
            for (unsigned raw=0;raw<=UINT16_MAX;raw++)
                sample(seq,stamp,raw,pc_cal[j].processed,temp,uv,ua,detail);
        count++;
    }
    same("read",feof(stdin)!=0,1);
    same("nonempty",count>0,1);
    printf("P2 historical endpoints rows=%u, 65536 SOC words including 25603 PASS\n",count);
}
