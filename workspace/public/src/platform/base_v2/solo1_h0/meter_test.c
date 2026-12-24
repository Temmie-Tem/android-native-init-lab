/* H0 only. BV21 represents absent skin by -1. As in board_live.inc,
 * substitute zero only for the meter call and keep all seventeen zones. */
#include <stdio.h>
#include <stdlib.h>
#include "meter.h"

static void expect(const char *name, int measured, int want)
{
    if (measured == want) return;
    fprintf(stderr,"check=%s value=%d limit=%d\n",name,measured,want);
    exit(1);
}

static void edge(uint32_t zone, int battery, int expected)
{
    uint32_t z[ZONES];
    for (int i=0; i<ZONES; i++) z[i]=34200;
    z[ZONES-1]=zone;
    struct meter m={0};
    power(&m,battery,0,99,0,2,z);
    expect("meter_reason",m.current.reason,expected);
}

int main(void)
{
    int cpu,batt,soc,ua,charging,rows=0;
    while (scanf("%d%d%d%d%d",&cpu,&batt,&soc,&ua,&charging)==5) {
        struct meter m={0};
        uint32_t z[ZONES];
        for (int i=0;i<ZONES;i++) expect("zone_read",scanf("%u",&z[i]),1);
        power(&m,batt,0,soc,ua,charging,z);
        expect("recorded_peak",m.current.cpu_mc,cpu);
        expect("recorded_reason",m.current.reason,OK);
        rows++;
    }
    expect("complete",!!feof(stdin),1);
    expect("samples",rows>0,1);
    edge(64999,44999,OK);
    edge(65000,44999,HOT);
    edge(65700,26000,HOT);
    edge(34200,45000,HOT);
    edge(0,26000,SENSOR);
    printf("meter PASS rows=%d and five boundaries\n",rows);
}
