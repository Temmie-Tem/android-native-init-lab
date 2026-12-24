"""Offline y2q U1–U9 overlay on the private Debian1 sources."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
base = here.parent/'debian1'
sys.path.insert(0, str(base))
import ramdisk as r

d, c = r.d, r.c
assert d.name in ('s20-u1', 's20-u2', 's20-u3', 's20-u4', 's20-u5', 's20-u6', 's20-u7c', 's20-u7w','s20-u6b','s20-u7bc','s20-u7bw','s20-u6c','s20-u7cc','s20-u7cw','s20-u8','s20-u9','s20-c1','s20-c1') and __debug__
# C1 is a U7 warm build with a different read-only job set.
trial = 7 if d.name == 's20-c1' else int(d.name[5])
os.environ['TMPDIR'] = str(d/'tmp')


def once(s, before, after):
    assert s.count(before) == 1, before
    return s.replace(before, after)


def tree():
    dt = c/'board.dtb'
    dt.write_bytes(r.read(r.station/'candidate/board.dtb',
                          'cb063c84e87b90374cfb94131e5c8511641946dba95df4b7bd5787126d162ad4'))

    def put(n, prop, *vals):
        sp.run(['fdtput', '-t', 's' if isinstance(vals[0], str) else 'u',
                dt, n, prop, *map(str, vals)], check=True)

    def get(n, prop):
        return list(map(int, sp.check_output(['fdtget', '-tu', dt, n, prop]).split()))

    soc = '/soc@0/'
    h, p = soc+'ufshc@1d84000', soc+'phy@1d87000'
    pm = soc+'rsc@18200000/regulators-'
    extra, hold = pm+'2/smps8', soc+'ufs-hold'
    assert get(h,'iommus') == [49,224,0,49,1248,0]
    assert get(h,'resets') == [48,33] and get(h,'lanes-per-direction') == [2]
    assert get(h,'clocks') == [48,162,48,6,48,161,48,171,46,0,48,170,48,168,48,169]
    assert get(p,'clocks') == [46,0,48,166,48,148]
    assert get(pm+'0','vdd-s8-supply') == [218]
    sp.run(['fdtput','-cp',dt,extra,hold],check=True)
    put(pm+'2','compatible','qcom,pm8150l-rpmh-regulators')
    put(pm+'2','qcom,pmic-id','c')
    put(pm+'2','vdd-s8-supply',218)
    put(extra,'phandle',992)
    put(extra,'regulator-name','y2q_s8c')
    put(extra,'regulator-min-microvolt',1200000)
    put(extra,'regulator-max-microvolt',1400000)
    put(extra,'regulator-initial-mode',3)
    sp.run(['fdtput',dt,extra,'regulator-allow-set-load'],check=True)
    put(extra,'regulator-allowed-modes',1,3)
    # Match the separate stock parent vote. Do not change other rails' parents.
    put(pm+'0/ldo17','regulator-min-microvolt',2944000 if trial>=4 else 2504000)
    put(pm+'0/ldo17','regulator-max-microvolt',2950000)
    put(hold,'compatible','samsung,y2q-ufs-hold')
    for key in ('power-domains','interconnects','vcc-supply','vccq-supply','vccq2-supply'):
        put(hold,key,*get(h,key))
    put(hold,'parent-supply',992)
    put(hold,'ref-supply',*get(h,'vccq-supply'))
    for key in ('vdda-phy-supply','vdda-pll-supply'):
        put(hold,key,*get(p,key))
    put(hold,'clocks',*get(p,'clocks'),*get(h,'clocks'))
    put(hold,'clock-names','ref','ref_aux','qref','core_clk','bus_aggr_clk','iface_clk',
        'core_clk_unipro','ref_clk','tx_lane0_sync_clk','rx_lane0_sync_clk','rx_lane1_sync_clk')
    put(hold,'interconnect-names','ufs-ddr','cpu-ufs')
    if trial >= 2:
        put(h,'limit-gear-rate','rate-b' if trial>=8 else 'rate-a')
        if trial>=8: put(h,'limit-hs-gear',3)
        for n in (p,h):
            put(n,'status','okay')
    sp.run(['dtc','-q','-I','dtb','-O','dts',dt,'-o',d/'board.dts'], check=True)
    assert (d/'board.dts').read_text().count('phandle = <0x3e0>;') == 1


def userspace():
    rd = c/'initrd.gz'
    rows = r.unpack(sp.check_output(['zstd','-dc',rd]))
    for k in list(rows):
        if k.startswith('usr/lib/firmware') or k in (
                'etc/station.conf','usr/bin/station','usr/bin/stage','usr/bin/iw',
                'usr/bin/lease','usr/bin/wpa_cli','usr/bin/wpa_supplicant',
                'etc/systemd/system/resident-station.service'):
            del rows[k]
    for k in ('etc/systemd/system/resident.target','usr/bin/status'):
        data,*attrs = rows[k]
        if k.endswith('target'):
            data = data.replace(b'Wants=resident-station.service\n', b'')
        else:
            data = data.split(b'echo "station=')[0]
            if b'y2q_ufs' not in data:
                data += b'cat /sys/kernel/y2q_ufs\n'
        rows[k] = (data,*attrs)
    if trial >= 3:
        for name in ('dmesg','timeout','tail'):
            assert 'usr/bin/'+name in rows
        rows['usr/bin/klog'] = ((here/'klog').read_bytes(),0o100755,0,0,0)
    if trial>=5:
        rows['init'] = ((c/'ramfs/init').read_bytes(), *rows['init'][1:])
        script = (here/'u5-read').read_text()
        if trial in (6,7,8,9):
            script = script.replace('U5',f'U{trial}').replace('u5-',f'u{trial}-').replace('arm5',f'arm{trial}')
            if trial == 6:
                script = once(script, "        printf 'U6 %s", """        if [ "$stage" = cold-retire ]; then cat y2q_ufs; cat y2q_replies 2>/dev/null || true; fi
        printf 'U6 %s""")
                script = once(script,'            cat y2q_ufs','            cat y2q_ufs; cat y2q_replies 2>/dev/null || true; klog 2000')
                shutil.copyfile(here/'u6-client.py',d/'u6-client.py')
            else:
                import u7
                script = u7.user(d,script,rows,once,trial)
            (d/'connect.sh').write_bytes(r.read(d.parent/'s20-u5/connect.sh',
                'b4be5eebb2931272ec9cfdd3e18ac300ac23b8d2b6ab8a635ca79e9babcd6dd6'))
            (d/'connect.sh').chmod(0o700)
            (d/f'u{trial}-client.py').chmod(0o700)
        rows[f'usr/bin/u{trial}-read'] = (script.encode(),0o100755,0,0,0)
    raw = r.archive(rows)
    assert r.unpack(raw) == rows and b'resident-station.service' not in raw
    rd.write_bytes(sp.check_output(['zstd','-q','-T1','-15','--check','-c'],input=raw))
    assert sp.check_output(['zstd','-dc',rd]) == raw
    meta = c/'kernel-inputs.json'
    values = json.loads(meta.read_text())
    values.update(board=r.sha(c/'board.dtb'),initrd=r.sha(rd))
    meta.write_text(json.dumps(values,indent=2)+'\n')


def modify(src, name, transform):
    dest = src/name
    orig = d/'baseline'/src.name/name
    if not orig.exists():
        orig.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(dest,orig)
    dest.write_text(transform(orig.read_text()))


def clocks(s):
    # Preserve inherited enables across unused cleanup, without forcing
    # inherited-off clocks on or reprogramming a parent.
    names = re.findall(r'static struct clk_branch (gcc_(?:disp_hf_axi_clk|aggre_ufs_phy_axi_clk|ufs_1x_clkref_en|ufs_phy_\w+_clk)) =',s)
    assert len(names) == 11, names
    for name in names:
        i = s.index('static struct clk_branch '+name+' =')
        j = s.index('\n};',i)
        part = s[i:j]
        if '.flags =' in part:
            part = once(part,'.flags = ','.flags = CLK_IGNORE_UNUSED | ')
        else:
            part = once(part,'.ops = ','.flags = CLK_IGNORE_UNUSED,\n\t\t\t.ops = ')
        s = s[:i]+part+s[j:]
    return s


def smmu(s):
    s = once(s,'static int arm_smmu_device_probe(', '#include "y2q-streams.inc"\nstatic int arm_smmu_device_probe(')
    s = once(s,'err = arm_smmu_device_cfg_probe(smmu);',
             'if (smmu->ioaddr == 0x15000000)\n\t\ty2q_routes(smmu, y2q_early, false);\n\terr = arm_smmu_device_cfg_probe(smmu);')
    return once(s,'arm_smmu_rpm_use_autosuspend(smmu);\n\t}\n\n\treturn 0;',
                'arm_smmu_rpm_use_autosuspend(smmu);\n\t}\n\tif (smmu->ioaddr == 0x15000000)\n\t\tsmp_store_release(&y2q_apps, smmu);\n\treturn 0;')


def kernel(mode):
    src = d/('linux-'+mode)
    modify(src,'init/base.c',lambda s:s+f'\n#define TRIAL {trial}\n#include "watch.inc"\n')
    shutil.copyfile(here/'watch.inc',src/'init/watch.inc')
    if trial >= 3:
        watch = src/'init/watch.inc'
        body = watch.read_text().replace('TRIAL == 2','TRIAL >= 2')
        watch.write_text(once(body,'if (sysfs_create_file(kernel_kobj,',
                              'WRITE_ONCE(dmesg_restrict, 0);\n\tif (sysfs_create_file(kernel_kobj,'))
    if trial >= 4:
        from u4 import adapt, extra
        extra(src,mode,modify,once,sys.argv)
    if mode == 'board':
        modify(src,'drivers/clk/qcom/gcc-sm8250.c',clocks)
        arm = Path('drivers/iommu/arm/arm-smmu')
        modify(src,arm/'arm-smmu.c',smmu)
        streams=(here/'streams.inc').read_text()
        if trial>=4:
            streams=once(streams,'int sid;', 'int sid, first_bank = -1;')
            anchor='ok &= count == 1 && type == S2CR_TYPE_TRANS && enabled == 1;'
            streams=once(streams,anchor,anchor+'''
		if (sid == 0xe0)
			first_bank = bank;
		else
			ok &= bank == first_bank;''')
        (src/arm/'y2q-streams.inc').write_text(streams)
    if trial >= 2:
        from cold import install
        if trial >= 3 and mode == 'board':
            from u3 import overlay
            edit = adapt(modify,once) if trial>=4 else modify
            install(src,mode,overlay(edit,once),once,sys.argv[5])
            edit(src,'drivers/pinctrl/qcom/pinctrl-msm.c',
                   lambda text:text+'\n'+(here/'reset.inc').read_text())
        else:
            install(src,mode,modify,once,sys.argv[5])
        if trial >= 4:
            from u4 import queue
            queue(src,once)
        if trial>=5:
            from u5 import apply
            shutil.copyfile(c/'y2q-trial-data.h',src/'init/y2q-trial-data.h')
            apply(src,mode,once)
            if trial == 6:
                import u6
                u6.apply(src,mode,once,sys.argv[5])
            if trial >= 7:
                import u7
                u7.install(src,mode,modify,once,sys.argv[5],trial>=8 or d.name.endswith('c'),trial)
            if mode=='board':
                from addresses import check
                check(src,c/'board.dtb')


if __name__ == '__main__':
    if sys.argv[4] == 'ram':
        if trial>=5:
            # Keep the boot witness and its byte/PC bindings. Reuse the
            # existing ACM writer for subsequent progress lines.
            old = (base/'resident.inc').read_text()
            i=old.index('                while (boot_ms() < 540000)')
            j=old.index('                _exit(0);',i)
            (c/'resident.inc').write_text(old[:i]+(here/'witness5.inc').read_text().replace('U5 ',f'U{trial} ')+old[j:])
            r.init()
        tree()
        userspace()
    else:
        kernel(sys.argv[4])
