"""Test the actual pre-doorbell predicate with independent wire fixtures."""
from pathlib import Path
import subprocess as sp
import sys

d=Path(sys.argv[1]).resolve(strict=True)
assert d.name in ('s20-u2','s20-u3','s20-u4','s20-u5') and d.parent==Path(__file__).resolve().parents[5]/'private/analysis'
board=d/'linux-board/init'
model=d/'linux-model/init'
if not board.exists() and not model.exists():
    board=d/'retained/board/init'
    model=d/'retained/model/init'
for f in ['pure.h','policy.h','backup_cdb.h','y2q-read.c','header-sha.h']:
    assert (board/f).read_bytes()==(model/f).read_bytes()
source=(board/'y2q-read.c').read_text()
text=r'''
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
#include <endian.h>
typedef uint8_t u8;
typedef uint16_t u16;
#include "pure.h"
#include "policy.h"
static u8 u[4096], d[4096];
static const uint64_t bus=0x1234000;
static struct { struct {u8 *command,*list; uint64_t command_dma;} slot; } x={{u,d,0x1233000}};
static void put_unaligned_be32(uint32_t v,u8 *p){v=htobe32(v);memcpy(p,&v,4);}
static void put_unaligned_le32(uint32_t v,u8 *p){v=htole32(v);memcpy(p,&v,4);}
static void put_unaligned_le64(uint64_t v,u8 *p){v=htole64(v);memcpy(p,&v,8);}
static uint32_t get_unaligned_be32(u8 *p){uint32_t v;memcpy(&v,p,4);return be32toh(v);}
static u8 *memchr_inv(u8 *p,u8 v,int n){while(n--){if(*p!=v)return p;p++;}return NULL;}
'''
text+=source[source.index('enum step {'):source.index('static struct y2q_swap x;')]
text+=source[source.index('static bool permit('):source.index('static bool reset_ua(')]
text+=r'''
static unsigned long count;
static void change(enum step st,u8 *p,unsigned size)
{
    for (unsigned i=0;i<size;i++) {
        u8 saved=p[i];
        for (unsigned b=0;b<256;b++) {
            p[i]=b;
            assert(permit(st)==(b==saved));
            count+=b!=saved;
        }
        p[i]=saved;
    }
}

int main(void) {
    for (int st=NOP;st<=GPT;st++) {
        memset(u,0,sizeof(u)); memset(d,0,sizeof(d)); memset(u+512,255,512);
        d[3]=16; d[8]=15; d[17]=0x30; d[18]=0x23; d[19]=1;
        d[24]=128; d[26]=128;
        if (st==SET_INIT || st==GET_INIT) {
            u[0]=22; u[5]=st==SET_INIT?129:1; u[12]=st==SET_INIT?6:5; u[13]=1;
        }
        if (st>=TUR) u[0]=1;
        if (st>=CAP) {
            u[1]=64; d[3]=20; d[28]=d[31]=1;
            u[1025]=64; u[1026]=35; u[1027]=1;
            if (st==CAP) {
                u[15]=32; u[16]=158; u[17]=16; u[29]=32; u[1036]=31;
            } else {
                u[14]=16; u[16]=40; u[21]=1; u[24]=1; u[1036]=255; u[1037]=15;
            }
        }
        assert(permit(st));
        change(st,d,32); change(st,u,1040);
    }
    printf("6 fixtures accepted, %lu one-byte mutations refused\n",count);
}
'''
tmp=d/'tmp'
(tmp/'check-gate.c').write_text(text)
for compiler,output in [('gcc','native'),('aarch64-linux-gnu-gcc','arm64')]:
    sp.run([compiler,'-Wall','-Werror','-O2','-iquote',board,'-o',tmp/output,tmp/'check-gate.c'],check=True)
    sp.run(['file',tmp/output],check=True)
sp.run([tmp/'native'],check=True)
