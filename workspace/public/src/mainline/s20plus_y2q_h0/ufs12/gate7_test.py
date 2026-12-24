"""Independent byte images for the single U7 submission gate, all supported tags."""
import fcntl
from pathlib import Path
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
c = Path(sys.argv[1]).resolve(strict=True)
assert __debug__ and c in (
    here.parents[4]/'private/analysis/s20-u7c',
    here.parents[4]/'private/analysis/s20-u7cc',
    here.parents[4]/'private/analysis/s20-u8',
    here.parents[4]/'private/analysis/s20-u9',
    here.parents[4]/'private/analysis/s20-c1')
# C1 is one warm tree: it is its own warm and cold peer.
w = c if c.name == 's20-c1' else c.with_name(c.name[:-1]+'w')
gate = (here/'gate7.inc').read_bytes()
for d in ((c,) if c.name in ('s20-u8','s20-u9') else (c,w)):
    for mode in ('board','model'):
        src = d/('linux-'+mode)
        assert (src/'init/gate7.inc').read_bytes()==gate
        body = (src/'init/y2q-read.c').read_text()
        assert body.count('writel(BIT(t),b+REG_UTP_TRANSFER_REQ_DOOR_BELL)')==1
        assert body.count('!y7_gate(&io,t,started,published')==1
        assert (src/'drivers/ufs/core/ufshcd.c').read_text().count('y2q generic issue refused')==2
        assert (body if c.name == 's20-c1' else body.replace('#define Y7_COLD 0','#define Y7_COLD 1')) == (c/'linux-board/init/y2q-read.c').read_text()
        for p in ('drivers/scsi/sd.c','drivers/scsi/scsi_sysfs.c','block/ioctl.c','block/blk-core.c'):
            assert (src/p).read_bytes()==(c/'linux-board'/p).read_bytes()
text = r'''
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <string.h>
#include <endian.h>
typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;
static const u64 blocks[]={62458880,2048,2048,15360};
static void put_unaligned_be32(u32 x, u8 *p){x=htobe32(x); memcpy(p,&x,4);}
static void put_unaligned_le64(u64 x, u8 *p){x=htole64(x); memcpy(p,&x,8);}
static void put_unaligned_le32(u32 x, u8 *p){x=htole32(x); memcpy(p,&x,4);}
static const void *memchr_inv(const u8 *p,u8 b,int n){while(n--){if(*p!=b)return p;p++;}return NULL;}
#include "gate7.inc"
static unsigned long accepted,mutants;
static u8 d[32], u[1040];
#define passes() y7_gate(&r,t,started,live,d,u,0x1233000,0x1240000)
static void check(enum y7_op op, u32 t, u32 lu, u32 lba, u32 n, bool live, bool valid)
{
    struct y7_io r={op,lu,lba,n};
    bool started=op!=Y_NOP && op!=Y_SET;
    memset(d,0,sizeof(d)); memset(u,0,sizeof(u)); memset(u+512,255,512);
    d[3]=16; d[8]=15; d[17]=0x30; d[18]=0x23; d[19]=1;
    d[24]=128; d[26]=128; u[3]=t;
    if (op==Y_SET || op==Y_POLL) {
        u[0]=22; u[5]=op==Y_SET?129:1; u[12]=op==Y_SET?6:5; u[13]=1;
    } else if (op==Y_DEVICE || op==Y_UNIT) {
        u[0]=22; u[5]=1; u[12]=1; u[13]=op==Y_UNIT?2:0; u[14]=lu; u[19]=255;
    } else if (op>=Y_TUR) {
        u[0]=1; u[2]=lu;
        if (op==Y_CAP) { u[16]=158; u[17]=16; u[29]=32; }
        if (op==Y_INQ) { u[16]=18; u[20]=36; }
        if (op==Y_READ) {
            u[16]=40; u[24]=n/4096;
            for(int i=0;i<4;i++) u[21-i]=lba>>(8*i);
        }
    }
    if (n) {
        u[1]=64; d[3]=20; d[28]=d[31]=1;
        u[1026]=36; u[1027]=1;
        for(int i=0;i<4;i++) {u[15-i]=n>>(8*i);u[1036+i]=(n-1)>>(8*i);}
    }
#ifdef Y8_PROBE
    if (live) d[3]|=1;
#endif
    assert(passes()==valid);
    if (!valid) return;
    accepted++;
    started=!started; assert(!passes()); started=!started;
    for(int i=0;i<1072;i++){
        u8 *p=i<32?d+i:u+(i-32);
        u8 saved=*p;
        for(int byte=0;byte<256;byte++) {
            if(byte==saved) continue;
            *p=byte; assert(!passes()); mutants++;
        }
        *p=saved;
    }
}
int main(void)
{
    check(Y_NOP,0,0,0,0,0,1); check(Y_SET,0,0,0,0,0,1);
    check(Y_POLL,0,0,0,0,0,1); check(Y_DEVICE,0,0,0,0,0,1);
    check(Y_READ,0,0,1,4096,0,1);
    for(int i=0;i<4;i++){
        check(Y_UNIT,0,i,0,0,0,1);
        check(Y_TUR,i,i,0,0,1,1);
        check(Y_INQ,i,i,0,36,1,1);
        check(Y_CAP,i,i,0,32,1,1);
        check(Y_READ,i,i,0,4096,1,1);
        check(Y_READ,i,i,blocks[i]-32,131072,1,1);
        check(Y_READ,i,i,blocks[i]-31,131072,1,0);
        check(Y_READ,i,i,0xffffffff,4096,1,0);
    }
    for(int i=4;i<256;i++){
        check(Y_READ,0,i,1,4096,1,0); check(Y_UNIT,0,i,0,0,0,0);
        check(Y_INQ,0,i,0,36,1,0); check(Y_CAP,0,i,0,32,1,0);
        check(Y_TUR,0,i,0,0,1,0);
    }
#ifdef Y9
    for (int i=4;i<32;i++) check(Y_READ,i,0,1,4096,1,1);
    for (int i=32;i<256;i++) check(Y_READ,i,0,1,4096,1,0);
#else
    check(Y_READ,4,0,1,4096,1,0);
#endif
    check(Y_READ,0,0,0,135168,1,0);
    check(Y_READ,0,0,0,42,1,0); check(Y_READ,0,0,0,0,1,0);
#ifdef Y8_PROBE
    for (int i=0;i<4;i++) if(i!=1) check(Y_READ,0,0,i,4096,0,1);
    for (int i=64;i<320;i+=32) check(Y_READ,0,0,i,131072,0,1);
    for (int i=0;i<352;i++){
        if(i>3) check(Y_READ,0,0,i,4096,0,0);
        if(i<64 || i>=320 || i%32) check(Y_READ,0,0,i,131072,0,0);
        check(Y_READ,0,0,i,8192,0,0);
    }
    check(Y_READ,0,1,0,4096,0,0); check(Y_READ,1,0,0,4096,0,0);
#else
    check(Y_READ,0,0,0,4096,0,0);
#endif
    check(Y_SET,0,0,0,0,1,0);
    check(Y_UNIT,0,0,0,0,1,0); check(Y_INQ,0,0,0,36,0,0);
    check(Y_CAP,0,0,0,36,1,0); check(Y_NOP,0,0,0,0,1,0);
    printf("PASS %lu valid images, %lu byte mutations refused, bounds and LU denials\n",accepted,mutants);
}
'''
if c.name=='s20-u9': text='#define Y9 1\n'+text
tmp = c/'tmp'
(tmp/'wire7.c').write_text(('#define Y8_PROBE 1\n' if c.name in ('s20-u8','s20-u9') else '')+text)
for cc,arch in [('gcc','native'),('aarch64-linux-gnu-gcc','arm64')]:
    exe=tmp/('wire7-'+arch)
    sp.run([cc,'-Wall','-Werror','-O2','-iquote',here,tmp/'wire7.c','-o',exe],check=True)
    sp.run(['file',exe],check=True)
    if arch=='native':
        sp.run([exe],check=True)
    else:
        with open('/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock','rb') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            sp.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',exe],check=True)
