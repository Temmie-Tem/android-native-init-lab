"""U9 offline replay. Check both controller generations and actual backend I/O."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

import check7
import check8
from u9 import jobs

success = check8.success
# Worker result, second-generation proof commands (excluding UAs), PMCs.
fail = {'recover-busy':(-16,0,1), 'stop-readback':(-5,0,1),
        'recover-hce':(-5,0,1),'recover-link':(-67,0,1),
        'recover-pm':(-121,28,2),'recover-gpt':(-116,30,2),
        'repeat-reset':(-114,49,2),'bad-digest':(256,49,2)}


def focus(cold=True):
    return check8.focus(True) | set(fail)


def need(name,actual,want):
    if actual!=want:
        raise ValueError(f'check={name} measured={actual} limit={want}')


def offset(i):
    v=(i+0x9e3779b9)&0xffffffff
    v=((v^(v>>16))*0x85ebca6b)&0xffffffff
    v=((v^(v>>13))*0xc2b2ae35)&0xffffffff
    return ((v^(v>>16))&262143)*4096


def scan(path):
    # Stream the long VM capture. Store one byte per tag and compact
    # offsets. Preserve the original hash even for compressed evidence.
    digest=hashlib.sha256()
    order,addresses=[],set()
    bells,tags=bytearray(),bytearray()
    actual,media=[],[]
    run=enabled=ie=False
    masks=bytearray()
    ack=0
    with (path.open('rb') if path.exists() else gzip.open(path.with_suffix('.log.gz'),'rb')) as f:
        for line in f:
            digest.update(line)
            assert not any(x in line for x in (b'pwrite',b'ufs_err_',b'ufs_mcq_',b'ufs_exec_task'))
            if line.startswith(b'ufs_mmio_write'):
                reg,v=map(lambda x:int(x,16),re.fullmatch(
                    rb'ufs_mmio_write addr (\S+) data (\S+) size 4\n',line).groups())
                if reg==0x58:
                    assert run and enabled and len(addresses) in (2,3)
                    assert 0<v<2**32 and v.bit_count()==1
                    bells.append(v.bit_length()-1)
                    masks.append(ie)
                elif reg==0x20 and v==1:
                    assert ie
                    ack+=1
                else:
                    order.append(reg)
                    if reg==0x60:
                        assert v==int(not run)
                        run=bool(v)
                    if reg==0x34:
                        assert not run and v==int(not enabled)
                        enabled=bool(v)
                    if reg==0x50 and v:
                        assert not run and v%4096==0 and v not in addresses
                        addresses.add(v)
                    if reg==0x54: assert not run and not v
                    if reg==0x90: assert enabled and not run and v==0x16
                    if reg==0x24:
                        assert v==int(not ie)
                        ie=bool(v)
            elif line.startswith(b'ufs_exec_'):
                if line==b'ufs_exec_nop_cmd UTRLDBR slot 0\n':
                    actual.append(('nop',0))
                    tags.append(0)
                elif m:=re.fullmatch(rb'ufs_exec_query_cmd slot 0, opcode 0x([156])\n',line):
                    actual.append(('q',int(m[1])))
                    tags.append(0)
                else:
                    m=re.fullmatch(rb'ufs_exec_scsi_cmd slot (\d+), lun 0x([0-3]), opcode 0x(0|12|9e|28)\n',line)
                    assert m
                    actual.append((int(m[2]),int(m[3],16)))
                    tags.append(int(m[1]))
            elif line.startswith(b'blk_co_preadv'):
                m=re.match(rb'blk_co_preadv blk (\S+) .*?offset (\d+) bytes (\d+)',line)
                assert m
                media.append((int(m[1],16),int(m[2]),int(m[3])))
    assert Counter(bells)==Counter(tags) and ack
    assert len({x[0] for x in media[:4]})==4 and all(x[1:]==(0,512) for x in media[:4])
    assert sum(op==40 for _,op in actual)==len(media)-4
    return digest.hexdigest(),order,tags,masks,actual,media[4:]


def ssh(o,operations):
    s=(o/'ssh.out').read_text()
    receipt,=o.glob('u9-*.log')
    assert receipt.stat().st_mode&0o777==0o600 and 'SSH ended rc=0' in receipt.read_text()
    assert 'second-arm-refused' in s and 'SECOND_ARM_ACCEPTED' not in s
    lines=re.findall(r'^U9 (\d+) ([a-z0-9-]+)$',s,re.M)
    assert [int(i) for i,_ in lines]==list(range(1,len(lines)+1))
    if o.name=='vm-no-acm':
        assert lines==[('1','armed')] and 'unconfirmed=armed' in s and 'U9_READ_RC=5' in s
        return
    names=[name for _,name in lines if name!='tur-ua']
    proof='link cold-dma nop init-set init-poll queue-depth lu0 lu1 lu2 lu3 identity slow-gpt slow-hash slow-pa hs-prepare power-mode hs-pa hs-identity hs-gpt hs-hash1 hs-hash2'.split()
    need('stages',names,['armed','platform','cold-retire']+proof+
         ['scsi-host','sd0','sd1','sd2','sd3']+list(jobs[:9])+['software-fault','bcr']+
         proof+['hash-after','sustain','clean-stop','done'])
    assert 'refuse=' not in s and 'unconfirmed=' not in s
    for marker in ('worker=0','recovery=1 fresh_list=1 service=1','U9_READ_RC=0',
                   'geometry=4 identity=ok','pm=11 upmcrs=1','offline_lus=4',
                   'digest=hash-before bytes=268435456 match=1','digest=hash-after bytes=268435456 match=1'):
        assert marker in s,marker
    assert len(re.findall(r'^disk=sd[a-d] lu=[0-3] ro=1 bytes=\d+$',s,re.M))==4
    parts=re.findall(r'^part=(sd[a-d]\d+) start512=\d+ bytes=\d+ ro=1$',s,re.M)
    assert len(set(parts))==len(parts)==78
    assert re.findall(r'^probe=(sd[a-d]\d+) type=\S+$',s,re.M)==parts
    for job in jobs:
        assert f'result={job} rc=0' in s
    for job in jobs[2:]:
        row,=re.findall(fr'^bench={job} (.*)$',s,re.M)
        values=dict(field.split('=') for field in row.split())
        n,bs,size=[int(values[x]) for x in ('depth','block','bytes')]
        seconds=float(values['seconds'])
        assert n==depth(job) and bs==(4096 if job.startswith('rand') else 131072)
        assert size==operations[job]*bs and int(values['rc'])==0
        assert abs(size/1048576/seconds-float(values['MiB_s']))<.001
        assert abs(size/bs/seconds-float(values['iops']))<.06
        assert 0<=float(values['cpu_pct'])<=100 and int(values['samples'])>0
        assert max(int(values[k]) for k in ('start_mC','end_mC'))<=int(values['peak_mC'])<68000
        if job=='sustain':
            assert 59<=seconds<=62 and values['stop']=='time'
    assert len(re.findall('^sample=sustain ',s,re.M))>=50


def depth(job):
    return 8 if job=='sustain' else 1 if job.startswith('hash') else int(re.search(r'\d+',job)[0])


def trace(d,sha,case,console):
    o=d/f'vm-{case}'
    if case not in success and case not in fail:
        # The unchanged prefix has the U8 register order and exact wire
        # plan. Normalize only the diagnostic prefix for that checker.
        if case=='no-acm':
            ssh(o,{})
            assert b'Y2Q_UFS U9 worker=' not in console
            path=o/'qemu.log'
            with (path.open('rb') if path.exists() else gzip.open(path.with_suffix('.log.gz'),'rb')) as f:
                raw=f.read()
            assert not any(x in raw for x in (b'pwrite',b'ufs_mmio_write',b'ufs_exec_'))
            return dict(trace_sha256=hashlib.sha256(raw).hexdigest(),issued=0,read10=0,pm=0,
                        backend_writes=0,worker=None)
        return check8.trace(d,sha,case,console.replace(b'U9 ',b'U8 ').replace(b'Y9_NEXT',b'Y8_NEXT'))
    log=console.decode(errors='replace')
    digest,order,tags,masks,actual,media=scan(o/'qemu.log')
    rc,again,pm=fail.get(case,(0,49,2))
    need('worker',re.findall(r'Y2Q_UFS U9 worker=(-?\d+)',log),[str(rc)])
    need('trigger',log.count('U9 software_fault=1 recovery_attempt=1'),1)
    need('pmc',log.count('U9 cmd=2 mib=1571 '),pm)
    assert log.count('Attached SCSI disk')==4 and 'U9 bad-bios=15 revalidation=ro' in log
    assert 'U9 offline_lus=4' in log
    base=check7.command_list(case)
    split=21+(case=='ua-cap')
    proof=base[:split]+[(0,40)]*11+[(0,158)]+[(0,40)]*20
    plan=proof+base[split:-2048]
    expects=bytearray(len(proof))+bytearray([1])*(len(plan)-len(proof))
    ident=media[0][0]
    table=[(ident,i*4096,4096) for i in (1,2,3,0)]
    chunk=[(ident,i*4096,131072) for i in range(64,320,32)]
    fixed=table+chunk+table+chunk*2
    assert media[:32]==fixed and all(n==4096 for _,_,n in media[32:134])
    position=134
    counters={j:(int(i),int(f)) for j,i,f in re.findall(
        r'U9 completions=([\w-]+) interrupt=(\d+) fallback=(\d+)',log)}
    operations,peaks={},{}
    stages=re.findall(r'Y9_NEXT \d+ ([\w-]+)',log)
    after=stages[stages.index('software-fault')+1:]
    for j in jobs[2:]:
        if j=='hash-after':
            if not again: break
            second=[('nop',0),('q',6),('q',5),('q',1)]
            for lu in range(4):
                second.extend([('q',1),(lu,0)])
                if after[after.index('lu'+str(lu))+1]=='tur-ua':
                    second.append((lu,0))
                second.append((lu,158))
            second+=proof[split-1:]
            second=second[:again+after.count('tur-ua')]
            plan.extend(second)
            expects.extend(bytearray(len(second)))
            count=second.count((0,40))
            assert media[position:position+count]==fixed[:count]
            position+=count
            if case in fail and case!='bad-digest': break
        irq,fallback=counters[j]
        n=irq+fallback
        assert 0<n and (irq==0 if case=='lost-irq' else irq>0)
        high=int(re.search(fr'U9 job={j} rc=\d+ peak_slots=(\d+)',log)[1])
        assert 1<=high<=depth(j)
        peaks[j]=high
        assert set(tags[len(plan):len(plan)+n])==set(range(high))
        batch=media[position:position+n]
        if j.startswith('hash'): assert n==2048
        if j.startswith('rand'):
            # blk-mq may merge adjacent pages from independent readers.
            # Re-expand every PRD. Verify exact multiplicity and locations.
            assert all(x==ident and 4096<=z<=131072 and not (y|z)%4096 for x,y,z in batch)
            pages=[off for _,y,z in batch for off in range(y,y+z,4096)]
            operations[j]=len(pages)
            assert n<=len(pages)<=65536 and sorted(pages)==sorted(offset(i) for i in range(len(pages)))
        else:
            operations[j]=n
            assert n<=(1048576 if j=='sustain' else 8192)
            assert all(x==ident and z==131072 for x,_,z in batch)
            offsets=[y for _,y,_ in batch]
            assert (offsets if high==1 else sorted(offsets))==sorted(i%8192*131072 for i in range(n))
        if case=='slow-qd' and j=='seq1':
            start=float(re.search(r'\[\s*([\d.]+)\] Y9_NEXT \d+ seq1',log)[1])
            finish=float(re.search(r'\[\s*([\d.]+)\] U9 job=seq1 ',log)[1])
            assert 13<=n<=16 and 3<=finish-start<4,(n,finish-start)
        plan.extend([(0,40)]*n)
        expects.extend(bytearray([1])*n)
        position+=n
        if case=='bad-digest' and j=='hash-after': break
    need('media_count',position,len(media))
    need('wire_count',len(actual),len(plan))
    assert actual==plan and masks==expects
    prefix=[0x34,0x90,0x54,0x50,0x60,0x60,0x34,0x50,0x20,0x34,0x90,0x54,0x50,0x60,0x20,0x24,0x24]
    if case!='recover-busy': prefix.append(0x60)
    if case not in ('recover-busy','stop-readback'):
        prefix.append(0x34)
        if case!='recover-hce':
            prefix.extend([0x50,0x20,0x34,0x90])
            if case!='recover-link':
                prefix.extend([0x54,0x50,0x60,0x20])
                if case in ('recover-pm','recover-gpt'): prefix.append(0x60)
                else: prefix.extend([0x24,0x24])
    if case in success:
        prefix.append(0x60)
        assert f'U9 offline=-108 submitted={len(plan)} active=0' in log
        assert log.count('U9 idle_stop=1')==2 and log.count('U9 recovery=1 fresh_list=1 service=1')==1
        assert 'U9 pacp=after' in log and 'U9 pacp=pre-reset' in log
        hashes=re.findall(r'U9 hash=[\w-]+ sha256=([a-f0-9]{64}) match=1',log)
        assert len(hashes)==6 and len(set(hashes))==1
        if case=='normal':
            sweep=re.findall(r'U9 sweep kind=(\d+) refused=255',log)
            assert len(sweep)==127 and set(map(int,sweep))==set(range(1,9))
        if case=='absent': ssh(o,operations)
    else:
        assert 'sustain' not in after and 'U9 refuse check=' in log
        if case=='repeat-reset': assert 'check=reset_spent measured=1 limit=0..0' in log
        if case=='bad-digest': assert 'job=hash-after rc=256' in log
    need('register_order',order,prefix)
    return dict(trace_sha256=digest,issued=len(plan),read10=len(media),pm=pm,backend_writes=0,
                worker=rc,attempts=1,peak=max(tags)+1,peaks=peaks)


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1])
    saved=json.loads((root/'checks.json').read_text())['guests']
    assert set(saved)==focus()
    for name,record in saved.items():
        console=(root/f'vm-{name}/console.log').read_bytes()
        result=trace(root,lambda p:hashlib.sha256(p.read_bytes()).hexdigest(),name,console)
        result['log_sha256']=hashlib.sha256(console).hexdigest()
        for k,v in result.items(): need(name+'/'+k,v,record[k])
    print('PASS',len(saved),'guest traces against original receipts')
