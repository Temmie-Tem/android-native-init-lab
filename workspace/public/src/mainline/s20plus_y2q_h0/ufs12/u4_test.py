"""U4 board-only paths with fake MMIO. No phone or external inputs."""
from pathlib import Path
import fcntl
import hashlib
import os
import re
import subprocess as sp
import sys

here=Path(__file__).resolve().parent
d=Path(sys.argv[1]).resolve(strict=True)
assert __debug__ and d.parent==here.parents[4]/'private/analysis' and d.name in ('s20-u4','s20-u5','s20-u6','s20-u7c','s20-u7w','s20-u6b','s20-u7bc','s20-u7bw','s20-u6c','s20-u7cc','s20-u7cw','s20-u8','s20-u9','s20-c1')
tmp=d/'tmp'
os.environ['TMPDIR']=str(tmp)
board=d/'linux-board'
if not board.exists():
    board=d/'retained/board'


def extract(text,start,end):
    i=text.index(start)
    return text[i:text.index(end,i)]


source=(board/'drivers/soc/qcom/rpmh-rsc.c').read_text()
phy=(board/'drivers/phy/qualcomm/phy-qcom-qmp-ufs.c').read_text()
pins=(board/'drivers/pinctrl/qcom/pinctrl-msm.c').read_text()
regs=(board/'drivers/regulator/qcom-rpmh-regulator.c').read_text()
host=(board/'drivers/ufs/host/ufs-qcom.c').read_text()
wire=(board/'init/y2q-read.c').read_text()
assert 'REGULATOR_LINEAR_RANGE(1504000, 0, 255, 8000)' in regs
assert 1504000+180*8000==2944000 and 2944000<2950000<2952000
assert 'req->cmds[0].data = read_tcs_cmd(drv, drv->regs[RSC_DRV_CMD_RESP_DATA], i, 0)' in source
assert host.index('ret = ufs_qcom_host_reset(hba)') < host.index('ret = y3_reset_device()') < host.index('ret = phy_calibrate(phy)')
if d.name.startswith(("s20-u7","s20-u8","s20-u9","s20-c1")):
    assert wire.index('!y7_gate(&io,t,started,published') < wire.index('writel(BIT(t),b+REG_UTP_TRANSFER_REQ_DOOR_BELL)')
    assert wire.count('writel(BIT(t),b+REG_UTP_TRANSFER_REQ_DOOR_BELL)')==1
else:
    assert wire.index('!permit(step,lu,arg,cold,init_sent)' if d.name.startswith('s20-u6') else 'read_sent=true;') < wire.index('writel(1,b+REG_UTP_TRANSFER_REQ_DOOR_BELL)')
    assert wire.count('writel(1,b+REG_UTP_TRANSFER_REQ_DOOR_BELL)')==1
table=extract(phy,'static const struct { u16 off; u8 val; } table[]','\n\t\t};')
entries=re.findall(r'\{ 0x([a-f0-9]+), 0x([a-f0-9]+) \}',table)
raw=b''.join(int(off,16).to_bytes(2,'little')+bytes([int(val,16)]) for off,val in entries)
assert len(entries)==120 and hashlib.sha256(raw).hexdigest()=='4d6ddd72f004f426831d6c3ec91240b56dc32b1ddcdab0b9663b02a200ebe752'
# Reuse the U3 dummy TLMM binding, while exercising the rendered U4 pulse.
binding=(here/'attempt_test.py').read_text()
test=extract(binding,'#include <assert.h>',"''' + part(pins,")
test+=r'''
#define udelay(n) do { assert((n)==12 && ((writes==1 && !waits) || (writes==2 && waits==1))); waits++; } while(0)
''' + extract(pins,'static int y3_pulse(', 'int y3_reset_device(void);') + r'''
#define BIT(x) (1U<<(x))
struct tcs_cmd { u32 addr,data,wait; };
struct tcs_request {int num_cmds,wait_for_compl; struct tcs_cmd *cmds;};
struct rpmh_request {struct tcs_request msg;};
static struct rpmh_request y4_req[2];
struct rsc_drv {int regs[4];};
enum {RSC_DRV_CMD_MSGID,RSC_DRV_CMD_ADDR,RSC_DRV_CMD_DATA,RSC_DRV_CMD_ENABLE};
static u32 tcs[4];
#define write_tcs_cmd(d,r,t,i,v) do {assert(!(i)); tcs[r]=(v);} while(0)
#define trace_rpmh_send_msg(...) ((void)0)
#define read_tcs_reg(...) 0
#define write_tcs_reg(d,r,i,v) (tcs[r]=(v))
''' + '\n'.join(re.findall(r'^#define CMD_MSGID_.*',source,re.M))+'\n'
test+=extract(source,'static bool y4_is_read(', 'void y4_ldoa17(')
test+=extract(source,'static void __tcs_buffer_write(', '/**\n * check_for_req_inflight')
test+=r'''
typedef unsigned char u8;
#define __iomem
struct phy {void *data;};
struct qmp_phy_cfg {int no_pcs_sw_reset; unsigned regs[3];};
struct qmp_ufs { const struct qmp_phy_cfg *cfg; void *pcs,*serdes; };
enum {QPHY_SW_RESET,QPHY_START_CTRL,QPHY_PCS_READY_STATUS};
static const struct qmp_phy_cfg sm8250_ufsphy_cfg={0,{8,0,0x180}};
static unsigned n,held,started,ready;
static uint32_t mmio[1024];
#define phy_get_drvdata(p) ((struct qmp_ufs *)(p)->data)
#define reset_control_assert(p) (fault==1 ? -EIO : (held=1,0))
#define reset_control_deassert(p) (assert(n==120 && held && !mmio[0xc08/4]),held=0,fault==2 ? -EIO : 0)
#define qmp_ufs_init_registers(...) assert(0)
#define readl(p) (*(volatile u32 *)(p))
#define writel(v,p) (*(u32 *)(p)=(v))
#define writel_relaxed(v,p) do {assert(held && mmio[0xc08/4]==1); n++; writel(v,p);} while(0)
#define SW_RESET 1
#define SERDES_START 1
#define PCS_READY 1
#define qphy_clrbits(p,i,b) (*(u32 *)((p)+(i))&=~(b))
#define qphy_setbits(p,i,b) do { assert(!held && !(mmio[0xd48/4]&2)); started++; *(u32 *)((p)+(i))|=(b); } while(0)
#define readl_poll_timeout(p,v,cond,...) ((v)=readl(p), (cond)?0:-ETIMEDOUT)
#define dev_err(...) ((void)0)
''' + extract(phy,'static int qmp_ufs_phy_calibrate(', 'static int qmp_ufs_power_off(')
test+=r'''
int main(void) {
    for(fault=0;fault<=4;fault++){
        fake_ctl=0xe0;fake_io=0xa1;writes=waits=0;
        int rc=y3_pulse(&pin,&g);
        assert(rc==(!fault?0:fault==1?-EPERM:-EIO));
        assert(writes==((fault==1 || fault==2)?0:2) && fake_io==0xa1);
        if(writes)assert(fake_ctl==0xeb && waits==2 && edges[0]==0xa0 && edges[1]==0xa1);
    }
    struct rsc_drv drv={{0,1,2,3}};
    struct tcs_cmd cmd={42,2944,0};
    struct tcs_request ordinary;
    for(int i=0;i<4;i++){
        struct tcs_request *msg=i<2?&y4_req[i].msg:&ordinary;
        *msg=(struct tcs_request){1,i!=3,&cmd};
        memset(tcs,0xff,sizeof(tcs));
        __tcs_buffer_write(&drv,0,0,msg);
        assert(tcs[0]==(i<2?0x108:i==2?0x10108:0x10008));
        assert(tcs[1]==42 && tcs[2]==(i<2?~0U:2944U) && tcs[3]==1);
    }
    struct qmp_ufs q={&sm8250_ufsphy_cfg,&mmio[0xc00/4],mmio};
    struct phy phy={&q};
    for(fault=0;fault<=3;fault++){
        n=held=started=0; ready=fault!=3;
        mmio[0xd48/4]=2;mmio[0xd80/4]=ready;
        int rc=qmp_ufs_phy_calibrate(&phy);
        assert(rc==(!fault?0:fault==3?-ETIMEDOUT:-EIO));
        assert(started==(fault==0 || fault==3));
        if(started)assert(mmio[0xc74/4]==3 && mmio[0xcb4/4]==3 && mmio[0x10c/4]==6);
    }
    puts("U4 PASS: 5 RST_n, 4 RPMh message, 4 PHY cases");
}
'''
(tmp/'u4.c').write_text(test)
for cc,arch in [('gcc','native'),('aarch64-linux-gnu-gcc','arm64')]:
    exe=tmp/('u4-'+arch)
    sp.run([cc,'-O2','-Wall','-Werror',tmp/'u4.c','-o',exe],check=True)
    sp.run(['file',exe],check=True)
    if arch=='native':
        sp.run([exe],check=True)
    else:
        with open('/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock','rb') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            sp.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',exe],check=True)
