/* ARM64 test double. Only the production release logic is included. */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#define ARRAY_SIZE(x) (sizeof(x)/sizeof((x)[0]))
#define READ_ONCE(x) (x)
#define atomic_read(x) (*(x))
#define test_bit(k,v) ((v) & (1u<<(k)))
#define sysfs_emit_at(b,n,...) snprintf((b)+(n),1536-(n),__VA_ARGS__)
typedef unsigned int u32;
enum { W_FLAGS, W_ICC_RC, G0Q_DONE, G0Q_ST_RESTORED };
enum { G0Q_F_DRAINED=1<<20, G0Q_F_RESTORED=8, G0Q_F_REGIONS_RELEASED=4,
       G0Q_F_LEASE_KEPT=16, G0Q_F_REGIONS_HELD=2, G0Q_F_MMIO_STOPPED=32 };
struct generic_pm_domain_data { unsigned performance_state, rpm_pstate; };
static struct generic_pm_domain_data model_pd;
struct sub { int domain_data; } sub;
struct device {
    int driver,pm_domain;
    struct { int usage_count; struct sub *subsys_data; } power;
};
static struct platform { struct device dev; } p;
static struct {
    struct platform *pdev;
    int cfg,bank_locked,gcc_locked,dispcc_claimed,hf_axi,gcc_map,bank,gcc;
    struct { int base; } win[6];
} priv;
static struct {
    int outcome,stage,rc,stopped,sent,hw_done,valid;
    struct { int packets_started,packets_completed; } attempt;
    u32 words[2];
} ctx;
static int locked,icc,pm,fail,active;
#define pm_runtime_enabled(d) (fail!=9)
#define pm_runtime_active(d) (active)
#define pm_runtime_suspended(d) (!active)
#define dev_gpd_data(d) (&model_pd)
static int device_trylock(struct device *d)
{
    assert(!locked && d==&p.dev);
    return locked=(fail!=8);
}
static void device_unlock(struct device *d)
{
    assert(locked && d==&p.dev);
    locked=0;
}
static int icc_set_bw(int cfg,int a,int b)
{
    assert(locked && !icc && !pm && cfg==42 && !a && !b);
    icc++;
    if(fail==11)p.dev.power.usage_count++;
    return fail==10?-EIO:0;
}
static int pm_runtime_put_sync_suspend(struct device *d)
{
    assert(locked && icc==1 && !pm && d->power.usage_count==1);
    pm++;
    d->power.usage_count--;
    if(fail==12)return -EBUSY;
    active=0;
    if(fail!=13)model_pd=(struct generic_pm_domain_data){0,256};
    return 0;
}
#include "panel_votes.inc"
int main(void)
{
    for(fail=0;fail<=15;fail++){
        memset(&release_result,0,sizeof release_result);
        icc=pm=0;
        active=1;
        sub.domain_data=1;
        model_pd=(struct generic_pm_domain_data){256,0};
        p.dev=(struct device){1,1,{1,&sub}};
        memset(&priv,0,sizeof priv);
        priv.pdev=&p;
        priv.cfg=42;
        ctx.outcome=G0Q_DONE;
        ctx.stage=G0Q_ST_RESTORED;
        ctx.sent=ctx.hw_done=ctx.attempt.packets_started=ctx.attempt.packets_completed=4;
        ctx.valid=3;
        ctx.words[W_FLAGS]=0x10001c;
        ctx.words[W_ICC_RC]=0;
        switch(fail){
        case 1: ctx.outcome=0;break;
        case 2: ctx.hw_done--;break;
        case 3: ctx.words[W_FLAGS]&=~G0Q_F_DRAINED;break;
        case 4: ctx.words[W_FLAGS]|=G0Q_F_REGIONS_HELD;break;
        case 5: priv.win[5].base=1;break;
        case 6: priv.gcc_locked=1;break;
        case 7: ctx.words[W_ICC_RC]=1;break;
        case 14: model_pd.performance_state=0;break;
        case 15: p.dev.power.usage_count=2;break;
        }
        panel_release();
        panel_release();
        assert(!locked);
        assert(icc==(PANEL_LEVEL>0 && (!fail || (fail>=10 && fail<=13))));
        assert(pm==(PANEL_LEVEL==2 && (!fail || fail==12 || fail==13)));
        char buf[1536]="DCS\n";
        int n=panel_format(buf,4);
        assert(n>0 && (int)strlen(buf)==n);
        fputs(buf+3,stdout);
    }
}
