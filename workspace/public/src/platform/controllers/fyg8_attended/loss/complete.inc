/* H #180 precedes the last scans and join. A sealed disk alone does not
 * imply a complete, error-free interval. Refusal leaves normal D intact. */
static int loss_complete(const struct cpu_trace *t)
{
    if (t->mode!=8 || t->error || t->stop_ms || t->zones!=17 ||
        t->scans!=931 || !t->longest_gap || t->longest_gap>=750 ||
        t->count!=19 || t->workers!=15 || t->window<60000 || t->window>=105000 ||
        t->begin<=t->window+15500 || t->begin>=t->window+16500 ||
        t->end<=t->begin+179500 || t->end>=t->begin+180500 || t->end>=749000 ||
        t->rows[18].ms<t->end || t->rows[18].ms>=t->end+500) return 0;
    for (unsigned i=0; i<8; ++i)
        if (i<4 ? (!t->busy_ms[i] || t->busy_ms[i]>181000) : t->busy_ms[i]!=0) return 0;
    unsigned peak=0, sample=0;
    for (unsigned i=0; i<17; ++i) {
        if (t->peak[i]<10 || t->peak[i]>=700) return 0;
        if (t->peak[i]>peak) peak=t->peak[i];
    }
    for (unsigned i=0; i<19; ++i) {
        const struct long_sample *r=&t->rows[i];
        unsigned at=t->begin+i*10000;
        if (r->ms<=at-500 || r->ms>=at+500 || r->peak<10 || r->peak>=(i?700:450)) return 0;
        if (i && (r->chunks<=t->rows[i-1].chunks || r->chunks-t->rows[i-1].chunks>200000)) return 0;
        if (r->peak>sample) sample=r->peak;
        for (unsigned j=0; j<3; ++j) {
            const uint16_t *a=t->range[j];
            if (a[0]<1000 || a[0]>a[2] || a[2]>a[3] || a[3]>a[1] || a[1]>40000 ||
                r->policy[j][2]>a[1]) return 0;
            for (unsigned k=0; k<3; ++k)
                if (r->policy[j][k]<1000 || r->policy[j][k]>40000) return 0;
        }
    }
    return peak==sample;
}
