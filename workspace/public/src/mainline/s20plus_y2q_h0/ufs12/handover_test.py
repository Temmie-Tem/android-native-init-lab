"""Replay board-only decisions in ARM64 userspace. MMIO is a local array.
No UFS driver, firmware or QEMU board emulation is implied by these fixtures.
"""
from pathlib import Path
import os
import subprocess as sp
import sys
import fcntl

root = Path(__file__).resolve().parents[5]/'private/analysis'
tmp = root/'s20-u12/tmp'
assert __debug__ and tmp.is_dir()
one, two = [root/('s20-u'+i)/'linux-board' for i in '12']
arm = Path('drivers/iommu/arm/arm-smmu')
for f in (arm/'y2q-streams.inc',Path('init/watch.inc')):
    assert (one/f).read_bytes()==(two/f).read_bytes()
os.environ['TMPDIR']=str(tmp)


def section(path, first, end):
    text=path.read_text()
    return text[text.index(first):text.index(end,text.index(first))]


code = r'''
#include <stdio.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include <stdarg.h>
typedef uint32_t u32;
#define BIT(x) (1U<<(x))
#define GENMASK(h,l) ((~0U<<(l)) & (~0U>>(31-(h))))
#define FIELD_GET(m,v) (((v)&(m))>>__builtin_ctz(m))
#define scnprintf snprintf
#define S2CR_TYPE_TRANS 0
#define ARRAY_SIZE(a) (sizeof(a)/sizeof(*(a)))
struct arm_smmu_device {int num_context_banks;};
static u32 config[1024], cb[16];
#define arm_smmu_gr0_read(s,n) config[(n)/4]
#define arm_smmu_cb_read(s,i,n) cb[i]
'''
for line in (one/arm/'arm-smmu.h').read_text().splitlines():
    if line.startswith('#define ARM_SMMU_') and any(m in line for m in (
            'sCR0','GR0_ID0','ID0_SMS','ID0_NUMSMRG','S2CR_TYPE','S2CR_CBNDX',
            'SMR_VALID','S2CR_EXIDVALID','SCTLR_M','GR0_SMR(','GR0_S2CR(')):
        code+=line+'\n'
code+=section(one/arm/'y2q-streams.inc','static bool y2q_routes','bool y2q_stream_report(char *out);')
code+=r'''
static u32 hci[4096],phy[1024],clks[11],held=1,lanes,samples;
static char names[11][2];
static char report[4096];
static int idlestop, stuck, hce, link, called, stopped, count;
static void y2q_ufs_note(const char *fmt,...) {
    va_list ap; va_start(ap,fmt);
    vsnprintf(report+strlen(report),sizeof(report)-strlen(report),fmt,ap);
    va_end(ap);
}
static bool y2q_stream_report(char *out) {
    struct arm_smmu_device s={16};
    return y2q_routes(&s,out,true);
}
#define smp_load_acquire(p) (*(p))
#define __iomem
#define ioremap(a,b) ((a)==0x1d84000 ? hci : phy)
#define iounmap(p) ((void)0)
#define readl(p) (*(u32*)(p))
#define clk_get_rate(i) (i)
#define clk_prepare_enable(i) (lanes++,0)
#define __clk_is_enabled(i) 1
#define msleep(n) do { assert((n)==100); samples++; if (idlestop) hci[0x58/4]=1; } while (0)
#define TRIAL 1
'''
code+=section(one/'init/watch.inc','static int sample_hci','\n#endif')
code+=r'''
enum {REG_CONTROLLER_CAPABILITIES=0,REG_UFS_VERSION=8,REG_CONTROLLER_ENABLE=0x34,
      REG_INTERRUPT_ENABLE=0x24,REG_UTP_TRANSFER_REQ_DOOR_BELL=0x58,REG_UTP_TASK_REQ_DOOR_BELL=0x78,
      REG_UTP_TRANSFER_REQ_LIST_RUN_STOP=0x60,REG_UTP_TASK_REQ_LIST_RUN_STOP=0x80,
      UFSHCD_STATE_RESET=1};
struct ufs_clk_info { unsigned long clk; const char *name; };
struct ufs_hba { int mcq_sup,mcq_enabled,lsdb_sup,caps,ufs_version,ufshcd_state;
    int saved_err,saved_uic_err; void *dev,*mmio_base; struct ufs_clk_info clk_list_head[3]; };
#define list_for_each_entry(i,h,member) for (i=*(h); i<*(h)+3; ++i)
#define y2q_permit() (!stopped)
#define ufshcd_readl(h,r) (*(volatile u32 *)&hci[(r)/4])
static void store(int r,int v) {
    const int seq[]={0x60,0x80,0x34,0x24};
    assert(count<4 && r==seq[count++] && !v);
    if (r!=stuck) hci[r/4]=v;
}
#define ufshcd_writel(h,v,r) store(r,v)
#define readl_poll_timeout(p,v,test,min,max) ((v=readl(p)),(test)?0:-ETIMEDOUT)
#define ufshcd_set_ufs_dev_active(h) ((void)0)
#define ufshcd_hba_execute_hce(h) (assert(count==3),hce)
#define ufshcd_link_startup(h) (assert(!hce),link)
#define ufshcd_disable_irq(h) ((void)0)
#define y2q_owned(d,p) (assert(count==4),called++,0)
'''
code+=section(two/'drivers/ufs/core/ufshcd.c','static int y2q_retire','/**\n * ufshcd_init -')
code+=r'''
static void init(void) {
    memset(hci,0,sizeof hci); memset(config,0,sizeof config); report[0]=0;
    idlestop=stuck=hce=link=called=stopped=count=lanes=samples=0;
    config[8]=BIT(27)|2; config[512]=BIT(31)|0xe0; config[513]=BIT(31)|0x4e0;
    config[768]=3; config[769]=4; cb[3]=cb[4]=1;
    hci[0]=0x1587031f; hci[2]=0x300; hci[0x34/4]=1; hci[0x60/4]=1;
    phy[0xd80/4]=1; clks[0]=clks[3]=19200000; clks[6]=clks[7]=300000000;
}
int main(void) {
    struct ufs_hba h={.lsdb_sup=1,.ufs_version=0x300,.mmio_base=hci,
      .clk_list_head={{19200000,"ref_clk"},{37500000,"core_clk"},{300000000,"core_clk_unipro"}}};
    u32 saved[4096];
    init(); memcpy(saved,hci,sizeof hci);
    assert(!sample_hci() && lanes==3 && samples==1 && !memcmp(saved,hci,sizeof hci));
    assert(strstr(report,"sid=e0 matches=1 type=0 cb=3 m=1") && strstr(report,"sid=4e0 matches=1 type=0 cb=4 m=1"));
    init(); phy[0xd80/4]=0; assert(!sample_hci() && !lanes);
    init(); clks[0]=38400000; assert(sample_hci());
    init(); idlestop=1; assert(sample_hci() && y2q_retire(&h) && !count);
    init(); hci[0x78/4]=1; assert(y2q_retire(&h) && !count);
    init(); config[0]=1; assert(y2q_retire(&h) && !count);
    init(); config[769]|=1<<16; assert(y2q_retire(&h) && !count);
    init(); config[512]|=0x400<<16; assert(y2q_retire(&h) && !count);
    init(); cb[3]=0; assert(y2q_retire(&h) && !count);
    init(); stuck=0x60; assert(y2q_retire(&h) && count==2);
    init(); stuck=0x34; assert(y2q_retire(&h)==-ETIMEDOUT);
    init(); hce=-EIO; assert(!y2q_retire(&h) && y2q_start(&h) && !called);
    init(); link=-EIO; assert(!y2q_retire(&h) && y2q_start(&h) && !called);
    init(); assert(!y2q_retire(&h)); config[768]=2<<16; assert(y2q_start(&h) && !called);
    init(); h.clk_list_head[2].clk++; assert(!y2q_retire(&h) && y2q_start(&h) && !called);
    init(); h.clk_list_head[2].clk--; assert(!y2q_retire(&h) && !y2q_start(&h) && called==1);
    puts("16 ARM64 handover cases passed");
}
'''
(tmp/'decision.c').write_text(code)
exe=tmp/'decision'
sp.run(['aarch64-linux-gnu-gcc','-Wall','-O2','-static',tmp/'decision.c','-o',exe],check=True)
sp.run(['file',exe],check=True)
with open('/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock','rb') as fd:
    fcntl.flock(fd,fcntl.LOCK_EX)
    sp.run(['qemu-aarch64',exe],check=True,timeout=10,pass_fds=(fd.fileno(),))
