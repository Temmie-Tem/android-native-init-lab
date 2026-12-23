"""Execute U3's board-only reset, retry and sequencing decisions against fake MMIO."""
from pathlib import Path
import fcntl
import os
import re
import subprocess as sp
import sys

root = Path(__file__).resolve().parents[5]/'private/analysis'
d = Path(sys.argv[1]).resolve(strict=True)
assert __debug__ and d == root/'s20-u3'
board = d/'linux-board'
if not board.exists():
    board = d/'retained/board'
os.environ['TMPDIR'] = str(d/'tmp')
core = (board/'drivers/ufs/core/ufshcd.c').read_text()
pins = (board/'drivers/pinctrl/qcom/pinctrl-msm.c').read_text()
host = (board/'drivers/ufs/host/ufs-qcom.c').read_text()


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end,i)]


test = r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;
typedef uint16_t u16;
typedef long long s64, ktime_t;
#define ARRAY_SIZE(x) (sizeof(x)/sizeof(*(x)))
#define UIC_COMMAND_COMPL 0x400
#define UIC_LINK_STARTUP 0x100
#define UIC_ERROR 4
#define UIC_ARG_MIB(x) ((unsigned)(x)<<16)
#define MSM_PULL_DOWN 1
#define y2q_ufs_note(...) do {if (0) printf(__VA_ARGS__);} while(0)
#define pr_info(...) ((void)0)
#define raw_spin_lock_irqsave(l,f) ((f)=1)
#define raw_spin_unlock_irqrestore(l,f) assert(f)
#define ktime_get() 0LL
#define ktime_us_delta(a,b) ((a)-(b))
#define usleep_range(a,b) do {assert((a)==10 && (b)==15); waits++;} while(0)
struct msm_pinctrl { int lock; };
struct msm_pingroup { int tile, ctl_reg, io_reg, pull_bit, drv_bit, out_bit;
    struct {const char *name;} grp; };
static struct msm_pinctrl pin;
static struct msm_pingroup g={1,0xb8000,0xb8004,3,0,0,{"ufs_reset"}};
static u32 fake_ctl,fake_io,edges[2];
static int writes,waits,fault;
static bool y2q_permit(void) { return fault!=1; }
#define msm_readl_ctl(p,g) (fault==2?0U:fake_ctl)
#define msm_readl_io(p,g) ((fault==3 && writes==1)?1U:((fault==4 && writes==2)?0U:fake_io))
#define msm_writel_ctl(v,p,g) (fake_ctl=(v))
#define msm_writel_io(v,p,g) do{assert(writes<2);edges[writes++]=(fake_io=(v));}while(0)
''' + part(pins,'static int y3_pulse(', 'int y3_reset_device(void);') + r'''
enum { REG_INTERRUPT_ENABLE, REG_CONTROLLER_ENABLE, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP,
       REG_UTP_TASK_REQ_LIST_RUN_STOP, REG_UTP_TRANSFER_REQ_DOOR_BELL,
       REG_UTP_TASK_REQ_DOOR_BELL };
struct ufs_hba { int saved_err,saved_uic_err,active_uic_cmd,ufshcd_state; };
#define UFSHCD_STATE_RESET 0
static int pass,y3_try,y3_link_rc,links,retired,gets_count;
static u32 y3_link_is;
static bool y3_timeout;
#define ufshcd_readl(h,r) ((pass==2 && (r)==REG_UTP_TASK_REQ_DOOR_BELL && fault==10) || \
                           ((r)==REG_UTP_TRANSFER_REQ_LIST_RUN_STOP && fault==11))
#define ufshcd_writel(h,v,r) assert(!(v) && (r)==REG_INTERRUPT_ENABLE)
#define ufshcd_disable_irq(h) ((void)0)
#define ufshcd_enable_irq(h) ((void)0)
#define y3_snapshot(...) ((void)0)
static int y2q_retire(struct ufs_hba *h) {retired++;return fault==12?-EBUSY:0;}
static int ufshcd_dme_get(struct ufs_hba *h,u32 attr,u32 *v) {
    assert(attr); gets_count++; return fault==13?-ETIMEDOUT:0;
}
static int ufshcd_link_startup(struct ufs_hba *h) {
    links++;
    if(fault==5) return 1; /* PRE */
    if(fault==6) {y3_link_rc=0;return 1;} /* POST */
    y3_link_is=fault==7?4:0x404;
    y3_timeout=fault==8;
    return y3_link_rc=(fault==9 || (links==2 && fault!=14))?0:1;
}
static int ufs_qcom_host_reset(struct ufs_hba *h) {return pass==2 && fault==15?-EIO:0;}
static int y3_reset_device(void) {assert(retired==1);return y3_pulse(&pin,&g);}
static int ufshcd_hba_execute_hce(struct ufs_hba *hba) {
    int ret;
''' + part(host,'\tif (++pass > 2)','\n\tif (phy->power_count)') + r'''
    return 0;
}
''' + part(core,'static bool y3_retry(', '/**\n * ufshcd_send_uic_cmd') + '\n'
startup = part(core,'static int y3_startup(', 'static int y2q_start(')
test += 'enum {placeholder,' + ','.join(sorted(set(re.findall(r'PA_[A-Z_]+',startup)))) + '};\n'
test += startup + r'''
int main(void) {
    struct ufs_hba h = {0};
    for (int i=0;i<65536;i++)
        assert(y3_retry(1,1,1,i,false)==(i==0x400 || i==0x404 || i==0x500 || i==0x504));
    for(fault=0;fault<=15;fault++) {
        pass=links=retired=writes=waits=gets_count=0;
        y3_timeout=false;fake_ctl=0xe0;fake_io=0xa1;
        int rc=y3_startup(&h);
        assert((rc==0)==(fault==0 || fault==9));
        assert(links<=2 && pass<=2 && retired<=1 && gets_count<=28);
        assert(writes==((!fault || fault==3 || fault==4 || fault==14)?2:0));
        if(writes) {
            assert(fake_ctl==0xeb && fake_io==0xa1 && edges[0]==0xa0 && edges[1]==0xa1 && waits==2);
        }
        if(fault==0) assert(links==2 && gets_count==28);
        if(fault==9) assert(links==1 && !retired);
        if(fault==14) assert(links==2 && rc==1);
    }
    writes=0;fake_io=0;fault=0;
    assert(y3_pulse(&pin,&g)==-EIO && !writes);
    fake_io=1;g.tile=0;
    assert(y3_pulse(&pin,&g)==-EPERM && !writes);
    puts("U3 reset and retry: 18 cases and 65536 IS combinations passed");
}
'''
tmp = d/'tmp'
(tmp/'attempt.c').write_text(test)
for cc,arch in [('gcc','native'),('aarch64-linux-gnu-gcc','arm64')]:
    exe = tmp/('attempt-'+arch)
    sp.run([cc,'-O2','-Wall','-Werror',
            tmp/'attempt.c','-o',exe],check=True)
    sp.run(['file',exe],check=True)
    if arch=='native':
        sp.run([exe],check=True)
    else:
        with open('/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock','rb') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            sp.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',exe],check=True)
