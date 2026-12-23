"""Assemble the fixed package policy for the VM and server5 without a live fetch."""
from pathlib import Path
import hashlib
import re
import sys
import os
import subprocess as sp
from ipaddress import IPv4Address
HERE=Path(__file__).resolve().parent
SLOTS=HERE/'slots'
PRIVATE=HERE.parents[4]/'private'
ROOT=PRIVATE/'diskroot4'
HONEY=PRIVATE.parents[1].parent/'android-native-init-lab-honey/workspace/private'
MAIN=PRIVATE.parents[1].parent/'android-native-init-lab/workspace/private'
DEB=MAIN/'outputs/s22plus-resident-m4-apt-h0-20261204/ram/fixture/tree.deb'


def require(ok,msg):
    if not ok: raise ValueError(msg)


def station_peer(original):
    peers=re.findall(r'oifname "wlan0" meta skuid 0 ip daddr ([.0-9]+) udp dport 48479 ',original)
    peer,=map(IPv4Address,peers)
    require(peer.is_private and not (peer.is_loopback or peer.is_link_local or peer.is_multicast),'station peer')
    return peer


def home(original):
    from ipaddress import IPv4Network
    peer=station_peer(original)
    router,=map(IPv4Address,re.findall(r'iifname "wlan0" ip saddr ([.0-9]+) udp sport 67 ',original))
    network=IPv4Network((peer,24),strict=False)
    require(network.is_private and router in network and peer!=router and
            all(p not in (network.network_address,network.broadcast_address) for p in (peer,router)),
            'check=home_binding measured=mismatch limit=distinct_home_hosts')
    return peer,router,network


def policy(original):
    peer,router,net=home(original)
    nft=original.replace('table inet l1 {\n','table inet l1 {\n    set s4_http { type inet_service; }\n')
    require(nft.count('set s4_http')==1 and f'ip saddr {net} ip daddr {net} tcp dport 2222' in nft,
            'check=home_acl measured=mismatch limit=server5_prefix')
    for anchor,rule in [
            ('iifname "lo" tcp dport',f'iifname "wlan0" ip saddr {net} ip saddr != {router} ip daddr {net} tcp dport @s4_http ct direction original ct state established counter accept'),
            ('iifname "lo" tcp dport',f'iifname "wlan0" ip saddr {net} ip saddr != {router} ip daddr {net} tcp dport @s4_http ct direction original ct state new limit rate 8/second burst 8 packets counter accept'),
            ('meta skuid { 981, 982 }',f'oifname "wlan0" ip saddr {net} ip daddr {net} tcp sport @s4_http ct direction reply ct state established counter accept'),
            ('iifname "lo" tcp dport',f'iifname "wlan0" ip saddr {peer} tcp sport 3143 ct direction reply ct state established counter accept'),
            ('meta skuid { 981, 982 }',f'oifname "wlan0" meta skuid 42 ip daddr {peer} tcp dport 3143 ct direction original ct state {{ new, established }} counter accept')]:
        require(nft.count(anchor)==1,'unexpected firewall')
        nft=nft.replace(anchor,rule+'\n        '+anchor)
    require(nft.count('policy drop;')==3,'firewall defaults')
    # The guest sees loopback. Only the separate acquisition relay sees WLAN.
    from slots.policy import configuration
    apt=configuration(peer).replace('/run/','/run/s4/')+'''Dir::State::lists "/var/lib/apt/s4-lists";
Acquire::Languages "none";
DPkg::Pre-Install-Pkgs { "/run/s4/guard"; };
DPkg::Tools::Options::/run/s4/guard::Version "1";
Acquire::https::Timeout "20";
'''
    keyring=Path('/usr/share/keyrings/debian-archive-keyring.gpg').read_bytes()
    require(hashlib.sha256(keyring).hexdigest()=='506b815cbb32d9b6066b4a2aa524071e071761e7e7f68c3ac74f3061ba852017',
            'archive keyring changed, re-verify the retained index')
    sources='\n'.join(f'''Types: deb
URIs: https://deb.debian.org/{archive}
Suites: {suite}
Components: main
Architectures: arm64
Signed-By: /run/s4/archive.gpg
''' for archive,suite in [('debian','trixie trixie-updates'),('debian-security','trixie-security')])
    shut=b'flush set inet l1 s4_http\n'
    ports={'open'+str(p):shut+f'add element inet l1 s4_http {{ {p} }}\n'.encode() for p in (80,81)}
    return nft.encode(),{**ports,'shut':shut,'lighttpd.conf':(SLOTS/'lighttpd.conf').read_bytes(),
             'archive.gpg':keyring, 'guard':(SLOTS/'guard').read_bytes(),
             'nginx.conf':(SLOTS/'nginx.conf').read_bytes(), 'apt.conf':apt.encode(),'debian.sources':sources.encode(),
             'empty/.keep':b'', 'preferences':b'Package: linux-image* linux-headers* linux-modules* linux-base linux-signed* *initramfs* *initrd* dracut* flash-kernel* *bootloader* *grub* *u-boot* *firmware* *microcode* *systemd-boot* *efiboot* *dkms* unattended-upgrades\nPin: version *\nPin-Priority: -1\n',
             'policy-rc.d':b'#!/bin/sh\nexit 101\n','inside':(SLOTS/'inside.sh').read_bytes()}


def overlay(mode):
    _,files=policy((ROOT/'server5.l1').read_text())
    if mode in ('apt','terminal'):
        data=DEB.read_bytes()
        require(hashlib.sha256(data).hexdigest()=='5cbe57d830e015571ee86d8b64177978371fca0c5c4ce555ba40c129ee9b87a0','tree')
        files['tree.deb']=data
        # Historical local-deb control only, never called by slot_board.
        files['inside']=files['inside'].replace(b'case "$op" in',b'''if [[ $op == install ]]; then
    apt-get -y --no-install-recommends -o Dpkg::Use-Pty=false -o APT::Status-Fd=1 install /run/s4/tree.deb
    audit
    exit 0
fi
case "$op" in''')
    return {'s4/'+k:v for k,v in files.items()}|{'slot.key':bytes(32)}


def dependencies(dest):
    import gzip
    from slot_board import BASE,ZST,base,sha,sk
    from slots.policy import NAMES
    require(sha(BASE/'init.cpio.zst')==ZST,'server5')
    ram=sk.unpack(gzip.compress(base.unpack_initrd(BASE/'init.cpio.zst'),mtime=0))
    for name in NAMES: (dest/Path(name).name).write_bytes(ram[name][0])


def firewall():
    """Run the retained ARM filter and actual new rules on an isolated VM."""
    import tempfile
    sys.path.insert(0,str(SLOTS))
    import policy as old
    from cuts import W,run,image,OLD
    label=Path(tempfile.mkdtemp(dir=W,prefix='slot-filter-'))
    print(label,flush=True)
    sp.run(['aarch64-linux-gnu-gcc','-Wall','-Werror','-O2','-static',SLOTS/'supervised.c',
            '-o',label/'supervised'],check=True)
    sp.run(['file',label/'supervised'],check=True)
    sp.run([sys.executable,'-B',__file__,'extract',label],check=True)
    original=(label/'l1.nft').read_bytes()
    nft,files=policy(original.decode())
    require(original==(ROOT/'server5.l1').read_bytes(),'firewall changed')
    # The read-only probe has its own mount namespace. Put the real
    # read-only s4 hierarchy under /run as in the service.
    blobs={'init':(label/'supervised').read_bytes(),'disk.ko':(OLD/'vm/plain/virtio_blk.ko').read_bytes(),
           'l1.nft':nft,'policy/expect-tree':b'',
           'policy/probe':(SLOTS/'probe.sh').read_bytes().replace(b'/run/apt.conf',b'/run/s4/apt.conf')}
    blobs.update({'fw/'+Path(n).name:(label/Path(n).name).read_bytes() for n in old.NAMES if n!='l1.nft'})
    blobs.update({'policy/s4/'+k:v for k,v in files.items()})
    image(label/'rules.gz',blobs)
    name=label.name+'/rules'
    raw,_=run(name,name,[(W/'control.ext4',False)])
    require(all(k in raw for k in ('RULES_OK','RAM_PID1_ALIVE','SLOT_ACCEPTED','POLICY_OK')),'rules or apt')
    require(sorted(re.findall(r"^'([^']+)'",raw,re.M))==sorted(
        'https://deb.debian.org/'+a+'/dists/'+s+'/InRelease'
        for a,s in [('debian','trixie'),('debian','trixie-updates'),('debian-security','trixie-security')]),'sources')
    print('firewall transaction, dpkg audit and three HTTPS InRelease targets PASS')


if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:2]==['extract']: dependencies(Path(sys.argv[2]))
    else: firewall()
