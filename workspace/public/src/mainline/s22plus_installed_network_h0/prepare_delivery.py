"""Bind the offline-qualified AP, Android A, two SSH keys and the bench LAN."""
import ipaddress
import json
import os
from pathlib import Path
import socket
import subprocess
import sys

from qualify import ROOT, qualify
from s22plus_native_records_v3 import pin, private_path, publish, read, require, verify
from s22plus_wifi_odin_preflight_v1 import qualify as check_odin
import s22plus_mainline_profile_v1 as profile


def prepare(candidate, owner, interface):
    candidate=private_path(ROOT,candidate.resolve(strict=True))
    owner=private_path(ROOT,owner.resolve(strict=True))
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
    args=parser.parse_args();os.umask(0o077)
    print(prepare(args.candidate,args.owner,args.interface)['sha256'])
