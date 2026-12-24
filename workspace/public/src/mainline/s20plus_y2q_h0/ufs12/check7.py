"""Replay U7 UFS/blk traces and SSH transcripts without printing partition data."""
from collections import Counter
import re

quiet = {'no-ack','no-acm'}
damaged = {'write','wlun','direction','prdt'}
faults = {'link-error','timeout','reset'}
early = {'attr':1,'purge':1,'rpmb':3,'identity':21,'small':5,
         'busy':0,'bad-stream':0,'unmapped':0,'malformed':21,
         'unit-off':17,'unit-bs':9,'unit-short':13}
# Replies the parser must accept (the commands do not change) and one unit
# attention that costs one extra RC16. After publication a unit attention,
# or a malformed reply, still takes the disks offline.
accepted = {'recovered','hpb-note','event-alert','devinfo-bits','desc-sense','real','depth-zero'}
late = {'hpb-bad':-71,'ua-live':-5}
late_n = {'hpb-bad':28,'ua-live':27}
negative = set(early) | damaged | faults | set(late)
success = {'normal','absent','ua-cap'} | accepted


def focus(cold):
    return success | negative | quiet | {'p-readback'} | (
        {'startup-fail','stuck-reset'} if cold else {'nolink'})


def command_list(case):
    # (LU, opcode) for SCSI. Mark the NOP and Queries separately.
    result = [('nop',0),('q',6),('q',5),('q',1)]
    for lu in range(4):
        result += [('q',1),(lu,0),(lu,0),(lu,0x9e)]
        if case=='ua-cap' and not lu: result.append((0,0x9e))
    result += [(0,0x28)]  # sealed pre-publication identity
    for lu,n in enumerate([7,5,5,7]):
        result += [(lu,0x12),(lu,0),(lu,0x9e),(lu,0),(lu,0x9e)]
        result += [(lu,0x28)]*n
    result += [(0,0),(0,0x9e)]  # explicit VM revalidation
    for lu,n in enumerate([37,2,2,37]):
        result += [(lu,0x28)]*n
    result += [(0,0x28)]*2048
    return result


def check_ssh(o, cold, case):
    out = (o/'ssh.out').read_text()
    receipt, = o.glob('u7-*.log')
    assert receipt.stat().st_mode & 0o777 == 0o600
    assert 'SSH ended rc=0' in receipt.read_text()
    assert 'second-arm-refused' in out and 'SECOND_ARM_ACCEPTED' not in out
    lines = re.findall(r'^U7 (\d+) ([a-z0-9-]+)$',out,re.M)
    if case=='no-acm':
        assert lines==[('1','armed')] and 'U7_READ_RC=5' in out
        assert 'unconfirmed=armed' in out and 'worker=' not in out
        return
    prefix = 'cold-retire link cold-dma' if cold else 'streams inherited-hci warm-dma swap'
    expected = ('armed platform '+prefix+' nop init-set init-poll queue-depth '+
                ''.join(f'lu{i} tur-ua ' for i in range(4))+
                'identity scsi-host sd0 sd1 sd2 sd3 partitions identify qd1 qd4 done')
    assert lines == [(str(i),s) for i,s in enumerate(expected.split(),1)]
    assert 'variant='+('C' if cold else 'W') in out and 'launch=0 link=0' in out
    assert 'U7_READ_RC=0' in out and 'worker=0' in out and 'unconfirmed=' not in out
    assert len(re.findall(r'^disk=sd[a-d] lu=[0-3] ro=1 bytes=\d+$',out,re.M))==4
    parts = re.findall(r'^part=(sd[a-d]\d+) start512=\d+ bytes=\d+ ro=1$',out,re.M)
    assert len(parts)==len(set(parts))==78
    assert re.findall(r'^probe=(sd[a-d]\d+) type=\S+$',out,re.M)==parts
    for job in ('partitions','identify','qd1','qd4'):
        assert f'result={job} rc=0' in out
    for depth in (1,4):
        row, = re.findall(fr'^bench=qd{depth} bytes=134217728 elapsed_us=(\d+) MiB_s=([.\d]+) '
                          r'cpu_pct=([.\d]+) start_mC=(\d+) peak_mC=(\d+) end_mC=(\d+) samples=(\d+)$',out,re.M)
        us, rate, cpu, start, peak, end, samples = map(float,row)
        assert us>0 and abs(128000000/us-rate)<.006 and 0<=cpu<=100
        assert max(start,end)<=peak<68000 and samples>0


def trace(d, sha, case, console):
    o = d/('vm-'+case)
    cold = d.name.endswith('c')
    log = (o/'qemu.log').read_text()
    assert not any(k in log for k in ('pwrite','ufs_err_','ufs_mcq_','ufs_exec_task')),case
    regs = [(int(r,16),int(v,16)) for r,v in re.findall(
        r'^ufs_mmio_write addr (\S+) data (\S+) size 4$',log,re.M)]
    assert len(regs)==log.count('ufs_mmio_write')
    bells = [v for r,v in regs if r==0x58]
    expect = [] if case in quiet|{'p-readback'} else [0x34,0x90,0x54,0x50,0x60]
    if expect and case not in ('busy','bad-stream','nolink'):
        if cold:
            expect += [0x60,0x34]
            if case!='stuck-reset':
                expect += [0x50,0x20,0x34,0x90]
                if case not in ('startup-fail','unmapped'):
                    expect += [0x54,0x50,0x60,0x20]
        elif case!='unmapped':
            expect += [0x60,0x50,0x54,0x60,0x20]
    if case=='reset': expect.append(0x34)  # model external reset
    auto = case=='normal' or case in accepted or case=='ua-cap'
    if auto: expect.append(0x60)
    assert [r for r,v in regs if r!=0x58]==expect,case
    run = False
    addresses = set()
    enabled = False
    for r,v in regs:
        if r==0x60:
            assert v==int(not run)
            run = bool(v)
        elif r==0x34:
            assert v==int(not enabled)
            enabled = bool(v)
        elif r==0x50 and v:
            assert not run and v%4096==0 and v not in addresses
            addresses.add(v)
        elif r==0x54: assert not run and not v
        elif r==0x90: assert enabled and not run and v==0x16
        elif r==0x58: assert enabled and run and len(addresses)==2 and v in (1,2,4,8)
    actual,tags,media = decode(log,bells,case)
    plan = command_list(case)
    worker = re.findall(rb'Y2Q_UFS U7 worker=(-?\d+)',console)
    count = len(plan) if case in success else 68 if case in faults else 26 if case in damaged else early.get(case,len(actual))
    assert len(actual)==count and actual==plan[:count],(case,len(actual),count)
    if case in success:
        assert worker==[b'0']
        assert console.count(b'Attached SCSI disk')==4
        assert b'U7 job=qd1 rc=0 peak_slots=1' in console and b'U7 job=qd4 rc=0 peak_slots=4' in console
        assert b'U7 bad-bios=15 revalidation=ro' in console
        assert all(n==4096 for _,_,n in media[4:-2048])
        linear = [(media[4][0],i*131072,131072) for i in range(1024)]
        assert media[-2048:-1024]==linear and sorted(media[-1024:])==linear
        assert set(tags[-1024:])=={1,2,4,8} and set(tags[-2048:-1024])=={1}
        if auto:
            assert b'U7 idle_stop=1' in console and b'U7 offline_lus=4' in console
            assert f'U7 offline=-62 submitted={2193+(case=="ua-cap")} active=0'.encode() in console
        if case=='normal':
            sweeps = re.findall(rb'U7 sweep kind=(\d+) refused=255',console)
            assert len(sweeps)==127 and set(map(int,sweeps))==set(range(1,9))
    elif case in faults:
        errno = -110 if case=='timeout' else -67
        assert b'U7 offline_lus=4' in console and worker==[b'1536']
        assert f'U7 offline={errno} submitted=68 active=1'.encode() in console
        assert b'job=qd1' not in console
    elif case in late:
        # The failure comes while sd0 is probing: one disk offline, the
        # worker cancels the rest, and nothing further is submitted.
        assert b'U7 offline_lus=1' in console and worker==[b'-125']
        assert f'U7 offline={late[case]} submitted={late_n[case]} active=0'.encode() in console
    elif case in damaged:
        assert b'U7 reject' in console and b'U7 offline=-1' in console
        assert worker and worker!=[b'0']
    elif case in ('no-acm','p-readback'):
        assert not worker
    elif case=='no-ack':
        assert worker==[b'-110'] and console.count(b'Y7_NEXT')==1
    else:
        # The Unit descriptor already constrains capacity, before TUR or RC16.
        error = {'attr':-1,'purge':-1,'rpmb':-1,'identity':-116,'small':-34,
                 'busy':-16,'bad-stream':-16 if cold else -1,'unmapped':-14,
                 'startup-fail':-67,'stuck-reset':-5,'nolink':-67,'malformed':-71,
                 'unit-off':-34,'unit-bs':-34,'unit-short':-71}
        assert worker==[str(error[case]).encode()] and b'scsi host0:' not in console
    if case in ('absent','no-acm'):
        check_ssh(o,cold,case)
    return dict(trace_sha256=sha(o/'qemu.log'),issued=count,read10=len(media)-4,
                backend_writes=0,worker=int(worker[0]) if worker else None)


def decode(log,bells,case):
    actual,tags = [],[]
    for line in re.findall(r'^ufs_exec_.*',log,re.M):
        if line=='ufs_exec_nop_cmd UTRLDBR slot 0':
            actual.append(('nop',0))
            tags.append(1)
        elif m:=re.fullmatch(r'ufs_exec_query_cmd slot 0, opcode 0x([156])',line):
            actual.append(('q',int(m[1])))
            tags.append(1)
        else:
            m = re.fullmatch(r'ufs_exec_scsi_cmd slot ([0-3]), lun 0x([0-3]), opcode 0x(0|12|9e|28)',line)
            assert m,case
            actual.append((int(m[2]),int(m[3],16)))
            tags.append(1<<int(m[1]))
    assert Counter(tags)==Counter(bells)
    media = [(dev,int(pos),int(n)) for dev,pos,n in re.findall(
        r'blk_co_preadv blk (\S+) .*?offset (\d+) bytes (\d+)',log)]
    assert len(media)==log.count('blk_co_preadv')
    assert len(set(x[0] for x in media[:4]))==4
    assert [x[1:] for x in media[:4]]==[(0,512)]*4
    assert len(media)-4==actual.count((0,40))+sum(actual.count((lu,40)) for lu in range(1,4))
    return actual,tags,media
