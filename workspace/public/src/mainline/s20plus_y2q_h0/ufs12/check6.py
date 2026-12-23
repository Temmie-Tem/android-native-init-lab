"""Replay U6's two-phase PCI logs independently of the guest's counters."""
import re

negative = {
    'busy':(-16,0), 'nolink':(-67,0), 'bad-stream':(-1,0), 'unmapped':(-14,0),
    'query':(-1,0), 'purge':(-1,1), 'attr':(-1,1), 'timeout':(-110,1),
    'fallback':(-71,1), 'bad-ua':(-5,4), 'small':(-34,6), 'mismatch-cap':(-84,7),
    'wrong-direction':(-1,7), 'write':(-1,7), 'wrong-lba':(-1,7), 'wrong-lu':(-1,7),
    'extra-block':(-1,7), 'bad-prdt':(-1,7), 'wrong-tag':(-71,8), 'residual':(-71,8),
    'bad-crc':(-74,9), 'padding':(-116,9), 'mismatch-gpt':(-84,9), 'backup':(-116,17),
    'rpmb':(-1,21), 'short-desc':(-71,22), 'mismatch-desc':(-84,23),
    'cold-fail':(-67,47), 'cold-write':(-1,53),
}
quiet = {'no-ack','no-acm'}
focus = {'normal','absent','p-readback'} | set(negative) | quiet
primary = [1,2,3,0]
backup = [62458879,62458847,62458848]


def trace(d, sha, case, console, check_regs):
    o = d/('vm-'+case)
    log = (o/'qemu.log').read_text()
    active = case in negative or case in ('normal','absent')
    rc,count = negative.get(case,(0,61) if active else (-110 if case=='no-ack' else None,0))
    want = [] if rc is None else [str(rc).encode()]
    assert re.findall(rb'Y2Q_UFS U6 worker=(-?\d+)',console) == want,case
    assert not any(k in log for k in ('pwrite','ufs_err_','ufs_mcq_','ufs_exec_task')),case
    start = ['ufs_exec_nop_cmd UTRLDBR slot 0',
             'ufs_exec_query_cmd slot 0, opcode 0x6',
             'ufs_exec_query_cmd slot 0, opcode 0x5']
    desc = ['ufs_exec_query_cmd slot 0, opcode 0x1']*2
    read = ['ufs_exec_scsi_cmd slot 0, lun 0x0, opcode 0x28']*2

    def capacity(lu, ua=True):
        return [f'ufs_exec_scsi_cmd slot 0, lun 0x{lu}, opcode 0x{op}'
                for op in ['0']*(1+ua)+['9e']*2]

    warm = start+capacity(0)+read*7+desc*4
    for lu in range(1,4):
        warm += desc+capacity(lu)
    cold = start+capacity(0,False)+read*4
    assert len(warm)==47 and len(cold)==14
    plan = (warm+cold)[:count]
    assert re.findall(r'^ufs_exec_.*',log,re.M)==plan,case
    nreads = plan.count(read[0])
    reads = re.findall(r'blk_co_preadv .*?offset (\d+) bytes (\d+)',log)
    media = [(str(i*4096),'4096') for i in primary+backup+primary for _ in range(2)]
    assert reads==[('0','512')]*4+media[:nreads],case
    if active:
        assert log.index('ufs_mmio_read') > log.rindex('bytes 512 ')
    regs = re.findall(r'^ufs_mmio_write addr (\S+) data (\S+) size 4$',log,re.M)
    # Reuse the U5 alignment, unique-base, RUN, doorbell and LINK value checks.
    check_regs(regs)
    setup = ['0x34','0x90','0x54','0x50','0x60']
    expect = setup[:] if active else []
    if active and case not in ('busy','nolink','bad-stream','unmapped'):
        expect += ['0x60','0x50','0x54','0x60']+['0x58']*min(count,47)+['0x60','0x34']
        if count >= 47:
            expect += ['0x50']
            if case!='cold-fail':
                expect += ['0x20']+setup+['0x58']*(count-47)+['0x60','0x34']
    assert [reg for reg,_ in regs] == expect,case
    assert [int(v,16) for reg,v in regs if reg=='0x34']==[1,0,1,0][:expect.count('0x34')],case
    bases = [int(v,16) for reg,v in regs if reg=='0x50']
    assert all((v==0)==(i==2) for i,v in enumerate(bases)),case
    if case=='normal':
        sweep = re.findall(rb'U6 sweep kind=(\d) refused=255',console)
        assert len(sweep)==59 and set(sweep)==set(b'%d'%i for i in range(1,7))
        assert console.count(b' pair=ok')==7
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
