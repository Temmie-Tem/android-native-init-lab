"""Offline replay of the recorded y2q measurements. Never print disk contents.

Arguments: private U8 output and the three operator-supplied U6c, U7cc and
U7cw SSH directories in order. The logs are inputs only. Reconstruct omitted
UPIU fields from protocol constants, never treat them as captured bytes.
"""
import hashlib
from pathlib import Path
import re
import statistics
import subprocess as sp
import sys
import tempfile

here = Path(__file__).resolve().parent
d, u6, cold, warm = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
assert __debug__ and d==here.parents[4]/'private/analysis/s20-u8'
src=d/'linux-board'
config=d/'obj-board/.config'
if not src.exists():
    src=d/'source/board'
    config=src/'.config'
scratch=tempfile.TemporaryDirectory(dir=d)
tmp=Path(scratch.name)
files=[u6/'u6-read.txt',cold/'u7-read.txt',warm/'u7-read.txt']
logs=[f.read_text() for f in files]
print('input sha256',*[hashlib.sha256(f.read_bytes()).hexdigest() for f in files])
sizes=[62458880,2048,2048,15360]


def need(name,v,expected):
    if v!=expected:
        raise ValueError(f'check={name} measured={v} limit={expected}')


def registers(s):
    readings=re.findall(r'op=1 mib=([a-f0-9]{4})0000 arg2=0 val=([a-f0-9]+) rc=0 ',s)
    return {int(k,16):int(v,16) for k,v in readings}


def tuple_text(a):
    # The two unrecorded termination fields are supplied in the C test.
    order=[0x1568,0x1583,0x1561,0x1581,0x1560,0x1580,0x156a,0x1571]
    return ','.join(str(a[k]) for k in order)


def hardware(s):
    cap=re.findall(r'^cap=(\w+) ver=(\w+) hce=1 hcs=(\w+) ie=(\w+) is=(\w+) ahit=(\w+) '
                   r'hw=(\w+) param=(\w+) run=(\d+)/(\d+) db=(\d+)/(\d+)',s,re.M)
    assert len(cap)>=2
    for row in cap:
        vals=[int(v,16) for v in row]
        need('hci_version_caps',vals[:2],[0x1587031f,0x300])
        need('ready',vals[2]&255,15)
        need('idle_IE_AHIT_DB',vals[3:4]+vals[5:6]+vals[-2:],[0]*4)
    assert re.search(r'^live pd=0 usfcfg=1 sid=e0 matches=1 type=0 cb=(\d+) m=1 '
                     r'sid=4e0 matches=1 type=0 cb=\1 m=1',s,re.M)
    for name,low,high in re.findall(r'{ "([\w-]+)", (\d+), (\d+),', (src/'init/watch.inc').read_text()):
        val=int(re.search(fr'^{name} vote_uV=(\d+)',s,re.M)[1])
        if not int(low)<=val<=int(high):
            raise ValueError(f'check={name} measured={val} limit={low}..{high}')
    for name,expected in [('ref_clk',19200000),('core_clk',300000000),('core_clk_unipro',300000000)]:
        need(name,int(re.search(fr'^{name} hz=(\d+)',s,re.M)[1]),expected)
    cpu,guardian=map(int,re.search(r'worker_cpu=(\d+) guardian_cpu=(\d+)',s).groups())
    assert cpu != guardian
    return cpu


def replies(s,old=False):
    # U6s warm prefix occurs twice. Deduplicate by monotonic reply number.
    seen={}
    for line in s.splitlines():
        if not line.startswith('reply='): continue
        v=dict(re.findall(r'(\w+)=(\S+)',line))
        assert seen.setdefault(int(v['reply']),v)==v
    need('reply_count',len(seen),58 if old else 256)
    for number,v in seen.items():
        op=int(v['kind'])
        if old:
            # U6 descriptor pairs include geometry and health which U8 never requests.
            if op==3: continue
            op={4:5,5:7,6:8}.get(op,op)
        lu,tag,n,rc=[int(v[k]) for k in ('lu','tag','n','rc')]
        need('ocs',int(v['ocs'],16),0)
        budget=250000 if not op else 1000000
        if int(v['us'])>=budget:
            raise ValueError(f"check=deadline measured={v['us']} limit_lt={budget}")
        r=bytearray(96)
        r[0]=0x20 if not op else 0x36 if op<5 else 0x21
        r[2]=lu
        r[3]=tag
        for i,k in [(6,'rsp'),(7,'status'),(9,'d9')]: r[i]=int(v[k],16)
        r[10:12]=n.to_bytes(2,'big')
        if op in (1,2):
            r[12:14]=bytes([7-op,1])
        if op in (3,4):
            idx=0 if op==3 else 2
            lu=0 if not idx else (number-5)//(4 if 'variant=C' in s else 3)
            row=re.search(fr'U7 descraw idx={idx} lu={lu} n=(\d+) body=1 ([0-9a-f]+)',s)
            need('desc_length',int(row[1]),n)
            r[12:15]=bytes([1,idx,lu])
            r[18:20]=r[10:12]
            r[32:48]=bytes.fromhex(row[2])
            if not idx: r[65]=int(re.search(r'lu0_depth=(\d+)',s)[1])
            else:
                count=sizes[lu].to_bytes(8,'big')
                need('block_count_prefix',r[43:48],count[:5])
                r[43:51]=count
        elif n:
            need('sense_shape',n,20)
            r[32:34]=bytes([0,18])
            r[34:40]=bytes.fromhex(v['raw'])[:6]
            if v['hpb']=='0':
                r[41]=10
                r[46:48]=bytes(int(v[k],16) for k in ('asc','ascq'))
        yield f"{op} {lu} {tag} {rc} {v['hpb']} "+r.hex()


for path,s in zip(files,logs):
    cpu=hardware(s)
    irq=(path.parent/'irq.txt').read_text()
    usb=re.search(r'^\s*\d+:\s+((?:\d+\s+)+).*dwc3',irq,re.M)
    need('worker_USB_samples',int(usb[1].split()[cpu]),0)
for s in logs[:2]:
    a=registers(s)
    for k in [0x1520,0x1540,0x1561,0x1581]: need(f'lanes_{k:x}',a[k],2)
    need('unipro',a[0x15a9]&15,5)
    need('unipro_core',(a[0xd002]>>16)&4095,300)
    need('unipro_div',a[0xd002]&256,0)
    need('cycles_40ns',a[0x9007]&127,12)
    hcs,cfg,usclk=re.search(r'a=1 link pcs=\w+ hcs=(\w+) is=0 cfg1=(\w+) usclk=(\w+)',s).groups()
    need('ready',int(hcs,16)&255,15)
    need('ref_gate',(int(cfg,16)>>26)&1,1)
    need('sys1clk',int(usclk,16),300)
    assert re.search(r'link_rc=0 arg2=0 irq_is=404 ',s)
for s in logs[1:]:
    for lu,blocks in enumerate(sizes):
        disk='sd'+chr(97+lu)
        need('capacity',int(re.search(fr'^disk={disk} lu={lu} ro=1 bytes=(\d+)',s,re.M)[1]),4096*blocks)
        assert re.search(fr'^part={disk}\d+ .* ro=1$',s,re.M)
    assert s.count('U7 inquiry type=00 flags=00 version=06 len=1f')==4
    assert 'geometry=4 identity=ok' in s
assert 'items_failed=0 first=none rc=0 ua=0 replies=43' in logs[0]
assert 'sequence=0 issued=58 sha256_match=1' in logs[0]
assert 'job=qd1 rc=14' in logs[1] and 'worker=0' in logs[2]
warm_pa={int(k,16):int(v,16) for k,v in re.findall(r'^pa_(\w+)=(\w+)',logs[0],re.M)}
us=list(map(int,re.findall(r'^reply=\d+ kind=8 .*? us=(\d+)',logs[2],re.M)))
print('warm READ10 logged',len(us),'median_us',statistics.median(us),'3500..4300',sum(3500<=t<=4300 for t in us))
for depth,size,time in re.findall(r'^bench=qd(\d) bytes=(\d+) elapsed_us=(\d+)',logs[2],re.M):
    print('depth',depth,'us per batch',int(time)*int(depth)*131072/int(size))
conf=config.read_text()
for key in ['CONFIG_HZ_PERIODIC=y','CONFIG_HZ=250','# CONFIG_HIGH_RES_TIMERS is not set']:
    assert key in conf
inputs=[row for i,s in enumerate(logs) for row in replies(s,i==0)]
body=(src/'init/y2q-read.c').read_text()
mode=(here/'mode8.inc').read_text()
assert mode==(src/'init/mode8.inc').read_text()
for name in ('reply.inc','mode8.inc','gate7.inc','irq8.inc','proof8.inc','uic8.inc'):
    assert (here/name).read_bytes()==(src/'init'/name).read_bytes()
# Compile the actual decision functions. Supply no MMIO or device access.
code=r'''
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
#include <errno.h>
#include <endian.h>
typedef uint64_t u64;
typedef uint32_t u32;
typedef uint16_t u16;
typedef uint8_t u8;
static u32 get_unaligned_be16(const u8 *p){u16 v; memcpy(&v,p,2);return be16toh(v);}
static u32 get_unaligned_be32(const u8 *p){u32 v; memcpy(&v,p,4);return be32toh(v);}
static u64 get_unaligned_be64(const u8 *p){u64 v; memcpy(&v,p,8);return be64toh(v);}
static int y8_fail(const char *name,long long got,long long lo,long long hi,int rc){return rc;}
static int memchr_inv(const u8 *p, int v, int n){while(n--) if(*p++!=v)return 1;return 0;}
#define PA_HS_MODE_B 2
#define Y7_DEPTH 4
#define pr_info(...) ((void)0)
#define scsi_sg_copy_from_buffer(a,b,c) (c)
static bool published;
static u8 shared_depth,lu_depth[4];
static struct {struct {u8 list[128];} slot;} x;
static const u64 blocks[]={62458880,2048,2048,15360};
#include "reply.inc"
'''
gate=(here/'gate7.inc').read_text()
code+=gate[gate.index('enum y7_op'):gate.index('static bool y7_gate')]
code+='struct y7_slot {struct y7_io io; u8 data[32]; void *cmd;};\n'
code+=body[body.index('static int y7_judge('):body.index('static int y7_finish(')]
code+=mode[mode.index('struct y8_pa'):mode.index('static int y8_pa_read')]
code+=mode[mode.index('static int y8_tuple'):mode.index('static int y8_transition')]
code+='int main(void){\n'
for s in logs[:2]:
    code+='{struct y8_pa p={'+tuple_text(registers(s))+',0,0};assert(!y8_tuple(&p,false));}\n'
code+='struct y8_pa p={'+tuple_text(warm_pa)+',1,1};\n'
code+=r'''
    /* Recorded warm active TX=1 is legal, but not the requested result. */
    assert(p.active_tx==1 && y8_tuple(&p,true)==-ERANGE);
    p.active_tx=2;
    assert(!y8_tuple(&p,true)); p.tx=4; assert(y8_tuple(&p,true)==-ERANGE);
    u32 t,h;
    int units[7]={0,1,4,8,16,32,100};
    for(int g=1;g<=6;g++)for(int pg=1;pg<=6;pg++){
        assert(!y8_timings(g,pg,10,10,2,&t,&h));
        assert(t*units[pg]>10*units[g] && t>=10 && h*units[g]>=300);
    }
    assert(!y8_timings(6,6,10,10,2,&t,&h) && t==11 && h==3);
    assert(!y8_timings(1,6,1,10000,10000,&t,&h) && t==10000 && h==10000);
    assert(y8_timings(6,1,10000,1,2,&t,&h)==-ERANGE);
    assert(y8_timings(0,6,10,10,2,&t,&h)==-ERANGE);
    assert(y8_timings(1,7,10,10,2,&t,&h)==-ERANGE);
    unsigned op,lu,tag,hpb,count=0;
    int rc;
    while(scanf("%u %u %u %d %u ",&op,&lu,&tag,&rc,&hpb)==5){
        u8 r[512]={}; struct reply_info info=NO_SENSE_FIELDS;
        struct y7_slot slot={.io={op,lu,0,op==Y_READ?4096:op==Y_CAP?32:op==Y_INQ?36:0}};
        assert(tag<4 && lu<4);
        for(int i=0;i<96;i++)assert(scanf("%2hhx",&r[i])==1);
        u64 last=htobe64(blocks[lu]-1);memcpy(slot.data,&last,8);slot.data[10]=16;
        int actual=y7_judge(&slot,r,get_unaligned_be16(r+10),tag,&info);
        if(actual!=rc)fprintf(stderr,"reply %u op %u rc %d expected %d\n",count,op,actual,rc);
        assert(actual==rc && hpb==info.hpb);
        count++;
    }
    printf("PASS two cold tuples, warm and requested TX contrast, timing boundaries, %u reply verdicts\n",count);
}
'''
(tmp/'phone8.c').write_text(code)
for cc,arch in [('gcc','native'),('aarch64-linux-gnu-gcc','arm64')]:
    out=tmp/('phone8-'+arch)
    sp.run([cc,'-O2','-Wall','-Werror','-static','-iquote',here,tmp/'phone8.c','-o',out],check=True)
    sp.run(['file',out],check=True)
    cmd=[out]
    if arch=='arm64': cmd=['flock','/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock','qemu-aarch64',out]
    result=sp.check_output(cmd,input=('\n'.join(inputs)+'\n').encode())
    assert (str(len(inputs))+' reply verdicts').encode() in result
    print(arch,result.decode().strip())
scratch.cleanup()
