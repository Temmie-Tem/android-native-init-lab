"""Check the generated files and VM observations, entirely offline."""
from pathlib import Path
import json
import re
import subprocess as sp
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ramdisk as r
from loader.container import split_boot
from loader.package import BOOT, ROLLBACK, READER, audit, read_bound

d, c, inputs = r.d, r.c, r.station
pack = d/'packaged'
pair = json.loads((pack/'pair.json').read_text())
assert __debug__ and pair['device_commands'] == 0 and pair['offline_reader_sha256'] == READER
assert pair['target'] == 'SM-G986N/y2q/G986NKSS8IYC2'
assert pair['kind'] == 'HOST_ONLY_S20PLUS_Y2Q_STAGE_AP_PAIR'
assert r.sha(inputs/'lz4') == '4be960d6f6b0d7ef69e01a9e1a056591c17b8687e9851db128018b2ac5f01da0'
read_bound(inputs/'rollback.tar.md5',ROLLBACK)
original = read_bound(inputs/'boot.img',BOOT)
boot = (pack/'boot.img').read_bytes()
for role, ap, image in [('candidate',pack/'AP.tar.md5',boot), ('rollback',inputs/'rollback.tar.md5',original)]:
    assert audit(ap,image,inputs/'lz4') == pair['archives'][role]
_, raw, rd, dt = split_boot(boot)
h = c/'handoff'
assert boot != original and dt == split_boot(original)[3]
assert raw == read_bound(h/'handoff.bin',pair['raw'])
assert rd == (c/'initrd.gz').read_bytes() == (h/'bound-initrd.gz').read_bytes()
assert raw.endswith((d/'obj-board/arch/arm64/boot/Image').read_bytes())
assert (d/'obj-board/.config').read_bytes() == (inputs/'reference.config').read_bytes()
assert r.sha(d/'obj-model/.config') == 'c7e7f6d6e4f109eb4fae6efa11f7f0bda91a774e9622f3f57f4f68038afb2abd'
assert (d/'stock/dtbo').read_bytes() == (inputs/'dtbo').read_bytes()
board = c/'board.dtb'
assert (h/'bound-board.dtb').read_bytes() == board.read_bytes()


def tree(f):
    return sp.check_output(['dtc','-q','-s','-I','dtb','-O','dts',f])


def get(*args):
    return sp.check_output(['fdtget',*args],text=True).split()


assert tree(board) == tree(inputs/'reference.dtb')
assert get('-ts',board,'/chosen','bootargs') == ['rdinit=/init','cpuidle.off=1']
ufs, = (node for node in get('-l',board,'/soc') if node.startswith('ufshc@'))
assert get('-ts',board,'/soc/'+ufs,'status') == ['disabled']
for cpu, limit in ((0,1804800),(4,2419200),(7,2841600)):
    table = '/opp-table-cpu'+str(cpu)
    rows = []
    for name in get('-l',board,table):
        node = table+'/'+name
        upper, low = map(int,get('-tu',board,node,'opp-hz'))
        if upper or low > limit * 1000 or 'turbo-mode' in get('-p',board,node):
            continue
        ddr,l3 = map(int,get('-tu',board,node,'opp-peak-kBps'))
        assert 0 < ddr <= 8368000 and 0 < l3 <= 51609600
        rows.append(low)
    assert max(rows) == limit * 1000
    print('CPU',cpu,'eligible DT ceilings',len(rows),'maximum kHz',max(rows)//1000)

config = (d/'obj-board/.config').read_text().splitlines()
for key in 'USB_CONFIGFS_ACM USB_CONFIGFS_NCM BRCMFMAC_PCIE IOMMU_DEFAULT_DMA_STRICT RD_ZSTD CPU_FREQ THERMAL INTERCONNECT_QCOM_OSM_L3 PM_OPP CGROUPS SECCOMP'.split():
    assert f'CONFIG_{key}=y' in config,key
for key in 'BLOCK MODULES USB_DUMMY_HCD DEVMEM IPV6 WATCHDOG ARM_QCOM_CPUFREQ_HW MMC SCSI_UFSHCD SCSI_UFS_QCOM PHY_QCOM_QMP_UFS'.split():
    assert f'CONFIG_{key}=y' not in config,key
rows = r.unpack(sp.check_output(['zstd','-dc'],input=rd))
assert rows['init'][0] == (c/'ramfs/init').read_bytes()
assert rows['etc/ssh/lab.pub'][0] == (d/'keys/client.pub').read_bytes()
assert rows['etc/station.conf'][1:] == rows['etc/ssh/host'][1:] == (0o100600,0,0,0)
assert rows['etc/ssh/host'][0] == (d/'keys/host.openssh').read_bytes()
assert (d/'keys/client').read_bytes() not in b''.join(row[0] for row in rows.values())
assert all('usr/bin/'+k in rows for k in 'memlat status klog panel heartbeat station stage lease'.split())
assert all(k not in rows for k in ('usr/bin/memrun','usr/bin/step'))
for data,*_ in rows.values():
    if data[:4] == b'\x7fELF':
        tmp = d/'tmp/audit.elf'
        tmp.write_bytes(data)
        deps = sp.check_output(['aarch64-linux-gnu-readelf','-d',tmp],text=True)
        tmp.unlink()
        for lib in re.findall(r'Shared library: \[([^]]+)\]',deps):
            assert any(name.endswith('/'+lib) for name in rows),lib
print('AP, rollback, six-tree loader inputs, canonical DT, config, ELF dependencies and RAM identity passed')
if sys.argv[2:] == ['static']:
    sys.exit(0)

cases = sum([json.loads((d/f'boards-{i}/cases.json').read_text()) for i in range(5)],[])
passed = {row['case'] for row in cases if row['unflatten_returned']}
assert len(cases) == len(set(row['case'] for row in cases))
assert all(f'mix-{i}-{slot:02}' in passed for i in range(6) for slot in range(64))
assert all((row['expected_abort'] is None) == row['unflatten_returned'] for row in cases)
assert any(row['case']=='wrong-initrd' and row['expected_abort']=='reject_initrd' for row in cases)
trees = list(d.glob('boards-*/*/output.dtb'))
assert {tree.parent.name for tree in trees} == passed
for f in trees:
    assert get('-ts',f,'/chosen','bootargs') == ['rdinit=/init','cpuidle.off=1']
times = dict.fromkeys('normal throttle glitch high-row bw-fail l3-fail live adc-old freeze crash bad-row stuck-freq p-entry-off sense soc-high cell-high adc-sid'.split(),552)
times.update({'init-hang':354,'no-udc':360,'steady':3552})
early = {'hot':('H',8,9),'missing':('L',20,21),'p-readback':('B',6,8),'p-changed':('B',10,12),
         'gauge':('T',575,579),'expire':('T',551,582),'adc-hot':('B',575,579)}
live = {'ssh','radio','wifi-fail'}
checks = {}
for case in sorted(set(times)|set(early)|live|{'lost-write'}):
    f = d/('vm-'+case)
    log = (f/'console.log').read_bytes()
    assert not any(v in log for v in (b'H0_ERROR',b'Kernel panic',b'BUG:',b'WARNING:',b'Oops:')),case
    assert log.index(b'Y2Q guardian armed cpu=0') < log.index(b'Y2Q_BASE thermal start')
    if case in ('normal','crash','freeze','radio','ssh','wifi-fail','glitch'):
        prefix = b'S20PLUS_Y2Q_MAINLINE_V1 id='+pair['nonce'].encode()+b' pid=1 timer=1 '
        assert b'H0_ACM_END' in log and prefix in log,case
        assert log.index(b'Y2Q_OFF result=off_verified') < log.index(b'resident-ssh.service')
    if case in ('ssh','wifi-fail'):
        out = (f/'ssh.out').read_bytes()
        assert out.startswith(b'1000\nsystemd\nprotected\n') and b'charging_enabled=0' in out
        assert (f/'http.out').read_bytes().endswith(b'resident-ok\n') and (f/'denied').exists()
        if case == 'ssh':
            assert b'cpu=0 KiB=65536' in out and out.count(b'verify=ok') == 15
        # Both before and after the panel command suite, or once for failed WLAN.
        reports = out.split(b'policy0 kHz=')
        assert len(reports) == (3 if case == 'ssh' else 2)
        for report in reports[:-1]:
            sensors = re.findall(rb'^y2q-tsens0-(\d+) mC=\d+',report,re.M)
            assert sorted(map(int,sensors)) == list(range(1,15))
    if case in ('soc-high','cell-high','steady','gauge'):
        assert log.count(b'Y2Q_SIM mode=14 post=1') == 1
        assert b'Y2Q_OFF result=off_verified' in log
        assert b'status=0080 soc256=' in log
    if case in ('soc-high','cell-high'):
        why = b'soc' if case == 'soc-high' else b'voltage'
        assert b'extension='+why in log and b'power_block='+why in log
        assert b'admitted=1' not in log and b'confirmed=1 admitted=0 adc_valid=1' in log
        assert (b'soc256=25626' if case == 'soc-high' else b'uv=4350000') in log
    if case in ('steady','expire','gauge'):
        assert b'Y2Q extended to 3552' in log and b'status=0080 soc256=25603' in log
    if case == 'steady':
        assert b'H0_SKIPPED_ONE_PULSE' in log and b'Y2Q_SIM missed telemetry once' in log
        assert b'input_uA=unknown power_block=none' in log
    if case == 'adc-sid':
        assert b'Y2Q battery sid4-id' in log and b'admitted=1' not in log
    if case == 'high-row':
        assert b'level=0 cap=1920000' in log and b'request kBps=8367636/9599713/51609600' in log
        assert b'kBps=1804000/' in log.split(b'request kBps=8367636/')[-1]
    if case == 'glitch':
        assert b'invalid=0000' in log.split(b'invalid=0200')[1] and b'confirmed hot' not in log
    if case == 'radio':
        assert all(x in log for x in (b'VM_JOIN_ENTERED',b'VM_BSS',b'VM_SUPPLICANT',b'Y2Q station attach=0',b'Y2Q scan_end=1'))
    if case == 'normal':
        assert b'mismatch=0 released_pages=512' in log and b'Y2Q_BW ready' in log
    if case == 'throttle':
        assert b'level=5 cap=300000' in log and b'level=0 cap=1804800' in log
    for name, token in {'crash':b'Caught <SEGV>', 'freeze':b'VM_STOPPED systemd','init-hang':b'VM_STOPPED init',
                        'p-readback':b'result=unverified','p-changed':b'result=off_verified','p-entry-off':b'already_off',
                        'bw-fail':b'Y2Q_BW disabled','l3-fail':b'Y2Q_BW disabled','stuck-freq':b'cpufreq blocked',
                        'bad-row':b'cpufreq result=-','adc-old':b'extension=battery-temperature',
                        'wifi-fail':b'VM_STATES=active active active failed active'}.items():
        if name == case:
            assert token in log,case
    item = dict(log_sha256=r.sha(f/'console.log'))
    if case not in live:
        assert log.count(b'Y2Q_MODEL write') == 1,case
        if case == 'lost-write':
            assert b'physical recovery required' in log and b'Restarting system' not in log
        else:
            assert log.count(b'Restarting system') == 1,case
            stamp, reason, due = re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=(.) due=(\d+)',log)[0]
            t = float(stamp)
            item.update(seconds=t,reason=reason.decode(),due=int(due))
            if case in times:
                assert reason == b'T' and int(due)==times[case] and 0 <= t-int(due)<.2,(case,t)
            else:
                code,lo,hi = early[case]
                assert reason.decode()==code and lo<=t<hi,(case,t)
    checks[case] = item
result = dict(guests=checks, loader=len(cases), unflatten=len(passed),
              payload={f:r.sha(pack/f) for f in ('AP.tar.md5','boot.img','pair.json')})
(d/'checks.json').write_text(json.dumps(result,indent=2)+'\n')
print('PASS',len(checks),'guests',len(cases),'loader cases',len(passed),'unflatten')
