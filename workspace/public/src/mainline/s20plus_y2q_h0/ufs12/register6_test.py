"""Exercise the rendered warm PA and board retirement decisions using fake registers."""
from pathlib import Path
import fcntl
import re
import subprocess as sp
import sys

d = Path(sys.argv[1]).resolve(strict=True)
assert __debug__ and d in (
    Path(__file__).resolve().parents[5]/'private/analysis/s20-u6',
    Path(__file__).resolve().parents[5]/'private/analysis/s20-u6b')
src = d/'linux-board'


def cut(path, start, end):
    s = (src/path).read_text()
    i = s.index(start)
    return s[i:s.index(end,i)]


h = (src/'include/ufs/ufshci.h').read_text()
pa = (src/'include/ufs/unipro.h').read_text()
code = r'''
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <assert.h>
#include <errno.h>
#include <string.h>
typedef uint32_t u32;
typedef uint16_t u16;
typedef uint64_t dma_addr_t;
#define __iomem
#define FIXTURE 0
#define ARRAY_SIZE(x) (sizeof(x)/sizeof(*(x)))
#define UIC_ARG_MIB(a) ((a)<<16)
#define UIC_COMMAND_COMPL 0x400
#define UIC_ERROR 4
#define upper_32_bits(v) ((u32)((v)>>32))
#define lower_32_bits(v) ((u32)(v))
struct y2q_nop_slot {dma_addr_t list_dma;};
static u32 regs[128], writes, cmd, notes, fault;
static const u32 attrs[]={0x1568,0x1583,0x1560,0x1580,0x156a,0x1571,0x1561,0x1581};
#define readl(p) (*(u32*)(p))
#define readl_poll_timeout(p,v,test,min,max) ((v=readl(p)),(test)?0:-ETIMEDOUT)
#define y2q_permit() (fault!=1)
#define y5_stage(n) (assert(!strcmp(n,"warm-pa")),fault==2)
static void writel(u32 value, void *p) {
    int off=(char*)p-(char*)regs;
    assert((off==(int[]){0x20,0x94,0x98,0x9c,0x90}[writes%5]));
    writes++;
    switch(off){
    case 0x20:
        assert(value==0x400 || (!cmd && value==0x404));
        if (fault!=3) regs[8]&=~value;
        break;
    case 0x94: assert(cmd<8 && value==attrs[cmd]<<16); break;
    case 0x98: case 0x9c: assert(!value); break;
    case 0x90:
        assert(value==1 && !(regs[8]&0x404)); cmd++;
        if (fault!=4) regs[8]|=0x400;
        if (fault==5) regs[8]|=4;
        if (fault==6) regs[0x98/4]=1;
        if (fault==7) regs[0x58/4]=1;
        if (fault==8) regs[0x50/4]=0;
        regs[0x9c/4]=cmd;
        break;
    default: assert(0);
    }
}
static void note(const char *fmt, unsigned attr, unsigned val){
    assert(attr==attrs[notes] && val==notes+1); notes++;
}
#define y2q_ufs_note note
'''
for name,value in re.findall(r'^\s*((?:REG_\w+|UIC_CMD_DME_GET))\s*=\s*(0x[0-9a-fA-F]+),',h,re.M):
    code+=f'#define {name} {value}\n'
code+='\n'.join(re.findall(r'^#define PA_\w+\s+0x[0-9a-fA-F]+$',pa,re.M))+'\n'
code+=cut('init/nop-list.h','struct y2q_swap {','static bool swap_list(')
code+='static struct y2q_swap x;\n'
code+=cut('init/y2q-read.c','static int warm_pa(', 'static int item(')
code+=r'''
#undef y2q_ufs_note
#define y2q_ufs_note(...) ((void)0)
#define y2q_stream_report(r) ((void)(r),fault!=9)
#define ufshcd_readl(h,r) regs[(r)/4]
struct ufs_hba {int unused;};
'''
code+=cut('drivers/ufs/core/ufshcd.c','static int y2q_retire(', '/* No UTP list')
code+=r'''
static void init(int which) {
    fault=which; writes=cmd=notes=0; memset(regs,0,sizeof(regs));
    x.base=regs; regs[0x50/4]=x.slot.list_dma=0x2000;
    regs[0x20/4]=x.is=0x405; regs[0x30/4]=x.hcs=0x10f;
    regs[0x60/4]=regs[0x34/4]=1;
    regs[0]=0x1587031f; regs[2]=0x300;
}
int main(void) {
    init(0); assert(!warm_pa() && cmd==8 && writes==40 && notes==8);
    init(0); regs[8]=x.is=0x400; assert(!warm_pa() && notes==8);
    for (int i=1;i<=8;i++) {
        init(i); assert(warm_pa() && !notes && cmd==(i>=4));
    }
    for (int i=0;i<5;i++) {
        init(0); regs[(int[]){0x18,0x24,0x58,0x78,0x80}[i]/4]=1;
        assert(warm_pa() && !writes);
    }
    init(0); regs[0x60/4]=regs[0x34/4]=0;
    assert(!y2q_retire(NULL));
    for (int i=0;i<8;i++) {
        int r=(int[]){0,8,0x24,0x58,0x78,0x60,0x80,0x34}[i]/4;
        regs[r]^=1; assert(y2q_retire(NULL)); regs[r]^=1;
    }
    fault=9; assert(y2q_retire(NULL));
    fault=1; assert(y2q_retire(NULL) && !writes);
    puts("PASS 15 warm PA, 11 retirement cases");
}
'''
tmp=d/'tmp'
(tmp/'reg6.c').write_text(code)
for cc,arch in [('gcc','native'),('aarch64-linux-gnu-gcc','arm64')]:
    exe=tmp/('reg6-'+arch)
    sp.run([cc,'-Wall','-Werror','-O2','-o',exe,tmp/'reg6.c'],check=True)
    sp.run(['file',exe],check=True)
    if arch=='native':
        sp.run([exe],check=True)
    else:
        with open('/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock','rb') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            sp.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',exe],check=True)
