/* Compiled into the exact service coordinator after the existing file helpers. */
#include "pc_power_calibration.h"
static int power_temperature(int processed,int *deci)
{
    size_t lo=0,hi=sizeof(pc_cal)/sizeof(pc_cal[0]);
    while(lo<hi){
        size_t mid=lo+(hi-lo)/2;
        if(pc_cal[mid].processed<processed)lo=mid+1;else hi=mid;
    }
    if(lo>=sizeof(pc_cal)/sizeof(pc_cal[0]) || pc_cal[lo].processed!=processed)return -ERANGE;
    *deci=pc_cal[lo].deci;
    return 0;
}
static int power_load(void)
{
    const char *const inputs[]={"/pc-power/pc_service_power.ko","/pc-power/qcom-vadc-common.ko","/pc-power/qcom-spmi-adc5.ko"};
    for(unsigned i=0;i<3;i++){
        int fd=open(inputs[i],O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
        if(fd<0)return -errno;
        int rc=syscall(SYS_finit_module,fd,"",0);int e=rc?-errno:0;close(fd);
        if(e)return e;
    }
    return 0;
}
static int power_sample(unsigned slot,int setup)
{
    char raw[128]={0},line[180];
    int error=setup,stage=0,processed=0,deci=0,n=-1;
    unsigned ordinal=0,soc=0,vcell=0,current=0;
    unsigned long long begun=0,end=0;
    if(!error){
        int fd=open("/sys/module/pc_service_power/parameters/snapshot",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
        if(fd<0)error=-errno;
        else{
            ssize_t count=read(fd,raw,sizeof(raw)-1);error=count<0?-errno:0;close(fd);
            if(!error){
                if(sscanf(raw,"P1 %u %llu %llu %d %u %u %u%n",&ordinal,&begun,&end,&processed,&soc,&vcell,&current,&n)==7 &&
                   n>0 && !strcmp(raw+n,"\n") && ordinal==slot+1 && end>=begun && end-begun<=3000 &&
                   end<=uptime_ms() && uptime_ms()-end<=3000 && soc<=65535 && vcell<=65535 && current<=65535){
                    stage=6;error=power_temperature(processed,&deci);
                }else if(sscanf(raw,"E1 %d %d%n",&stage,&error,&n)!=2 || stage<1 || stage>5 || error>=0 || error< -4095 || n<=0 || strcmp(raw+n,"\n")){
                    stage=0;error=-EPROTO;
                }
            }
        }
    }
    int len;
    if(error)len=snprintf(line,sizeof(line),"POWER-ERROR %u %d %d\n",slot,stage,error);
    else len=snprintf(line,sizeof(line),"POWER %u %llu %llu %d %d %u %u %u\n",slot,begun,end,processed,deci,soc,vcell,current);
    if(len<1 || len>=(int)sizeof(line))fail("power record");
    store_file("/run/trial/power.next",line,len,0444);
    must(rename("/run/trial/power.next","/run/trial/power"),"power snapshot");
    /* Stock wired cool/cold and normal/warm boundaries delimit this pilot. */
    return error || deci<=0 || deci>=420;
}
