"""Check private evidence and emit only redacted outcomes and hashes."""
from pathlib import Path
import hashlib
import json
import re
import subprocess as sp
import ramdisk as r
from build_uniloader_android import split_boot

d,c = r.d,r.c
files = ('packaged/AP.tar.md5','packaged/boot.img','packaged/pair.json',
         'candidate/initrd.gz','candidate/ramfs/init','candidate/board.dtb','candidate/handoff/handoff.bin',
         'obj-board/.config','obj-model/.config','obj-model/arch/arm64/boot/Image','obj-board/arch/arm64/boot/Image')
sha = {f:r.sha(d/f) for f in files}
pair = json.loads((d/'packaged/pair.json').read_text())
assert pair['offline_reader_sha256']==r.sha(r.y/'usb-route-receipt/reader.py')
assert pair['archives']['candidate']['ap']['sha256']==sha[files[0]]
assert pair['archives']['candidate']['decoded_boot']['sha256']==sha[files[1]]
assert pair['raw']==sha[files[6]]
station = json.loads((r.station/'packaged/pair.json').read_text())
for member in ('ap','only_member','decoded_boot'):
    for field in ('size','sha256'):
        assert pair['archives']['rollback'][member][field]==station['archives']['rollback'][member][field]
boot = (d/'packaged/boot.img').read_bytes()
_,kernel,rd,dt = split_boot(boot)
assert len(boot)==64<<20 and rd==(c/'initrd.gz').read_bytes()
assert kernel==(c/'handoff/handoff.bin').read_bytes() and kernel.count(rd)==1
assert kernel.endswith((d/files[-1]).read_bytes())
assert dt==split_boot((r.station/'packaged/boot.img').read_bytes())[3]
rows=r.unpack(sp.check_output(['zstd','-dc',c/'initrd.gz']))
assert rows['.'][1]==0o40755 and rows['init'][0]==(c/'ramfs/init').read_bytes()
assert rows['etc/ssh/host'][0]==(d/'keys/host.openssh').read_bytes()
assert rows['etc/ssh/lab.pub'][0]==(d/'keys/client.pub').read_bytes()
assert rows['etc/station.conf'][1:]==rows['etc/ssh/host'][1:]==(0o100600,0,0,0)
assert rows['etc/hostname'][0]==b's20-resident\n'
assert not {'lab-host','action','channels','bin/dropbear'} & set(rows)
assert (d/'keys/client').read_bytes() not in b''.join(row[0] for row in rows.values())
for name,(data,mode,*_) in rows.items():
    if data[:4]==b'\x7fELF':
        elf=d/'tmp/elf'
        elf.write_bytes(data)
        for soname in r.root.needed(elf):
            assert any(key.endswith('/'+soname) for key in rows), (name,soname)
        elf.unlink()
ref = r.armed.parent/'ram30/kernel-build/.config'
r.read(ref,'8285e6b9f9d207220aa2ca459b2db5eaa30adbb0572bcdd62d003a452b3e9934')
board=(d/'obj-board/.config').read_text().splitlines()
for key in 'CGROUPS MEMCG CGROUP_PIDS TMPFS_XATTR TMPFS_POSIX_ACL SECCOMP BPF_SYSCALL NET_NS PID_NS UTS_NS IPC_NS INOTIFY_USER FANOTIFY AUTOFS_FS'.split():
    assert f'CONFIG_{key}=y' in board and f'CONFIG_{key}=y' in ref.read_text().splitlines()
for key in 'USB_CONFIGFS_ACM USB_CONFIGFS_NCM BRCMFMAC_PCIE IOMMU_DEFAULT_DMA_STRICT RD_ZSTD CPU_FREQ THERMAL INTERCONNECT_QCOM_OSM_L3 ARM64_ERRATUM_1508412'.split():
    assert f'CONFIG_{key}=y' in board
for key in 'BLOCK MODULES USB_DUMMY_HCD DEVMEM IPV6 WATCHDOG ARM_QCOM_CPUFREQ_HW MMC SCSI_UFSHCD'.split():
    assert f'CONFIG_{key}=y' not in board
cases=sum([json.loads((d/f'boards-{n}/cases.json').read_text()) for n in range(5)],[])
covers={item['case'] for item in cases if item['unflatten_returned']}
assert all(f'mix-{i}-{j:02}' in covers for i in range(6) for j in range(64))
assert all((item['expected_abort'] is not None) != item['unflatten_returned'] for item in cases)
assert any(x['case']=='wrong-initrd' and x['expected_abort']=='reject_initrd' for x in cases)

times={'normal':552,'crash':552,'freeze':552,'init-hang':354,'no-udc':360,
       'no-enumeration':474,'stuck':354,'wet':546,'throttle':552,'mismatch':552,'p-entry-off':552}
early={'hot':('H',8,9),'missing':('L',20,21),'never':('N',20,21),
       'p-readback':('B',6,8),'p-changed':('B',10,12)}
failed={'no-pon','write-fail','lost-write','hot-lost'}
live={'absent','unit','wifi-fail','lan','radio'}
checks={}
for case in sorted(set(times)|set(early)|failed|live):
    out=d/('vm-'+case)
    log=(out/'console.log').read_bytes()
    assert not any(x in log for x in (b'H0_ERROR',b'Kernel panic',b'BUG:',b'WARNING:',b'Oops:')),case
    assert log.index(b'Y2Q guardian armed') < log.index(b'Y2Q_BASE thermal start')
    if case in ('normal','absent','crash','freeze','hot-lost','lan','wifi-fail','unit','radio'):
        prefix=b'S20PLUS_Y2Q_MAINLINE_V1 id='+pair['nonce'].encode()+b' pid=1 timer=1 '
        assert b'H0_ACM_END' in log and log.count(prefix)>=1,case
        assert b'VM_SYSTEMD' in log and b'VM_CGROUP2' in log and b'VM_HOSTNAME' in log,case
        assert b'VM_STATION_TOOLS' in log and b'VM_DISKLESS' in log
        assert log.index(b'Y2Q_OFF result=off_verified')<log.index(b'resident-ssh.service')
    if case in ('normal','absent','crash','freeze','lan','hot-lost'):
        assert b'VM_SYSTEM=running' in log and b'VM_STATES=active active active active active' in log,case
    if case in live-{'radio'}:
        outdata=(out/'ssh.out').read_bytes()
        assert outdata.startswith(b'1000\nsystemd\nprotected\n') and b'charging_enabled=0' in outdata
        assert b'gauge_read=1' in outdata and b'cooling_level=' in outdata and b'bw_paths=1' in outdata
        assert outdata.count(b'y2q-tsens0-')==14 and b'policy0 kHz=' in outdata
        if case!='unit':
            assert (out/'http.out').read_bytes().endswith(b'resident-ok\n') and (out/'denied').exists()
    if case=='absent': assert b'station=unavailable' in outdata
    if case=='lan': assert b'VM_LAN_READY' in log
    if case=='wifi-fail': assert b'VM_STATES=active active active failed active' in log
    if case=='unit': assert b'VM_STATES=inactive active failed active active' in log
    if case=='radio':
        for token in (b'VM_JOIN_ENTERED',b'VM_BSS',b'VM_SUPPLICANT',b'Y2Q station attach=0',b'Y2Q scan_end=1'):
            assert token in log
    if case=='crash': assert b'Caught <SEGV>' in log and b'Freezing execution' in log
    if case=='freeze': assert b'VM_STOPPED systemd' in log
    if case=='init-hang': assert b'VM_STOPPED init' in log and b'resident.target' not in log
    if case=='throttle':
        assert b'level=5 cap=300000' in log and b'level=0 cap=1804800' in log
    if case=='mismatch': assert b'mismatch=1 released_pages=0' in log
    if case=='normal':
        assert b'mismatch=0 released_pages=512' in log and b'Y2Q_BW ready' in log
        assert b'Y2Q_BASE thermal zones=14' in log and b'Y2Q_BASE cpufreq result=0' in log
    if case=='p-entry-off': assert b'result=already_off' in log
    if case=='hot-lost': assert b'Y2Q PID1 parked' in log and b'confirmed hot' in log
    item={'log_sha256':r.sha(out/'console.log')}
    if case not in live:
        assert log.count(b'Y2Q_MODEL write')==int(case!='no-pon'),case
        assert log.count(b'Restarting system')==int(case not in failed),case
        ts,cause,due = re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=(.) due=(\d+)',log)[0]
        t=float(ts)
        item.update(time=t,cause=cause.decode())
        if case in failed:
            assert b'physical recovery required' in log
        elif case in times:
            assert cause==b'T' and int(due)==times[case] and 0<=t-times[case]<.2,(case,t)
        else:
            code,lo,hi=early[case]
            assert cause.decode()==code and lo<=t<hi
    checks[case]=item

result=dict(files=sha,guests=checks,loader=len(cases),unflatten=len(covers),
            source={p.name:r.sha(p) for p in r.here.iterdir() if p.is_file()})
(d/'checks.json').write_text(json.dumps(result,indent=2)+'\n')
print('PASS',len(checks),'guest cases',len(cases),'loader cases',len(covers),'unflatten')
