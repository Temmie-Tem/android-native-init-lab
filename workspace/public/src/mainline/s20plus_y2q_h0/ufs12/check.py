"""Offline evidence replay for the UFS RAM trials, including negative commands."""
from pathlib import Path
import json
import re
import sys
from render import base, c, d, here, r, trial

# Keep Debian1 archive, ELF, loader, guardian, return, USB peer and failure
# checks. WLAN software and credentials have been removed from these guests.
baseline = r.read(base/'check.py','bbfcde9c035456e09c6ee8587280d7539403275ec98b896347d1503b697d91d3').decode()
negative = {
    'busy':(-16,0), 'query':(-1,0), 'purge':(-1,1), 'attr':(-1,1), 'timeout':(-110,1),
    'bad-ua':(-5,4), 'short-sense':(-5,4), 'false-good':(-71,5),
    'wrong-direction':(-1,6), 'write':(-1,6), 'wrong-lba':(-1,6), 'wrong-lu':(-1,6),
    'extra-block':(-1,6), 'bad-prdt':(-1,6), 'small':(-34,6), 'wrong-tag':(-71,7),
    'residual':(-71,7), 'bad-crc':(-74,7), 'padding':(-116,7)
} if trial>=2 else {}
focus = {'normal','absent','p-readback','hot','lost-write','freeze','p-entry-off'} | set(negative)
valid = {'normal','absent','crash','freeze','p-entry-off','throttle','mismatch'}


if trial>=4:
    negative.update({'unmapped':(-14,0),'bad-stream':(-1,0),
                     'bad-ua':(0,10),'timeout':(-110,2),'fallback':(0,8),'nolink':(0,7)})
    focus={'normal','absent','fallback','nolink','timeout','busy','bad-stream',
           'unmapped','write','bad-crc','wrong-lba','padding','wrong-tag',
           'purge','bad-ua','p-readback'}
if trial>=5:
    # absent already uses the real host client. These two lose a receipt channel.
    focus|={'no-ack','no-acm'}
    quiet={'no-ack','no-acm'}
else:
    quiet=set()


if trial==6:
    import check6
    from check6 import negative, focus, quiet


if trial>=7:
    if trial==9:
        import check9 as check7
    elif trial==8:
        import check8 as check7
    else:
        import check7
    focus = check7.focus(d.name.endswith('c'))
    negative = focus - check7.success - {'p-readback'}


def warm_regs(case,regs,count):
    # The model supplies a running, nonzero firmware list. Every subsequent
    # list base must be fresh, aligned and written only while RUN is zero.
    setup=['0x34','0x90','0x54','0x50','0x60']
    replace=['0x60','0x50','0x54','0x60']
    stop=['0x60','0x34']
    cold=['0x20']+setup
    if case in ('busy','bad-stream','unmapped'):
        expected=setup
    elif case=='nolink':
        expected=setup+['0x60','0x50','0x34']+cold+['0x58']*count+stop
    elif case in ('timeout','fallback','bad-ua'):
        first=4 if case=='bad-ua' else 1
        expected=setup+replace+['0x58']*first+stop+['0x50']+cold+['0x58']*(count-first)+stop
    else:
        expected=setup+replace+['0x58']*count+stop
    check_regs(regs)
    return expected


def check_regs(regs):
    run=False
    bases=set()
    for reg,value in regs:
        val=int(value,16)
        if reg=='0x60':
            assert val==int(not run)
            run=bool(val)
        elif reg in ('0x50','0x54'):
            assert not run and (reg=='0x50' or val==0)
            if val:
                assert val%4096==0 and val not in bases
                bases.add(val)
        elif reg=='0x58':
            assert run and len(bases)>1 and val==1
        elif reg=='0x90':
            assert not run and val==0x16
        elif reg=='0x34':
            assert not run and val in (0,1)


def trace(case, console):
    if trial>=7:
        return check7.trace(d,r.sha,case,console)
    if trial==6:
        return check6.trace(d,r.sha,case,console,check_regs)
    result = re.findall(rb'Y2Q_UFS U(\d) worker=(-?\d+)',console)
    active = case in valid or case in negative
    rc, count = negative.get(case,(0,7 if active else 0))
    want = [(str(trial).encode(),str(rc).encode())] if active else []
    if case=='no-ack':
        # The first stage is never confirmed. The worker stops with ETIMEDOUT.
        want = [(b'5',b'-110')]
    assert result == want, (case,result)
    if trial == 1:
        if case=='absent':
            assert b'sample=0\nworker=0' in (d/'vm-absent/ssh.out').read_bytes()
        return {}
    o = d/('vm-'+case)
    log = (o/'qemu.log').read_text()
    assert 'pwrite' not in log and 'ufs_err_' not in log and 'ufs_mcq_' not in log
    assert 'ufs_exec_task' not in log
    plan = [
        'ufs_exec_nop_cmd UTRLDBR slot 0',
        'ufs_exec_query_cmd slot 0, opcode 0x6',
        'ufs_exec_query_cmd slot 0, opcode 0x5',
        *['ufs_exec_scsi_cmd slot 0, lun 0x0, opcode '+op for op in ['0x0','0x0','0x9e','0x28']]
    ]
    if trial>=4 and case in ('fallback','timeout'):
        plan=plan[:1]+plan
    if trial>=4 and case=='bad-ua':
        # The initial TUR consumes the fixture's reset attention.
        plan=plan[:4]+plan[:3]+plan[4:]
    assert re.findall(r'^ufs_exec_.*',log,re.M)==plan[:count],case
    nreads=sum(x.endswith('opcode 0x28') for x in plan[:count])
    assert nreads<=1
    regs = re.findall(r'^ufs_mmio_write addr (\S+) data (\S+) size 4$',log,re.M)
    expect = []
    if trial>=4 and active:
        expect=warm_regs(case,regs,count)
    elif active:
        expect = ['0x34','0x90']
        if case!='busy':
            expect += ['0x54','0x50','0x60']+['0x58']*count+['0x60','0x34']
            assert regs[-2:]==[('0x60','0x0'),('0x34','0x0')]
    assert [reg for reg,_ in regs]==expect,case
    assert all(v=='0x1' for reg,v in regs if reg=='0x58')
    reads = re.findall(r'blk_co_preadv .*?offset (\d+) bytes (\d+)',log)
    assert reads == [('0','512')]+[('4096','4096')]*nreads,case
    if active:
        assert log.index('blk_co_preadv') < log.index('ufs_mmio_read')
    if nreads:
        assert log.index('opcode 0x28') < log.rindex('blk_co_preadv')
    if case=='absent':
        ssh = (o/'ssh.out').read_text()
        warm='warm_rc=0\n' if trial>=4 else ''
        assert 'sequence=0 issued=7 sha256_match=1\nstopped=1\n'+warm+'worker=0' in ssh
    if trial==5 and case in ('absent','no-acm'):
        ssh = (o/'ssh.out').read_text()
        stages = re.findall(r'^U5 (\d+) (\S+)$',ssh,re.M)
        assert [int(n) for n,_ in stages]==list(range(1,len(stages)+1)),case
        names = [n for _,n in stages]
        if case=='absent':
            assert names==['armed','platform','streams','inherited-hci','warm-dma','swap','nop','init-set',
                           'init-poll','tur','tur-ua','capacity','read10','stop','done'],names
            assert 'U5_READ_RC=0\nsecond-arm-refused\n' in ssh and 'unconfirmed' not in ssh
        else:
            # No ACM receipt: stop at the first stage, no worker, no HCI command, second arm refused.
            assert names==['armed'] and 'U5_READ_RC=5\nsecond-arm-refused\n' in ssh and 'unconfirmed=armed' in ssh
            assert 'worker=' not in ssh and 'sequence=' not in ssh
    if trial==5 and case=='no-ack':
        # The only stage line was never confirmed, so nothing after it ran.
        assert (o/'console.log').read_text().count('Y5_NEXT')==1
    return dict(trace_sha256=r.sha(o/'qemu.log'),issued=count,read10=nreads,rc=rc,backend_writes=0)


def run():
    # Retained checks, with four deployed services and no radio.
    text = baseline.replace("rows['etc/station.conf'][1:]==","'etc/station.conf' not in rows and ")
    text = text.replace("b'VM_STATION_TOOLS' in log", "b'VM_STATION_TOOLS' not in log")
    text = text.replace("live={'absent','unit','wifi-fail','lan','radio'}", "live={'absent'}"+("|{'no-acm'}" if trial>=5 else '')+"\ntimes.update(dict.fromkeys(set(negative)|quiet"+("|(check7.success-{'normal','absent'})" if trial>=7 else '')+",552))")
    text = text.replace("b'VM_STATES=active active active active active'", "b'VM_STATES=active active active inactive active'")
    text = text.replace("if case=='absent': assert b'station=unavailable' in outdata",
                        "if case=='absent': assert b'U'+str(trial).encode()+b' uptime=' in outdata")
    text = text.replace("for key in 'BLOCK MODULES USB_DUMMY_HCD DEVMEM IPV6 WATCHDOG ARM_QCOM_CPUFREQ_HW MMC SCSI_UFSHCD'.split():",
        """for key in 'BLOCK SCSI SCSI_UFSHCD SCSI_UFSHCD_PLATFORM SCSI_UFS_QCOM PHY_QCOM_QMP_UFS'.split():
    assert (f'CONFIG_{key}=y' in board)==(trial>=2)
for key in 'MODULES USB_DUMMY_HCD DEVMEM IPV6 WATCHDOG ARM_QCOM_CPUFREQ_HW MMC CHR_DEV_SG BLK_DEV_BSG SCSI_UFS_BSG SCSI_UFS_CRYPTO BLK_DEV_SD RPMB SCSI_UFSHCD_PCI USB_STORAGE SCSI_SCAN_ASYNC'.split():""")
    if trial>=7:
        text = text.replace("SCSI_UFS_CRYPTO BLK_DEV_SD RPMB","SCSI_UFS_CRYPTO DEBUG_FS RPMB")
        text = text.replace("BLOCK SCSI SCSI_UFSHCD SCSI_UFSHCD_PLATFORM", "BLOCK BLK_DEV_SD EFI_PARTITION SCSI SCSI_UFSHCD SCSI_UFSHCD_PLATFORM")
        assert (d/f'u{trial}-client.py').is_file() and (d/'connect.sh').is_file()
        text = text.replace("for name,(data,mode,*_) in rows.items():", f'''
assert rows['usr/bin/u{trial}-observe']==((d/'tmp/u{trial}-observe').read_bytes(),0o100700,0,0,0)
assert (d/'tmp/u{trial}-test').read_bytes() not in b''.join(row[0] for row in rows.values())
assert b'arm{trial}' in rows['usr/bin/u{trial}-read'][0] and 'usr/bin/u6-read' not in rows
assert 'CONFIG_MSDOS_PARTITION=y' not in (d/'obj-board/.config').read_text()
assert 'CONFIG_SCSI_UFS_FAULT_INJECTION=y' not in (d/'obj-board/.config').read_text()
assert 'CONFIG_BLK_DEV_SD=y' in (d/'obj-model/.config').read_text()
for name,(data,mode,*_) in rows.items():''')
    # These guests boot earlier without the station files. Check the
    # actual fault-to-stop delay and keep the absolute upper deadline.
    text = text.replace("assert cause.decode()==code and lo<=t<hi", """if code=='B':
                reason = b'unverified' if case=='p-readback' else b'changed'
                stamp, = re.findall(rb'\\[\\s*([\\d.]+)\\] Y2Q_OFF danger reason='+reason,log)
                assert log.index(b'Y2Q_OFF inherited') < log.index(b'Y2Q_OFF danger') < log.index(b'Y2Q return cause=B')
                assert cause==b'B' and 0<=t-float(stamp)<.2 and t<hi
            else:
                assert cause.decode()==code and lo<=t<hi""")
    text = text.replace("checks[case]=item","item.update(trace(case,log))\n    checks[case]=item")
    text = text.replace('in r.here.iterdir()', 'in here.iterdir()')
    if sys.argv[4:] == ['guests']:
        # Diagnostic during an in-progress loader sweep. Never publish checks.json.
        text = text[:text.index('cases=sum(')] + text[text.index('times={'):text.index('result=dict(files=')]
        text += '\nprint("guest replay",len(checks))\n'
    elif sys.argv[4:]:
        raise ValueError('expected no additional arguments')
    else:
        text = text.replace("result=dict(files=", """assert len(cases)==len({row['case'] for row in cases})==(45 if trial>=3 else 417)
assert len(covers)==(22 if trial>=3 else 394)
assert len(checks)==(len(focus) if trial>=3 else 21+len(negative))
assert all(not name.startswith('usr/lib/firmware') for name in rows)
result=dict(files=""")
    if trial>=3:
        text = text.replace('for j in range(64)', 'for j in (0,63)')
        text = text.replace('for case in sorted(set(times)|set(early)|failed|live):',
                            'for case in sorted(focus):')
        text = text.replace('checks={}', '''
assert rows['usr/bin/klog']==((here/'klog').read_bytes(),0o100755,0,0,0)
assert f'Y2Q_UFS U{trial} worker=0'.encode() in (d/'vm-absent/ssh.out').read_bytes()
checks={}''')
    exec(compile(text,str(base/'check.py'),'exec'),globals())


if __name__=='__main__':
    run()
