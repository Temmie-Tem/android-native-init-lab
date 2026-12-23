"""Replay U6's two-phase PCI logs independently of the guest's counters."""
import re

plain = {
    'busy':(-16,0), 'nolink':(-67,0), 'bad-stream':(-1,0), 'unmapped':(-14,0),
    'query':(-1,0), 'purge':(-1,1), 'attr':(-1,1), 'timeout':(-110,1),
    'fallback':(-71,1), 'small':(-34,6), 'mismatch-cap':(-84,7),
    'wrong-direction':(-1,7), 'write':(-1,7), 'wrong-lba':(-1,7), 'wrong-lu':(-1,7),
    'extra-block':(-1,7), 'bad-prdt':(-1,7), 'wrong-tag':(-71,8), 'residual':(-71,8),
    'bad-crc':(-74,9), 'padding':(-116,9), 'mismatch-gpt':(-84,9), 'backup':(-116,17),
    'rpmb':(-1,21),
    'cold-fail':(-67,47), 'cold-write':(-1,53),
}
quiet = {'no-ack','no-acm'}
# Reply handling. Accepted replies and skipped items keep the run going, so
# the cold phase starts. Refused replies end it at the doorbell shown.
accepted = {'sense-none','recovered','hpb-note','event-alert','devinfo-bits',
            'desc-sense','slow','ua-cap','ua-read','real','depth-zero'}
# Descriptive descriptor failures skip one item and never stop the cold start.
desc_skips = {'short-desc':['device','geometry','health','desc-unit0','desc-unit1','desc-unit2','desc-unit3'],
              'mismatch-desc':['device','geometry','health','desc-unit0','desc-unit1','desc-unit2','desc-unit3'],
              'desc-refused':['health'], 'unit-short':['desc-unit2']}
skipped = {'bad-ua','ua-exhaust','medium','medium-cc','status-busy','deferred'} | set(desc_skips)
# Identity (unit block size or count) is the only thing a descriptor may refuse.
refused = {'malformed':-71,'trunc-sense':-71,'cc-nosense':-71,'hpb-bad':-71,
           'late':-110,'recov-bad-data':-84,'unit-off':-34,'unit-bs':-34}
variants = accepted | skipped | set(refused)
negative = {**plain, **dict.fromkeys(variants,None)}
focus = {'normal','absent','p-readback'} | set(negative) | quiet
primary = [1,2,3,0]
backup = [62458879,62458847,62458848]


def plan_for(case):
    """(warm ops, cold ops, final rc, skipped items) as (text, lba) pairs."""
    def op(kind, lu=0, lba=None):
        return (f'ufs_exec_scsi_cmd slot 0, lun 0x{lu}, opcode 0x{kind}', lba)
    def reads(lbas):
        return [op('28',0,l) for l in lbas for _ in range(2)]
    def capacity(lu, ua=True):
        return [op('0',lu)]*(1+ua)+[op('9e',lu)]*2
    start = [(t,None) for t in ('ufs_exec_nop_cmd UTRLDBR slot 0',
             'ufs_exec_query_cmd slot 0, opcode 0x6','ufs_exec_query_cmd slot 0, opcode 0x5')]
    desc = [('ufs_exec_query_cmd slot 0, opcode 0x1',None)]*2
    wp = reads(primary)
    warm = start+capacity(0)+wp+reads(backup)+desc*4
    for lu in range(1,4):
        warm += desc+capacity(lu)
    cold = start+capacity(0,False)+reads(primary)
    rc, skip = 0, 0
    first = warm.index(wp[0])
    if case == 'ua-cap':
        i = warm.index(op('9e',0)); warm.insert(i,warm[i])
    elif case == 'ua-read':
        warm.insert(first,warm[first])
    elif case == 'ua-exhaust':
        warm[first:first+8] = [wp[0]]*3
        skip = 1
    elif case in ('medium','medium-cc','status-busy','deferred'):
        warm[first:first+8] = [wp[0]]
        skip = 1
    elif case == 'bad-ua':
        # The model corrupts every reset attention: each LU's capacity item
        # ends after its first TUR, and the next item still runs.
        for lu in range(4):
            i = warm.index(op('0',lu)); warm[i:i+4] = [warm[i]]
        skip = 4
    elif case in desc_skips:
        # Each skipped item reads once (a refused query or a body that is not
        # the descriptor), or twice and differs (mismatch-desc).
        one = case != 'mismatch-desc'
        names = desc_skips[case]
        d1 = desc[:1]
        warm = start+capacity(0)+wp+reads(backup)
        for n in ('device','geometry','health','desc-unit0'):
            warm += d1 if (one and n in names) else desc
        for lu in range(1,4):
            warm += (d1 if (one and f'desc-unit{lu}' in names) else desc)+capacity(lu)
        skip = len(names)
    elif case == 'unit-off':
        warm = start+capacity(0)+wp+reads(backup)+desc*4+desc+capacity(1)+desc+capacity(2)+desc[:1]
        cold = []
    elif case == 'unit-bs':
        warm = start+capacity(0)+wp+reads(backup)+desc*4+desc[:1]
        cold = []
    elif case in ('malformed','trunc-sense','cc-nosense','late'):
        warm, cold = warm[:first+1], []
    elif case == 'hpb-bad':
        warm, cold = warm[:first+3], []
    elif case == 'recov-bad-data':
        warm, cold = warm[:first+2], []
        rc = refused[case]
    if case in refused:
        rc = refused[case]
    return warm, cold, rc, skip


def trace(d, sha, case, console, check_regs):
    o = d/('vm-'+case)
    log = (o/'qemu.log').read_text()
    active = case in plain or case in variants or case in ('normal','absent')
    rc,count = plain.get(case,(0,61) if active else (-110 if case=='no-ack' else None,0))
    skipped_items = 0
    if case in variants:
        warm, cold, rc, skipped_items = plan_for(case)
        plan = [t for t,_ in warm+cold]
        lbas = [l for _,l in warm+cold if l is not None]
        count = len(warm) if not cold else 0
        warm_n, cold_n = len(warm), len(cold)
    else:
        warm, cold, _, _ = plan_for('normal')
        plan = [t for t,_ in warm+cold][:count]
        lbas = [l for _,l in warm+cold if l is not None][:sum(t.endswith('opcode 0x28') for t in plan)]
        warm_n, cold_n = min(count,47), max(count-47,0)
    want = [] if rc is None else [str(rc).encode()]
    assert re.findall(rb'Y2Q_UFS U6 worker=(-?\d+)',console) == want,case
    assert not any(k in log for k in ('pwrite','ufs_err_','ufs_mcq_','ufs_exec_task')),case
    assert re.findall(r'^ufs_exec_.*',log,re.M)==plan,case
    nreads = sum(t.endswith('opcode 0x28') for t in plan)
    reads = re.findall(r'blk_co_preadv .*?offset (\d+) bytes (\d+)',log)
    assert reads==[('0','512')]*4+[(str(i*4096),'4096') for i in lbas],case
    if active:
        assert log.index('ufs_mmio_read') > log.rindex('bytes 512 ')
    regs = re.findall(r'^ufs_mmio_write addr (\S+) data (\S+) size 4$',log,re.M)
    # Reuse the U5 alignment, unique-base, RUN, doorbell and LINK value checks.
    check_regs(regs)
    setup = ['0x34','0x90','0x54','0x50','0x60']
    expect = setup[:] if active else []
    if active and case not in ('busy','nolink','bad-stream','unmapped'):
        expect += ['0x60','0x50','0x54','0x60']+['0x58']*warm_n+['0x60','0x34']
        cold_started = (case in variants and cold_n) or (case not in variants and count >= 47)
        if cold_started:
            expect += ['0x50']
            if case!='cold-fail':
                expect += ['0x20']+setup+['0x58']*cold_n+['0x60','0x34']
    assert [reg for reg,_ in regs] == expect,case
    assert [int(v,16) for reg,v in regs if reg=='0x34']==[1,0,1,0][:expect.count('0x34')],case
    bases = [int(v,16) for reg,v in regs if reg=='0x50']
    assert all((v==0)==(i==2) for i,v in enumerate(bases)),case
    stages = re.findall(rb'Y6_NEXT \d+ (\S+)',console)
    items = re.findall(rb'U6 item=(\S+) skipped rc=(-?\d+)',console)
    assert len(items)==skipped_items,(case,items)
    if case in skipped:
        # Only the item the device refused is skipped. The next stage still ran.
        first = b'capacity0' if case == 'bad-ua' else b'gpt-primary'
        if case in desc_skips:
            assert [i for i,_ in items]==[n.encode() for n in desc_skips[case]],(case,items)
            assert all(r==b'-5' for _,r in items),(case,items)
        else:
            assert items[0] == (first,b'-5'),(case,items)
        assert b'gpt-backup' in stages and b'unit3' in stages,(case,stages)
        # Cold startup still ran after the clean warm stop.
        assert b'cold-retire' in stages and stages[-1]==b'done',(case,stages)
    ua = stages.count(b'ua')
    # Each LU's first TUR gets the model's reset attention, except the one
    # whose reply the case corrupts. Only the warm run reaches them.
    if case in variants and not (case in refused):
        assert stages.count(b'tur-ua')==(0 if case=='bad-ua' else 4),(case,stages)
    if case=='normal':
        sweep = re.findall(rb'U6 sweep kind=(\d) refused=255',console)
        assert len(sweep)==59 and set(sweep)==set(b'%d'%i for i in range(1,7))
        assert console.count(b' pair=ok')==7
    model = lambda text: re.findall(rb'model reply=\d+ .*'+text,console)
    if case in variants:
        # The model lines show every field the parser extracted.
        want = {
            'sense-none': rb'code=70 key=00 asc=00 ascq=00 d9=00 ee=0 hpb=0 rc=0',
            'recovered': rb'code=f0 key=01 asc=17 ascq=01 d9=00 ee=0 hpb=0 rc=0',
            'hpb-note': rb'code=80 key=ff asc=ff ascq=ff d9=00 ee=0 hpb=1 rc=0',
            'event-alert': rb'key=01 asc=0b ascq=01 d9=01 ee=1 hpb=0 rc=0',
            'devinfo-bits': rb'd9=fe ee=0 hpb=0 rc=0',
            'desc-sense': rb'code=72 key=01 asc=5d ascq=00 d9=00 ee=0 hpb=0 rc=0',
            'ua-cap': rb'code=70 key=06 asc=29 ascq=00 d9=00 ee=0 hpb=0 rc=-11',
            'ua-read': rb'code=70 key=06 asc=2a ascq=01 d9=00 ee=0 hpb=0 rc=-11',
            'ua-exhaust': rb'key=06 asc=29 ascq=00 d9=00 ee=0 hpb=0 rc=-11',
            'bad-ua': rb'key=06 asc=28 ascq=00 d9=00 ee=0 hpb=0 rc=-5',
            'medium': rb'code=70 key=03 asc=11 ascq=00 d9=00 ee=0 hpb=0 rc=-5',
            'medium-cc': rb'key=03 asc=11 ascq=00 d9=00 ee=0 hpb=0 rc=-5',
            'status-busy': rb'status=08 n=0 code=ff key=ff asc=ff ascq=ff d9=00 ee=0 hpb=0 rc=-5',
            'deferred': rb'code=71 key=03 asc=11 ascq=00 d9=00 ee=0 hpb=0 rc=-5',
            'malformed': rb'code=70 .* rc=-71 .* raw=70',
            'trunc-sense': rb'code=70 .* rc=-71 .* raw=70',
            'cc-nosense': rb'status=02 n=0 code=ff .* rc=-71',
            'hpb-bad': rb'code=80 .* hpb=0 rc=-71 .* raw=801001',
            'recov-bad-data': rb'code=f0 key=01 asc=17 ascq=01 d9=00 ee=0 hpb=0 rc=0',
        }.get(case)
        if want:
            assert model(want),(case,want)
        if case == 'event-alert':
            # NOP, Query and command responses all carry the bit.
            assert all(model(rb'kind='+k+rb' .* d9=01 ee=1') for k in (b'0',b'3',b'5',b'6')),case
        if case == 'slow':
            assert max(int(x) for x in re.findall(rb'model reply=\d+ kind=6 .* us=(\d+)',console)) >= 300000
        if case in ('ua-cap','ua-read'):
            assert ua == 1,(case,stages)
        if case == 'ua-exhaust':
            assert ua == 2,(case,stages)
    if case in quiet:
        assert console.count(b'Y6_NEXT')==1
    if case in ('absent','no-acm'):
        ssh = (o/'ssh.out').read_text()
        transcript, = o.glob('u6-*.log')
        assert transcript.stat().st_mode & 0o777 == 0o600
        assert 'SSH ended rc=0' in transcript.read_text()
        lines = re.findall(r'^U6 (\d+) (\S+)$',ssh,re.M)
        assert [int(n) for n,_ in lines]==list(range(1,len(lines)+1)),case
        names = [s for _,s in lines]
        assert 'second-arm-refused' in ssh and 'SECOND_ARM_ACCEPTED' not in ssh
        if case=='absent':
            init = 'nop init-set init-poll '
            tur = 'tur tur-ua capacity '
            stages = ('armed platform streams inherited-hci warm-dma swap '+init+tur+
                      'gpt-primary gpt-backup device geometry health unit0 '+
                      ''.join(f'unit{i} '+tur for i in range(1,4))+
                      'warm-pa warm-stop cold-retire cold-dma '+init+
                      'tur capacity gpt-primary cold-stop done')
            assert names==stages.split(),names
            assert ssh.index('warm_stopped=1\nwarm_rc=0') < ssh.index('U6 33 cold-retire')
            assert 'sequence=0 issued=47 sha256_match=1' in ssh
            assert 'sequence=0 issued=61 sha256_match=1\nstopped=1\nread_rc=0\nworker=0' in ssh
            assert 'descriptors=7 pairs=ok' in ssh and 'U6_READ_RC=0' in ssh
            assert 'unconfirmed' not in ssh and 'Y6_NEXT 42 done' in ssh
        else:
            assert names==['armed'] and 'U6_READ_RC=5' in ssh and 'unconfirmed=armed' in ssh
            assert 'worker=' not in ssh and 'sequence=' not in ssh
    if case in quiet:
        assert console.count(b'Y6_NEXT')==1
    return dict(trace_sha256=sha(o/'qemu.log'),issued=count,read10=nreads,rc=rc,backend_writes=0)
