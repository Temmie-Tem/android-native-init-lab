"""Bind the offline-qualified AP, Android A, two SSH keys and the bench LAN."""
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys

from qualify import ROOT, qualify
from s22plus_native_records_v3 import canonical, pin, private_path, publish, read, require, verify
from s22plus_wifi_odin_preflight_v1 import qualify as check_odin
import s22plus_mainline_profile_v1 as profile


def station_preparation(source=None):
    """The pinned clean-station preparation and its unchanged chain to the station tree."""
    from handset_build import (STATION_TREE, STATION_CONFIG, STATION_IMAGE, STATION_PREPARED,
                               STATION_PREPARED_SHA256)
    source=Path(source or STATION_PREPARED)
    sys.path.insert(0,str(ROOT/'workspace/public/src/mainline/s22plus_canary_h0'))
    import build_loader
    for name,expected in STATION_PREPARED_SHA256.items():
        require(build_loader.digest(source/name)==expected,'station preparation differs: '+name)
    original_prepared=source/'prepared.json'
    config=read(original_prepared)
    kernel=read(source/'station-result.json')
    build=STATION_TREE/'out'
    image=build/'arch/arm64/boot/Image'
    require(build_loader.digest(original_prepared)==kernel['command']['prepared_sha256']
            and build_loader.digest(build/'.config')==config['config_sha256']==kernel['config_sha256']==STATION_CONFIG
            and build_loader.digest(image)==kernel['sha256']==STATION_IMAGE and kernel.get('retained_marker') is None,
            'clean station inputs must match the existing loader preparation')
    return config,kernel,build,image


def build_base1_loader(candidate, *, smp=False):
    from handset_build import BASE1_OUT, STATION_CC, STATION_TREE, STATION_CONFIG, STATION_EXPORTS
    import smp_kernel

    candidate=candidate.resolve(strict=True)
    require(candidate.is_relative_to(smp_kernel.OUT if smp else BASE1_OUT),'station output required')
    sys.path.insert(0,str(ROOT/'workspace/public/src/mainline/s22plus_canary_h0'))
    import build_loader
    require(build_loader.digest('/usr/bin/aarch64-linux-gnu-gcc')==STATION_CC,'station compiler differs')
    retained=ROOT/'workspace/private/outputs/s22plus-mainline-canary-h0-20261027-1'
    config,kernel,build,image=station_preparation()
    if smp:
        smp_kernel.validate(STATION_TREE, STATION_CONFIG, STATION_EXPORTS)
        build, image = smp_kernel.BUILD, smp_kernel.IMAGE
        with image.open('rb') as stream:
            header = stream.read(64)
        offset, size, flags = struct.unpack_from('<QQQ', header, 8)
        require(header[56:60]==b'ARM\x64' and offset==0 and size>=image.stat().st_size,
                'SMP Image geometry')
        config['config_sha256'] = smp_kernel.CONFIG_SHA256
        kernel.update(config_sha256=smp_kernel.CONFIG_SHA256,sha256=smp_kernel.IMAGE_SHA256,
                      file_size=image.stat().st_size,text_offset=offset,runtime_size=size,flags=flags)
        kernel['command'] = dict(tool='aarch64-linux-gnu-gcc', build='build-kernel.sh')
    prepared=candidate/'prepared'
    prepared.mkdir(mode=0o700)
    config['kernel_build']=str(build)
    config_pin=publish(prepared/'prepared.json',config)
    kernel['command']['prepared_sha256']=config_pin['sha256']
    kernel['image']=str(image)
    publish(prepared/'station-result.json',kernel)
    build_loader.build(retained,prepared,candidate/'init',candidate/'loader',kernel_label='station')


def prepare_base1_static(candidate, *, smp=False):
    """Seal the offline bundle. Loader execution and AP qualification are separate."""
    candidate=candidate.resolve(strict=True)
    result=qualify(candidate,base_v1=True,smp=smp)
    from qualify_artifact import boot
    original=read(ROOT/'workspace/public/src/device-action/profiles/s22plus_fyg8.json')['rollback']['ap']
    a=(ROOT/original['path']).resolve(strict=True)
    actual=pin(a,maximum=128<<20)
    require(actual['sha256']==original['sha256'] and actual['size']==original['size'],'original A differs')
    # The pinned vendor-origin A keeps its own tar metadata, as in the Odin preflight's is_original case.
    member,frame=boot.parse_ap_tar_md5(a.read_bytes(),require_deterministic_metadata=False)
    require(member['member']['name']=='boot.img.lz4','original A is not boot-only')
    restored=boot.decompress_lz4(Path('/usr/bin/lz4'),frame,96<<20)
    original_boot=boot.parse_boot_v4(restored)
    require(len(restored)==96<<20 and original_boot.kernel,'original A boot envelope differs')
    return publish(candidate/'qualified-static.json',dict(result,original_a=actual,original_a_member=member['member'],
                   original_a_boot_sha256=hashlib.sha256(restored).hexdigest()))


def lan_binding(candidate, interface, ir):
    addresses=json.loads(subprocess.check_output(['/usr/sbin/ip','-j','-4','address','show','dev',interface]))[0]['addr_info']
    host,=[a for a in addresses if a['local']==ir['lan_peer']]
    subnet=ipaddress.IPv4Network(ir['network']['device_ip']+'/'+ir['network']['netmask'],strict=False)
    prefix=ipaddress.IPv4Interface(host['local']+'/'+str(host['prefixlen']))
    require(not prefix.network.overlaps(subnet),'planned WLAN and USB networks overlap')
    keys=candidate/'lan';tree=candidate/'init/tree/network'
    for kind,public in [('host',keys/'known'),('client',tree/'authorized_keys')]:
        part=subprocess.check_output(['/usr/bin/ssh-keygen','-y','-f',keys/kind]).split()[:2]
        require(public.read_bytes().split()[1:3]==part,'mismatched LAN key pair')
    require((keys/'host').read_bytes()==(tree/'host-key').read_bytes(),'different actual server key')
    files={label:pin(path,maximum=16<<20) for label,path in [('known',keys/'known'),('client',keys/'client'),
           ('ssh',Path('/usr/bin/ssh').resolve()),('ip',Path('/usr/sbin/ip').resolve())]}
    plan=dict(host=str(prefix),interface=interface,ifindex=socket.if_nametoindex(interface),usb_network=str(subnet),
              known=str(keys/'known'),client=str(keys/'client'))
    return plan,files


def prepare_base1(candidate, owner, interface, *, smp=False):
    if smp:
        from s22plus_mainline_smp_v1 import QUALIFICATION, image_record, member_receipt, retained_bundle
    else:
        from s22plus_mainline_base_v1 import QUALIFICATION, image_record, member_receipt, retained_bundle

    retained_root, receipts, ap, ir, loader = retained_bundle(candidate, verify_delivery=True)
    require(private_path(retained_root, owner) == candidate.with_name('delivery'),
            'base-v1 requires the delivery directory beside the retained candidate')
    plan, files = lan_binding(candidate, interface, ir)
    qualified = dict(schema=QUALIFICATION, status='QUALIFIED_H0_ONLY', device_actions=0,
                     retained=receipts, ap=ap, member=member_receipt(ap), lan_plan=plan, lan_files=files)
    path = owner / 'qualified-final.json'
    # Compute the complete image before publishing its qualification.
    data = canonical(qualified)
    q = dict(path=str(path), size=len(data), sha256=hashlib.sha256(data).hexdigest())
    image = image_record(candidate, q, qualified, ir, loader)
    for item in image['runtime_sources'].values():
        verify(item, maximum=128 << 20)
    if path.exists():
        verify(q)
    else:
        require(publish(path, qualified) == q, 'base-v1 qualification publication differs')
    destination = owner / 'image-final.json'
    if destination.exists():
        receipt = pin(destination)
        require(read(verify(receipt)) == image, 'published base-v1 image differs')
        return receipt
    return publish(destination, image)


def prepare(candidate, owner, interface, *, base_v1=False, smp=False):
    candidate=candidate.absolute()
    if base_v1 or smp:
        return prepare_base1(candidate, owner.absolute(), interface, smp=smp)
    owner=private_path(ROOT,owner.absolute())
    candidate=private_path(ROOT,candidate.resolve(strict=True))
    board=read(ROOT/'workspace/public/src/device-action/profiles/s22plus_fyg8.json')
    original=board['rollback']['ap']
    ap=read(candidate/'package/result.json')['copies'][0]['ap']
    for name,receipt in [('candidate',ap),('android',dict(original,path=str(ROOT/original['path'])))]:
        folder=candidate/('odin-'+name)
        if not (folder/'verified.json').exists():
            folder.mkdir(mode=0o700)
            publish(folder/'verified.json',check_odin(ROOT,receipt,folder))
    verification=qualify(candidate)
    q=publish(owner/'qualified-final.json',verification)
    ir=read(verify(verification['manifest']))
    loader=read(verify(verification['loader']))
    plan,files=lan_binding(candidate,interface,ir)
    k=loader['kernel']
    runtime=dict(kernel=dict(path=k['image'],sha256=k['sha256'],size=k['file_size']),loader=loader['loader'],
                 init=ir['init'],observer=ir['observer'],dtb=ir['dtb'],initramfs=ir['initramfs'],
                 module=ir['handoff_members']['usr/lib/g0q_ml030.ko'])
    with profile.transport.pin_boot_only_ap(Path(ap['path']),label='installed network',expected_size=ap['size'],
                                           expected_sha256=ap['sha256']) as handle:
        member=profile.transport.boot_only_member_receipt(handle,label='installed network')
    image=dict(schema='s22plus-mainline-installed-network-v1',profile=profile.PROFILE,namespace=profile.NAMESPACE,
               version=profile.VERSION,run_id_hex=ir['candidate_id'][:32],ap=ap,key=pin(Path(ir['key_path']),maximum=32),
               ufs_link=True,qualification=q,debian_ram=q,download_return=q,runtime_sources=runtime,
               member=member,lan_plan=plan,lan_files=files)
    return publish(owner/'image-final.json',image)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate',type=Path);parser.add_argument('owner',type=Path);parser.add_argument('interface')
    parser.add_argument('--base-v1',action='store_true')
    parser.add_argument('--smp',action='store_true',help='the durable SMP successor candidate')
    args=parser.parse_args();os.umask(0o077)
    print(prepare(args.candidate,args.owner,args.interface,base_v1=args.base_v1,smp=args.smp)['sha256'])
