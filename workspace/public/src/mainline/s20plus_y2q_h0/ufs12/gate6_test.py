"""Run the rendered predicate on independent raw slot images. No host I/O."""
import fcntl
from pathlib import Path
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
d = Path(sys.argv[1]).resolve(strict=True)
assert __debug__ and d in (
    here.parents[4]/'private/analysis/s20-u6',
    here.parents[4]/'private/analysis/s20-u6c')
board = d/'linux-board/init'
model = d/'linux-model/init'
for f in ['y2q-read.c','inventory6.h','nop-list.h']:
    assert (board/f).read_bytes() == (model/f).read_bytes()
source = (board/'y2q-read.c').read_text()
gate = (here/'gate6.inc').read_text()
assert source.count(gate) == 1
assert source.count('writel(1,b+REG_UTP_TRANSFER_REQ_DOOR_BELL)') == 1
assert source.count('!permit(step,lu,arg,cold,init_sent)') == 1
core = (board.parent/'drivers/ufs/core/ufshcd.c').read_text()
assert core.count('y2q generic issue refused') == 2
text = r'''
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
#include <endian.h>
typedef uint8_t u8;
typedef uint32_t u32;
static u8 u[4096], d[4096];
static const uint64_t bus=0x1234000;
static struct { struct {u8 *command,*list; uint64_t command_dma;} slot; } x={{u,d,0x1233000}};
static void put_unaligned_be32(uint32_t v,u8 *p){v=htobe32(v);memcpy(p,&v,4);}
static void put_unaligned_le32(uint32_t v,u8 *p){v=htole32(v);memcpy(p,&v,4);}
static void put_unaligned_le64(uint64_t v,u8 *p){v=htole64(v);memcpy(p,&v,8);}
static u8 *memchr_inv(u8 *p,u8 v,int n){while(n--){if(*p!=v)return p;p++;}return NULL;}
''' + gate + r'''
static unsigned long count, fixtures;
static void exercise(enum step st, u8 lu, u32 arg, bool cold) {
    const bool sent = st >= GET_INIT;
    memset(u,0,sizeof(u)); memset(d,0,sizeof(d)); memset(u+512,255,512);
    d[3]=16; d[8]=15; d[17]=0x30; d[18]=0x23; d[19]=1;
    d[24]=128; d[26]=128;
    if (st==SET_INIT || st==GET_INIT) {
        u[0]=22; u[5]=st==SET_INIT?129:1; u[12]=st==SET_INIT?6:5; u[13]=1;
    } else if (st==DESC) {
        u[0]=22; u[5]=1; u[12]=1; u[13]=arg; u[14]=lu; u[19]=255;
    } else if (st!=NOP) {
        u[0]=1; u[2]=lu;
        if (st!=TUR) {
            u[1]=64; d[3]=20; d[28]=d[31]=1;
            u[1025]=64; u[1026]=35; u[1027]=1;
            if (st==CAP) {
                u[15]=32; u[16]=158; u[17]=16; u[29]=32; u[1036]=31;
            } else {
                u[14]=16; u[16]=40; u[24]=1; u[1036]=255; u[1037]=15;
                for (int i=0;i<4;i++) u[21-i]=(arg>>(8*i))&255;
            }
        }
    }
    assert(permit(st,lu,arg,cold,sent));
    assert(!permit(99,lu,arg,cold,sent));
    if (st==SET_INIT || st==GET_INIT) assert(!permit(st,lu,arg,cold,!sent));
    if (st==DESC || lu || (st==GPT && arg>3)) assert(!permit(st,lu,arg,1,sent));
    fixtures++;
    for (unsigned i=0;i<1072;i++) {
        u8 *p=i<32?d+i:u+(i-32);
        u8 saved=*p;
        for (unsigned b=0;b<256;b++) {
            *p=b;
            assert(permit(st,lu,arg,cold,sent)==(b==saved));
            count+=b!=saved;
        }
        *p=saved;
    }
    if (st>=TUR || st==DESC) {
        for (unsigned i=4;i<256;i++) {
            u[st==DESC?14:2]=i;
            assert(!permit(st,i,arg,cold,sent));
        }
    }
}
int main(void) {
    for (int c=0;c<2;c++) {
        exercise(NOP,0,0,c); exercise(SET_INIT,0,0,c); exercise(GET_INIT,0,0,c);
        for (int i=0;i<(c?1:4);i++) {
            exercise(TUR,i,0,c); exercise(CAP,i,0,c);
            if (!c) exercise(DESC,i,2,c);
        }
        for (int i=0;i<4;i++) exercise(GPT,0,i,c);
    }
    exercise(DESC,0,0,0); exercise(DESC,0,7,0); exercise(DESC,0,9,0);
    exercise(GPT,0,62458847,0); exercise(GPT,0,62458848,0); exercise(GPT,0,62458879,0);
    printf("%lu fixtures accepted, %lu one-byte mutations refused\n",fixtures,count);
}
'''
tmp = d/'tmp'
(tmp/'check-gate.c').write_text(text)
for cc,arch in [('gcc','native'),('aarch64-linux-gnu-gcc','arm64')]:
    exe = tmp/('gate-'+arch)
    sp.run([cc,'-Wall','-Werror','-O2','-o',exe,tmp/'check-gate.c'],check=True)
    sp.run(['file',exe],check=True)
    if arch == 'native':
        sp.run([exe],check=True)
    else:
        with open('/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock','rb') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            sp.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',exe],check=True)
