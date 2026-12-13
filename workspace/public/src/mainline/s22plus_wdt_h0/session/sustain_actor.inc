static void long_sample(void)
{
    if(TRACE.error)return;
    if(TRACE.count>=62){cpu_stop(68);return;}
    struct long_sample *row=&TRACE.rows[TRACE.count];
    row->ms=uptime_ms();
    row->peak=period_peak;
    period_peak=0;
    for(unsigned j=0;j<3;j++){
#ifdef BACKUP_VM
        row->policy[j][0]=row->policy[j][1]=row->policy[j][2]=TRACE.range[j][3];
#else
        char path[128],text[48];
        if(cpu_path(path,sizeof path,j,"scaling_governor") || cpu_text(path,text,sizeof text) ||
           strcmp(text,"schedutil")){cpu_stop(70+j);return;}
        const char *keys[]={"scaling_cur_freq","cpuinfo_cur_freq","scaling_max_freq"};
        for(unsigned k=0;k<3;k++){
            unsigned v;
            if(cpu_path(path,sizeof path,j,keys[k]) || cpu_uint(path,&v) ||
               v<100000 || v>4000000){cpu_stop(80+3*j+k);return;}
            row->policy[j][k]=(v+50)/100;
        }
#endif
    }
    for(unsigned j=0;j<4;j++)row->chunks+=atomic_load(&work[j]);
#ifdef BACKUP_VM
    row->chunks=TRACE.count*80000U;
#endif
    TRACE.count++;
}

static int cpu_window(pid_t pid,uint64_t start)
{
    TRACE.window=start;
    TRACE.mode=CPU_CASE;
    const unsigned finish=16+SUSTAIN_SECONDS;
    for(unsigned i=1;i<=SUSTAIN_SECONDS+32;i++){
        for(unsigned k=0;k<5;k++){
            uint64_t t=start+1000*i-800+200*k;
            struct timespec end={t/1000,(t%1000)*1000000};
            int rc;
            do rc=clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&end,NULL);while(rc==EINTR);
            if(rc || uptime_ms()>=749000)goto aborted;
            if(i>10 && i<=finish)cpu_scan();
            if(TRACE.error)goto stopped;
        }
        if(!supervising(CPUSOCK) || active_lighttpd()!=pid)goto aborted;
        if(i==10){cpu_setup();cpu_irqs(0);cpu_scan();}
        if(i==16){cpu_start();TRACE.begin=load_start;}
        if(i>16 && i<finish && !notify_owner(CPUSOCK,'H'))cpu_stop(108);
        if(i==finish){cpu_join();TRACE.end=uptime_ms();cpu_irqs(1);}
        if(i>=16 && i<=finish && (i-16)%10==0)long_sample();
        if(TRACE.error)goto stopped;
    }
stopped:
    /* End both service and worker load on the first invalid observation.
     * Failure data can be preserved but never qualifies a full interval. */
    if(worker_mask)cpu_join();
    perf.tag='P';
    return notify_owner(CPUSOCK,'P');
aborted:
    cpu_stop(93);
    if(worker_mask)cpu_join();
    return 0;
}
