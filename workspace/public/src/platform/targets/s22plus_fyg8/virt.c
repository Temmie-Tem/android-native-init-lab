/* QEMU-only fixture driver, never linked into the handset reader. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/reboot.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>
#include "meter.h"

int main(void)
{
    if (getpid()!=1) return 1;
    int out = open("/serial",O_WRONLY|O_NOFOLLOW);
    char nonce[33], test[24];
    FILE *input = fopen("/study","r");
    if (out<0 || !input || fscanf(input,"V2 %32[0-9a-f] %23[a-z]",nonce,test)!=2 ||
        strlen(nonce)!=32) return 2;
    fclose(input);
    struct meter m = {0};
    struct reading r;
    enum fault code = discover(&m);
    struct timespec tick;
    if (clock_gettime(CLOCK_BOOTTIME,&tick)) return 3;
    dprintf(out,"BEGIN %s %s\n",nonce,test);
    for (int i=0; !code && i<=900; i++) {
        if (i==2 && !strcmp(test,"gap")) tick.tv_sec++;
        if (clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&tick,NULL)) return 4;
        if (i==2 && !strcmp(test,"hot")) {
            FILE *f = fopen("/sys/class/thermal/thermal_zone16/temp","w");
            if (!f || fprintf(f,"70000\n")!=6 || fclose(f)) return 5;
        }
        code = sample(&m,&r,i==0,i%50==0);
        if (code) break;
        dprintf(out,"READ %u %llu",m.samples,(unsigned long long)r.ms);
        for (int j=0;j<17;j++) dprintf(out," %u",r.mc[j]);
        if (i%50==0) for (int j=0;j<3;j++) for (int k=0;k<3;k++) dprintf(out," %u",r.khz[j][k]);
        dprintf(out,"\n");
        tick.tv_nsec += 200000000;
        if (tick.tv_nsec>=1000000000) { tick.tv_sec++; tick.tv_nsec-=1000000000; }
    }
    if (code && sample(&m,&r,0,0)!=LATCHED) return 6;
    dprintf(out,"END %s %u %u\n",nonce,code,m.samples);
    tcdrain(out);
    usleep(150000);
    reboot(RB_POWER_OFF);
    return 7;
}
