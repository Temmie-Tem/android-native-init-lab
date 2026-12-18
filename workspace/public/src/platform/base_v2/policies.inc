/* Read-only. All eight CPUs must belong to the three known policies. */
static int policies(void)
{
    const unsigned cpus[]={0,4,7};
    const char *groups[]={"0 1 2 3","4 5 6","7"};
    for(int i=0;i<3;i++){
#ifndef STATION_VM
        char path[128],group[20],governor[20];
        snprintf(path,sizeof path,"/sys/devices/system/cpu/cpu%u/cpufreq/related_cpus",cpus[i]);
        FILE *f=fopen(path,"re");
        if(!f || !fgets(group,sizeof group,f) || fclose(f))return 0;
        group[strcspn(group,"\n")]=0;
        snprintf(path,sizeof path,"/sys/devices/system/cpu/cpu%u/cpufreq/scaling_governor",cpus[i]);
        f=fopen(path,"re");
        if(!f || !fgets(governor,sizeof governor,f) || fclose(f) ||
           strcmp(governor,"schedutil\n") || strcmp(group,groups[i]))return 0;
#else
        const char *group=groups[i], *governor="schedutil\n";
#endif
        int n=snprintf(life->policies[i],32,"%u:%s:%s",cpus[i],group,governor);
        if(n<=0 || n>=32)return 0;
    }
    return 1;
}
