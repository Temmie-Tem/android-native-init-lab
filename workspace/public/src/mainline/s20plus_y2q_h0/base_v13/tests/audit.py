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
from config import HASH, IMAGE, pins, DURATIONS, RETURN_MARGIN
for target in pins:
    assert r.sha(d/('obj-'+target)/'.config')==pins[target]
    assert r.sha(d/('obj-'+target)/IMAGE)==HASH[target]
cap=int((d/'duration').read_text())
assert cap in DURATIONS.values() and int((d/'return_seconds').read_text())==cap+RETURN_MARGIN
assert (d/'stock/dtbo').read_bytes() == (inputs/'dtbo').read_bytes()
board = c/'board.dtb'
assert (h/'bound-board.dtb').read_bytes() == board.read_bytes()


def tree(f):
    return sp.check_output(['dtc','-q','-s','-I','dtb','-O','dts',f])


def get(*args):
    return sp.check_output(['fdtget',*args],text=True).split()


if cap>552:
    assert get('-tu',board,'/','samsung,server-seconds')==[str(cap)]
    assert re.sub(rb'\s+samsung,server-seconds = <[^>]*>;',b'',tree(board)) == tree(inputs/'reference.dtb')
else:
    assert tree(board)==tree(inputs/'reference.dtb')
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
for key in 'USER_NS HIGH_RES_TIMERS NO_HZ_IDLE VETH CFS_BANDWIDTH NF_TABLES NFT_NAT NFT_MASQ USB_CONFIGFS_ACM USB_CONFIGFS_NCM BRCMFMAC_PCIE IOMMU_DEFAULT_DMA_STRICT RD_ZSTD CPU_FREQ THERMAL INTERCONNECT_QCOM_OSM_L3 PM_OPP CGROUPS SECCOMP'.split():
    assert f'CONFIG_{key}=y' in config,key
for key in 'BLOCK MODULES USB_DUMMY_HCD DEVMEM IPV6 WATCHDOG ARM_QCOM_CPUFREQ_HW MMC SCSI_UFSHCD SCSI_UFS_QCOM PHY_QCOM_QMP_UFS'.split():
    assert f'CONFIG_{key}=y' not in config,key
rows = dict(r.read(sp.check_output(['zstd','-dc'],input=rd)))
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
src=r.here
assert rows['keeper'][0]==(d/'keeper').read_bytes()
assert rows['seed/probe'][0]==(d/'probe').read_bytes()
assert rows['etc/inner-sshd.conf'][0]==(src/'guest/sshd_config').read_bytes()
assert rows['seed/etc/ssh/host'][0]==(d/'keys/ct-host').read_bytes()
assert rows['etc/test-known'][0]==(d/'keys/ct-known').read_bytes()
assert rows['seed/banner.py'][0]==(src/'shared/banner.py').read_bytes()
assert rows['seed/etc/ssl/certs/ca-certificates.crt'][0].count(b'BEGIN CERTIFICATE')==150
assert b'PRIVATE_NETS' not in rows['usr/bin/net'][0]
assert rows['usr/bin/net'][0].count(b'ip daddr {')==2
assert all((d/'keys'/name).read_bytes() not in b''.join(v[0] for v in rows.values())
           for name in ('ct-operator','client'))
assert (d/'keys/ct-operator.pub').read_bytes().strip() in rows['seed/etc/ssh/lab.pub'][0]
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

    if cap>552:
        assert get('-tu',f,'/','samsung,server-seconds')==[str(cap)]
assert len(cases)==417
print('loader',len(cases),'unflatten',len(passed),'refused',len(cases)-len(passed))
