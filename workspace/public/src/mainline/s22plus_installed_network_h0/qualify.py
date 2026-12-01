"""Reconstruct the integrated archive and both boot-only APs at their final locations."""
import gzip
import hashlib
from pathlib import Path
import stat
import sys

from payload import ROOT, STATION, RAM_SHA, MODULES
sys.path.insert(0,str(ROOT/'workspace/public/src/mainline/s22plus_root_handoff_h0'))
from qualify_artifact import digest, boot, debian_ram
sys.path.insert(0,str(ROOT/'workspace/public/src/scripts/revalidation'))
from s22plus_native_records_v3 import read, pin, require
from s22plus_wifi_odin_preflight_v1 import verify_evidence


def qualify(folder):
    folder=folder.resolve(strict=True)
    require(folder.is_relative_to(ROOT/'workspace/private/outputs'),'private physical build required')
    init=folder/'init'; ir=read(init/'result.json'); tree=init/'tree'
    require(ir['schema']=='s22plus-installed-network-v1' and not ir['vm'] and
            ir['physical_admitted'] is False and ir['device_actions']==0,'wrong network candidate')
    package=read(folder/'package/result.json')
    loader=read(folder/'loader/result.json')
    require(digest(STATION/'ramdisk')==RAM_SHA and digest(STATION/'Image')==loader['kernel']['sha256']
            =='14f7d7588bcdd3cc35554d7d081ee08b2274f82679131296156e5684a7521b9c'
            and digest(STATION/'dtb')==ir['dtb']['sha256']=='2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19',
            'different WLAN kernel, station donor or device tree')
    archive=Path(ir['initramfs']['path'])
    require(archive==init/'initramfs.cpio.gz' and pin(archive,maximum=24031232)==ir['initramfs']
            and loader['extents']['initramfs']==[0xb6915000,0xb6915000+archive.stat().st_size],
            'initramfs exceeds qualified physical placement')
    entries=boot.parse_newc(gzip.decompress(archive.read_bytes()))
    files={e.name:e for e in entries if stat.S_ISREG(e.mode)}
    helpers={'handoff/'+n for n in ('coordinator','root_admission','exec_view','pid1_transition','witness')}
    helpers.add('usr/lib/g0q_ml030.ko')
    require(set(ir['handoff_members'])==helpers and ir['handoff_members']['usr/lib/g0q_ml030.ko']['sha256']==
            '612c5c77bf0a83a924b501e775f0c8d5777ef5dea7778544613ab1460fa99fb2','wrong UFS module or root helpers')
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
    dirs=tuple(debian_ram.DIRS)+('handoff','newroot')
    dirs+=tuple(sorted({str(parent) for name in net for parent in Path(name).parents if str(parent)!='.'}-set(dirs)))
    material={n:e.data for n,e in files.items()}
    spec=(debian_ram.MEMBERS|dict.fromkeys(helpers|set(net)),debian_ram.INITTAB,dirs,debian_ram.LINKS,
          {n:stat.S_IMODE(e.mode) for n,e in files.items()})
    require(gzip.decompress(archive.read_bytes())==debian_ram.pack(material,False,specification=spec),'different newc nodes, modes or symlinks')
    for item in [*ir['inputs'],*net.values(),*ir['handoff_members'].values()]:
        require(pin(Path(item['path']),maximum=128<<20)==item,'retained input changed')
    blob=Path(loader['loader']['path']).read_bytes()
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
