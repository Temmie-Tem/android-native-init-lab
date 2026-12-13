/* The existing paired idle observations restore idle state at sample two.
 * Continue only the read-only PC_TEN gauge routine on the same cadence.
 * No battery read happens from the worker or before an acknowledged ping. */
static struct long_meter history[11];
static unsigned power_fault, health_checks;

static int long_power(unsigned step, uint64_t ping)
{
    if(power_fault || !experiment.first || readings>=11 ||
       step!=experiment.first+1+12*readings)return 0;
    if(experiment.error || now_ms()-ping>=2000){power_fault=1;return 0;}
    struct idle_sample extra={0}, *s=&extra;
    if(readings<2){
        if(experiment.count!=readings+1){power_fault=2;return 0;}
        s=&experiment.samples[readings];
    }else{
        extra.ms=now_ms();
        extra.power_error=meter_read(&extra);
    }
    if(s->power_error || now_ms()-ping>=4000 || s->deci<=0 || s->deci>=380 ||
       (!readings && s->deci>=350) ||
       (readings && (s->begin<history[readings-1].begin+55000 ||
                    s->begin>history[readings-1].begin+65000))){
        power_fault=3;return 0;
    }
    history[readings++]=(struct long_meter){s->begin,s->end,s->processed,s->deci};
    return 0;
}

static int cpu_command(char tag)
{
    if(tag!='H' || !readings || experiment.error || power_fault ||
       health_checks>=SUSTAIN_SECONDS)return 0;
    uint64_t now=now_ms();
    const struct long_meter *last=&history[readings-1];
    if(now<last->end || now-last->end>=65000)return 0;
    health_checks++;
    return 1;
}
