"""Exercise real board retirement, list replacement and multi-tag ownership with fake MMIO."""
from pathlib import Path
import fcntl
import re
import subprocess as sp
import sys

d = Path(sys.argv[1]).resolve(strict=True)
assert __debug__ and d in (
    Path(__file__).resolve().parents[5]/'private/analysis/s20-u7c',
    Path(__file__).resolve().parents[5]/'private/analysis/s20-u7cc',
    Path(__file__).resolve().parents[5]/'private/analysis/s20-u8')
src = d/'linux-board'


def both(name, start, end=None):
    def extract(tree):
        text = (tree/'linux-board'/name).read_text()
        i = text.index(start)
        return text[i:text.index(end,i) if end else None]
    body = extract(d)
    if d.name!='s20-u8':
        assert body == extract(d.with_name(d.name[:-1]+'w'))
    return body


code = r'''
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <assert.h>
#include <errno.h>
#include <string.h>
typedef uint32_t u32;
typedef uint64_t dma_addr_t;
#define __iomem
#define upper_32_bits(v) ((u32)((v)>>32))
#define lower_32_bits(v) ((u32)(v))
struct y2q_nop_slot {dma_addr_t list_dma;};
struct ufs_hba {void *mmio_base;};
static u32 regs[128], writes, stuck, active;
static bool streams_ok, permit, fault_rc, expired;
static struct ufs_hba h = {regs};
#define readl(p) (*(u32*)(p))
#define readl_poll_timeout(p,v,test,min,max) ((v=readl(p)),(test)?0:-ETIMEDOUT)
#define y2q_permit() permit
#define y2q_stream_report(r) ((void)(r),streams_ok)
#define y2q_ufs_note(...) ((void)0)
#define ufshcd_readl(h,r) regs[(r)/4]
#define ufshcd_writel(h,v,r) writel(v,regs+(r)/4)
#define atomic_read(p) (*(p))
#define READ_ONCE(x) (x)
static bool cold;
static void writel(u32 v, void *p) {
    unsigned off=(char*)p-(char*)regs;
    if (cold) {
        assert(writes<3 && !v);
        assert((off==(unsigned[]){0x60,0x80,0x34}[writes]));
    } else {
        assert(writes<4);
        assert((off==(unsigned[]){0x60,0x50,0x54,0x60}[writes]));
        assert((v==(unsigned[]){0,0x3000,0,1}[writes]));
    }
    if (++writes!=stuck) readl(p)=v;
}
'''
h = (src/'include/ufs/ufshci.h').read_text()
for name,value in re.findall(r'^\s*(REG_\w+)\s*=\s*(0x[0-9a-fA-F]+),',h,re.M):
    code+=f'#define {name} {value}\n'
code+=both('init/nop-list.h','struct y2q_swap {')
code+='\nstatic struct y2q_swap x;\n'
code+=both('init/y2q-read.c','static bool y7_live(', '#ifdef Y8_PROBE' if d.name=='s20-u8' else '/* Sole owner')
code+=both('drivers/ufs/core/ufshcd.c','static int y2q_retire(', '/* No UTP list')
code+=r'''
static void init(bool c) {
    memset(regs,0,sizeof(regs));
    streams_ok=permit=true; cold=c; expired=fault_rc=false;
    writes=stuck=active=0;
    x.base=regs; x.original=0x100002000ULL; x.slot.list_dma=0x3000;
    regs[0]=0x1587031f; regs[2]=0x300;
    regs[0x50/4]=0x2000; regs[0x54/4]=1;
    regs[0x30/4]=x.hcs=0x10f; regs[0x20/4]=x.is=0;
    regs[0x60/4]=regs[0x34/4]=1; regs[0x80/4]=c;
}
#define swap() swap_list(&x,x.original,x.slot.list_dma,false)
int main(void) {
    init(true); assert(!y2q_retire(&h) && writes==3);
    for(int i=0;i<5;i++) {
        init(true); regs[(int[]){0,8,0x24,0x58,0x78}[i]/4]^=1;
        assert(y2q_retire(&h)==-EBUSY && !writes);
    }
    init(true); streams_ok=false; assert(y2q_retire(&h)==-EBUSY && !writes);
    init(true); permit=false; assert(y2q_retire(&h)==-EBUSY && !writes);
    for(int i=1;i<=3;i++) {
        init(true); stuck=i;
        assert(y2q_retire(&h)==(i==3?-ETIMEDOUT:-EBUSY));
        assert(writes==(i==3?3:2));
    }
    for(int i=1;i<=4;i++) {
        init(false); stuck=i; assert(!swap() && writes==i);
    }
    for(int i=0;i<11;i++) {
        int off=(int[]){0x18,0x20,0x24,0x30,0x34,0x50,0x54,0x58,0x60,0x78,0x80}[i];
        init(false); regs[off/4]^=4; assert(!swap() && !writes);
        init(false); assert(swap() && writes==4 && y7_live());
        regs[off/4]^=4; assert(!y7_live());
    }
    init(false); assert(swap());
    for(active=0;active<16;active++)
        for(u32 bits=0;bits<32;bits++) {
            regs[0x58/4]=bits; regs[0x20/4]=1;
            assert(y7_live()==!(bits & ~active));
        }
    regs[0x58/4]=active=0;
    fault_rc=true; assert(!y7_live()); fault_rc=false;
    expired=true; assert(!y7_live()); expired=false;
    permit=false; assert(!y7_live() && writes==4);
#ifdef Y8_PROBE
    init(false); assert(swap()); x.ie=1;
    assert(!y7_live()); regs[0x24/4]=1; assert(y7_live());
    regs[0x24/4]=3; assert(!y7_live());
    regs[0x24/4]=1; regs[0x20/4]=4; assert(!y7_live());
    puts("PASS interrupt mask and UE controls");
#endif
    puts("PASS 11 retirement, 4 stalled swap writes, 11 register pairs, 512 tag masks, 3 stop flags");
}
'''
tmp=d/'tmp'
(tmp/'reg7.c').write_text(('#define Y8_PROBE 1\n' if d.name=='s20-u8' else '')+code)
for cc,arch in [('gcc','native'),('aarch64-linux-gnu-gcc','arm64')]:
    exe=tmp/('reg7-'+arch)
    sp.run([cc,'-Wall','-Werror','-O2','-o',exe,tmp/'reg7.c'],check=True)
    sp.run(['file',exe],check=True)
    if arch=='native':
        sp.run([exe],check=True)
    else:
        with open('/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock','rb') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            sp.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',exe],check=True)
