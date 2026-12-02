"""Reconstruct the integrated archive and both boot-only APs at their final locations."""
import gzip
import hashlib
from pathlib import Path
import stat
import sys

from payload import ROOT, STATION, RAM_SHA, MODULES, STATION_MODULES
sys.path.insert(0,str(ROOT/'workspace/public/src/mainline/s22plus_root_handoff_h0'))
from qualify_artifact import digest, boot, debian_ram
sys.path.insert(0,str(ROOT/'workspace/public/src/scripts/revalidation'))
from s22plus_native_records_v3 import read, pin, require
from s22plus_wifi_odin_preflight_v1 import verify_evidence


def qualify(folder, *, base_v1=False, smp=False):
    import smp_kernel

    folder=folder.resolve(strict=True)
    private = smp_kernel.OUT if smp else ROOT / ('workspace/private/base1-out' if base_v1 else 'workspace/private/outputs')
    require(not smp or base_v1, 'SMP requires the base-v1 composition')
    require(folder.is_relative_to(private),'selected private build required')
    init=folder/'init'; ir=read(init/'result.json'); tree=init/'tree'
    schema = smp_kernel.SCHEMA if smp else 's22plus-installed-base-v1' if base_v1 else 's22plus-installed-network-v1'
    require(ir['schema']==schema and not ir['vm'] and
            ir['physical_admitted'] is False and ir['device_actions']==0,'wrong network candidate')
    loader=read(folder/'loader/result.json')
    base_image = '14f7d7588bcdd3cc35554d7d081ee08b2274f82679131296156e5684a7521b9c'
    require(digest(STATION/'ramdisk')==RAM_SHA and digest(STATION/'Image')==base_image and
            loader['kernel']['sha256']==(smp_kernel.IMAGE_SHA256 if smp else base_image) and
            digest(STATION/'dtb')==ir['dtb']['sha256']==smp_kernel.DTB_SHA256,
            'different WLAN kernel, station donor or device tree')
    if smp:
        from handset_build import STATION_TREE, STATION_CONFIG, STATION_EXPORTS
        from verify import SMP_SCHEMA
        selected = smp_kernel.validate(STATION_TREE, STATION_CONFIG, STATION_EXPORTS)
        require(Path(loader['kernel']['image'])==smp_kernel.IMAGE and
                loader['kernel']['config_sha256']==smp_kernel.CONFIG_SHA256 and
                ir['debian_ram']==dict(schema=SMP_SCHEMA,observer=ir['observer'],
                                     inittab_sha256=hashlib.sha256(debian_ram.INITTAB).hexdigest()),
                'SMP loader kernel or runtime schema differs')
    archive=Path(ir['initramfs']['path'])
    require(archive==init/'initramfs.cpio.gz' and pin(archive,maximum=24031232)==ir['initramfs']
            and loader['extents']['initramfs']==[0xb6915000,0xb6915000+archive.stat().st_size],
            'initramfs exceeds qualified physical placement')
    entries=boot.parse_newc(gzip.decompress(archive.read_bytes()))
    files={e.name:e for e in entries if stat.S_ISREG(e.mode)}
    helpers={'handoff/'+n for n in ('coordinator','root_admission','exec_view','pid1_transition','witness')}
    helpers.add('usr/lib/g0q_ml030.ko')
    ufs='usr/lib/g0q_ml030.ko'
    if base_v1:
        mod=folder/'station-ufs/module/g0q_ml030.ko'
        component_path=folder/'station-ufs/result.json'
        component=read(component_path)
        component_schema = smp_kernel.COMPONENT_SCHEMA if smp else 's22plus-base-v1-component'
        require(component['schema']==component_schema and pin(component_path)==ir['component']
                and pin(mod,maximum=4<<20)==component['module'] and mod.read_bytes()==files[ufs].data,
                'base-v1 clean UFS component differs')
        audit=folder/'station-ufs/overlay'
        for file, field in [('upstream.dts','dts_sha256'),('upstream.dtbo','overlay_sha256'),
                            ('applied.dtb','applied_sha256'),('rpmh-providers.json','provider_audit_sha256')]:
            require(digest(audit/file)==component['overlay'][field],'base-v1 overlay or audit differs')
        require(mod.read_bytes().count((audit/'upstream.dtbo').read_bytes())==1,'base-v1 overlay is not the embedded bytes')
        if smp:
            smp_kernel.verify_component(component,pin(mod,maximum=4<<20),selected)
        require(set(ir['station_modules'])==set(MODULES), 'missing clean station module receipts')
        from handset_build import STATION_TREE
        kbuild = smp_kernel.BUILD if smp else STATION_TREE/'out'
        for name, receipt in ir['station_modules'].items():
            path=Path(receipt['path'])
            require((path == kbuild/STATION_MODULES[name] if name in STATION_MODULES else
                     path.is_relative_to(private) and path.name=='g0q_wlan_gate.ko') and
                    pin(path,maximum=16<<20)==receipt and path.read_bytes()==files[f'wifi/{name}.ko'].data,
                    'base-v1 clean WLAN module differs')
            if smp and name == 'g0q_wlan_gate':
                require(receipt['sha256']==smp_kernel.WLAN_GATE_SHA256, 'SMP WLAN gate differs')
        module_sha=component['module']['sha256']
    else:
        module_sha='612c5c77bf0a83a924b501e775f0c8d5777ef5dea7778544613ab1460fa99fb2'
    require(set(ir['handoff_members'])==helpers and ir['handoff_members'][ufs]['sha256']==module_sha,
            'wrong UFS module or root helpers')
    from payload import donor
    donor_files=donor()
    net=ir['net_members']
    fixed={'network/'+n for n in ('busybox','serve','ssh_proof','station','check_lease','lease','authorized_keys',
                                  'sshd_config','host-key','station.conf','ssid','iw','wpa_cli','wpa_supplicant')}
    fixed.update('network/accounts/'+n for n in ('passwd','group','shadow','nsswitch.conf','inittab'))
    fixed.update('wifi/'+n+'.ko' for n in MODULES)
    fixed.update('network/fw/'+n.split('firmware/')[1] for n,(mode,_) in donor_files.items() if n.startswith('usr/lib/firmware/') and stat.S_ISREG(mode))
    libs={n for n in net if n.startswith('network/lib/')}
    require(set(net)==fixed|libs and libs and set(files)==set(debian_ram.MEMBERS)|helpers|set(net)|
            {debian_ram.OBSERVER,'etc/inittab'},'unexpected enrolled network CPIO member')
    for name in libs:
        base='usr/lib/aarch64-linux-gnu/'+Path(name).name
        while stat.S_ISLNK(donor_files[base][0]):
            base='usr/lib/aarch64-linux-gnu/'+donor_files[base][1].decode()
        require(donor_files[base][1]==files[name].data,'unqualified station library')
    for name in fixed:
        source=None
        if name.startswith('wifi/'):source=next(n for n in donor_files if n.endswith('/'+Path(name).name))
        if name.startswith('network/fw/'):source='usr/lib/firmware/'+name.removeprefix('network/fw/')
        if name=='network/station.conf':source='run/wpa_supplicant/g0q.conf'
        if name=='network/ssid':source='etc/g0q-station-ssid'
        if name=='network/busybox':source='bin/busybox'
        if name in ('network/iw','network/wpa_cli','network/wpa_supplicant'):source='usr/sbin/'+Path(name).name
        if source:require(donor_files[source][1]==files[name].data,'altered station donor member')
    for name,entry in files.items():
        require(entry.uid==entry.gid==0 and entry.data==(tree/name).read_bytes() and
                stat.S_IMODE(entry.mode)==stat.S_IMODE((tree/name).stat().st_mode),'CPIO mode/owner/digest mismatch')
        if name in debian_ram.MEMBERS:require(hashlib.sha256(entry.data).hexdigest()==debian_ram.MEMBERS[name][1],'RAM Debian binary differs')
    require(files['network/host-key'].mode&0o777==0o400 and files['network/station.conf'].mode&0o777==0o400 and
            not (tree/'network/virtio-model').exists() and files['etc/inittab'].data==debian_ram.INITTAB,'fixture or private permissions differ')
    if base_v1:
        from payload import sshd_config
        require(files['network/sshd_config'].data==sshd_config(),'handset sshd_config differs (LogLevel ERROR expected)')
    dirs=tuple(debian_ram.DIRS)+('handoff','newroot')
    dirs+=tuple(sorted({str(parent) for name in net for parent in Path(name).parents if str(parent)!='.'}-set(dirs)))
    material={n:e.data for n,e in files.items()}
    spec=(debian_ram.MEMBERS|dict.fromkeys(helpers|set(net)),debian_ram.INITTAB,dirs,debian_ram.LINKS,
          {n:stat.S_IMODE(e.mode) for n,e in files.items()})
    require(gzip.decompress(archive.read_bytes())==debian_ram.pack(material,False,specification=spec),'different newc nodes, modes or symlinks')
    for item in [*ir['inputs'],*net.values(),*ir['handoff_members'].values()]:
        require(pin(Path(item['path']),maximum=128<<20)==item,'retained input changed')
    blob=Path(loader['loader']['path']).read_bytes()
    if base_v1:
        require(loader['status']=='H0_LOADER_BUILT_RUNTIME_PLACEMENT_GUARDED'
                and loader['initramfs_manifest']==str(init/'result.json')
                and digest(Path(loader['loader']['path']))==loader['loader']['sha256']
                and loader['device_actions']==0 and blob.count(archive.read_bytes())==1
                and blob.count(Path(loader['kernel']['image']).read_bytes())==1
                and blob.count(Path(ir['dtb']['path']).read_bytes())==1
                and pin(Path(ir['dtb']['path']))==ir['dtb'], 'base-v1 loader does not contain the exact selected bundle')
        for name, member in (('known',folder/'lan/known'),('authorized_keys',tree/'network/authorized_keys')):
            key=folder/'lan'/('host.pub' if name=='known' else 'client.pub')
            expected=b'g0q-installed' if name=='known' else b'restrict'
            require(member.read_bytes()==expected+b' '+b' '.join(key.read_bytes().split()[:2])+b'\n',
                    'base-v1 SSH public key does not match its pinned file')
        return dict(schema=f'{schema}-static',status='H0_STATIC_BUNDLE_CHECKED',
                    manifest=pin(init/'result.json'),loader=pin(folder/'loader/result.json'),
                    component=pin(component_path),cpio_members=len(entries),device_actions=0,activation=False)
    package=read(folder/'package/result.json')
    require(loader['initramfs_manifest']==str(init/'result.json') and digest(Path(loader['loader']['path']))==
            package['loader_sha256'] and blob.count(archive.read_bytes())==1 and package['activation'] is False,'package/loader differs')
    for sub,field,expected in [('entry-tests','entry_vm_sha256','PASS_H0_QEMU_ACTUAL_EXCEPTION_LEVELS'),
                               ('loader-tests','qualification_sha256','PASS_H0_ACTUAL_ARM64_LOADER')]:
        path=folder/sub/'result.json';obj=read(path)
        require(digest(path)==package[field] and obj['loader_sha256']==package['loader_sha256'] and
                obj['status']==expected and obj['device_actions']==0,'loader qualification differs')
    lz4=ROOT/'workspace/private/tools/lz4/root/usr/bin/lz4'
    require(digest(lz4)==package['lz4_sha256'],'different retained LZ4')
    for label,copy in zip(('pack-a','pack-b'),package['copies'],strict=True):
        ap=folder/'package'/label/'odin4/AP.tar.md5'
        require(pin(ap,maximum=128<<20)==copy['ap'],'packaging output differs')
        metadata,frame=boot.parse_ap_tar_md5(ap.read_bytes())
        part=boot.decompress_lz4(lz4,frame,96<<20)
        require(metadata['member']['name']=='boot.img.lz4' and len(part)==96<<20 and
                hashlib.sha256(part).hexdigest()==copy['boot']['sha256'] and boot.parse_boot_v4(part).kernel==blob,
                'retained AP does not reconstruct the qualified boot')
    a,b=package['copies']
    require(a['ap']['sha256']==b['ap']['sha256'],'independent APs differ')
    board=read(ROOT/'workspace/public/src/device-action/profiles/s22plus_fyg8.json')
    expected=board['rollback']['ap'];rollback=pin(ROOT/expected['path'],maximum=128<<20)
    require(rollback['sha256']==expected['sha256'] and rollback['size']==expected['size'],'original Android differs')
    for label,ap in [('candidate',a['ap']),('android',rollback)]: verify_evidence(ROOT,ap,read(folder/('odin-'+label)/'verified.json'))
    return dict(schema='s22plus-installed-network-qualification-v1',status='QUALIFIED_H0_ONLY',
                ap=a['ap'],member=metadata['member'],rollback=rollback,manifest=pin(init/'result.json'),
                loader=pin(folder/'loader/result.json'),package=pin(folder/'package/result.json'),device_actions=0)
