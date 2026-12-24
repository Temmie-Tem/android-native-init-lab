"""Build the normal RAM filesystem. Only seal.py supplies an authenticated S3 run."""
import gzip
import hashlib
import hmac
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'diskroot'))
import server6 as old
from server6 import (require, read, sha, pin, publish, sk, base, WORK, HONEY, RO, SD,
                     ROOT, server5, server5_root, server5_init, server5_modules,
                     server5_tools, server4_thermal, slot_board, seal_short, prev,
                     only, add, replace, SLOTS)
import gate, storage, route, archives, shared
from profiles import MODEL, STAYS, STORAGE, lease_policy

OUT=gate.ROOT
RESCUE=OUT/'host-rescue'


def manager(folder,original):
    _,router,_,peer,guest=route.addresses(original)
    settings=''.join(f'#define {k.upper()} {v}\n' for k,v in vars(MODEL).items() if isinstance(v,int))
    (folder/'model.h').write_text(settings+
        f'#define RAM_IP {int(peer)}U\n#define DISK_IP {int(guest)}U\n'
        f'#define HOME_ROUTER "{router}"\n#define DISK_ROUTER "{peer}"\n')
    wire=(SLOTS/'lan_vm.inc').read_text()
    links=wire[wire.index('static struct rtattr'):wire.index('static void vm_lan')]
    (folder/'links.inc').write_text('static int peer_ns;\n'+only(links,'"wlan0",6','"s7net",6'))
    exe=folder/'manager'
    sp.run(['aarch64-linux-gnu-gcc','-Os','-static','-s','-DS7_MANAGER','-Wno-unused-function',
            *(['-DS7_DIAGNOSTIC_VM'] if folder.parent.name.startswith('run-') else []),
            '-Wno-unused-variable','-Werror','-Wall','-I',folder,HERE/'supervisor.c','-o',exe],check=True)
    sp.run(['file',exe],check=True)
    require(all(x not in exe.read_bytes() for x in (b'RAM_FEED',b'FLOOD_STARTED',b'fixture %d',b'/dev/sda',b'cycle failed')),
            'VM code in disk manager')
    return exe.read_bytes()


def configuration(ram,folder,original,gateway):
    add(ram,'debian/slot/view/sudo.deb',archives.compact(),0o100444)
    add(ram,'s7/manager',manager(folder,original),0o100500)
    for name in ('configure','start','warn','apt-open'):
        add(ram,'s7/'+name,(HERE/(name+'.sh')).read_bytes())
    for name,src in [('banner.py','banner.py'),('journal','journald.conf')]:
        add(ram,'s7/'+name,(shared.SHARED/src).read_bytes(),0o100444)
    add(ram,'s7/resolv',f'nameserver {gateway}\n'.encode())
    conf=(HERE/'sshd_config').read_text().replace('/etc/ssh/lab_host','/run/s7-host').replace(
        'AuthorizedKeysFile /etc/ssh/lab.pub','AuthorizedKeysFile none\nAuthorizedKeysCommand /usr/bin/cat /run/server7/operators\nAuthorizedKeysCommandUser lab')
    add(ram,'s7/config',conf.encode(),0o100444)
    pins=(HERE/'prepare.sh').read_text().split("<<'PIN'\n")[1].split('\nPIN')[0]+'\n'
    add(ram,'s7/pins',pins.encode())
    guard=(SLOTS/'inside.sh').read_text()
    policy='#!/bin/bash\nset -euo pipefail\n'+guard[guard.index('fail()'):guard.index('audit()')]
    policy+=guard[guard.index('allowed()'):guard.index('protected()')]
    policy+=guard[guard.index('    while IFS= read -r deb'):guard.index('    exit 0 ;;')]
    sp.run(['bash','-n'],input=policy,text=True,check=True)
    add(ram,'s7/policy',policy.encode())


def overlay(ram,folder,nonce,key,ops):
    original=(ROOT/'server5.l1').read_text()
    require(ram['l1.nft'][0]==original.encode(),'firewall input')
    _,gateway,_,_,_=route.addresses(original)
    modules=OUT/'modules'
    for d in ('debian/slot','debian/slot/view','s7','realm'):
        add(ram,d,b'',0o40755)
    for k,b in [('nonce',nonce),('inventory',(ROOT/'inventory').read_bytes()),('l2.uuid',(RO/'uuid').read_bytes()),
                ('l2.gpt',old.pair()),('sd_mod.ko',(SD/'sd_mod.ko').read_bytes()),('slot.key',key),
                ('operator.seed',ops),('g0q_ml030.ko',(modules/'board.ko').read_bytes()),
                ('veth.ko',(old.PRIVATE/'diskroot6/veth/veth.ko').read_bytes())]:
        add(ram,k,b)
    for mod in route.NAT:
        add(ram,mod+'.ko',(modules/(mod+'.ko')).read_bytes())
    configuration(ram,folder,original,gateway)
    shared.service(ram,add,replace,only,gateway)
    add(ram,'s7/host',old.HOST.read_bytes())
    replace(ram,'l1.nft',route.rules(original))
    replace(ram,'network/station',slot_board.association(ram['network/station'][0]))
    k='network/lease'
    lease=only(ram[k][0].decode(),'ListenStream=%s:2222','ListenStream=%s:2223')
    # An address flush also loses the default route. Restore it only after
    # the reviewed server5 tuple and lifetime checks have accepted the ACK.
    lease=only(lease,'>/run/new-lease || fail','>/run/new-lease || fail\n/network/busybox ip route replace default via "$router" dev wlan0 || fail')
    sp.run(['/bin/sh','-n'],input=lease,text=True,check=True)
    replace(ram,k,lease.encode())
    k='debian/etc/ssh/home.conf'
    # Retain the authentication policy and station Match. No supplemental keys here.
    conf=only(ram[k][0].decode(),'AuthorizedKeysFile /etc/ssh/operators','AuthorizedKeysFile none')
    conf=only(conf,'/etc/ssh/lab.pub /etc/ssh/operators','/etc/ssh/lab.pub')
    replace(ram,k,conf.encode())
    for path in ('debian/etc/ssh/home.conf','debian/etc/ssh/sshd_config'):
        cfg=only(ram[path][0].decode(),'LoginGraceTime 12','LoginGraceTime 20')
        cfg=only(cfg,'MaxStartups 6','MaxStartups 4:50:10')
        if path.endswith('sshd_config'):
            from ipaddress import IPv4Address
            local=IPv4Address((127<<24)+1)
            require(f'ListenAddress {local}\n' in cfg,'loopback SSH listener')
            cfg=only(cfg,'/etc/ssh/lab.pub /run/self.pub','/etc/ssh/lab.pub')
            # Only the RAM-local readiness check, never a rescue login.
            cfg+=f'''Match User lab Address {local} LocalAddress {local} LocalPort 2222
    AuthorizedKeysFile /run/self.pub
    ForceCommand id -u
    PermitTTY no
    DisableForwarding yes
'''
        require('AuthenticationMethods publickey' in cfg and 'MaxAuthTries 3' in cfg and
                'Banner ' not in cfg,'RAM SSH policy')
        replace(ram,path,cfg.encode())
    add(ram,'debian/slot/view/status',b'server7 disk=waiting last_stop=unknown\n',0o100644)
    k='debian/etc/profile'
    replace(ram,k,ram[k][0]+b'\ncat /slot/view/status\n')
    k='debian/server5_keys.py'
    script=only(ram[k][0].decode(),"STORE=Path('/etc/ssh/operators')","STORE=Path('/slot/view/operators')")
    script=only(script,"STORE==Path('/slot/operators')","STORE==Path('/slot/view/operators')")
    script=only(script,"    if (op not in",r'''    if op == b"stop" and public == b"disk\n":
        if not hmac.compare_digest(line,enroll(secret,nonce,"stop",public)):
            raise ValueError("denied")
        Path("/slot/stop").touch(exist_ok=False)
        print("updated",flush=True)
        return
    if (op not in''')
    script=only(script,'    nonce=os.urandom(32)','    nonce=challenge()')
    script=only(script,'    if op == b"stop"', """    if op in (b"permit",b"withdraw"):
        receive(op,public,line,nonce,secret,enroll,POLICY)
        print("updated",flush=True)
        return
    if op == b"stop" """.rstrip())
    script=(HERE/'permit.py').read_text()+'\nPOLICY='+repr(lease_policy())+'\n'+script
    compile(script,k,'exec')
    replace(ram,k,script.encode())


def build_ram(root,profile,donor,run=None):
    require(profile==STAYS[MODEL.loader] and profile.job==6,"normal only")
    board=root/'board-final'
    rendered=root/'resident'
    server4_thermal.compile_case('board-final',target=rendered)
    require((rendered/'init').read_bytes()==donor['init'][0],'server4 source drift')
    import kernel_pin
    from timing import heat_image
    kernel=heat_image()
    server5_init.render(rendered,profile.seconds,'board')
    server4_thermal.upgrade(rendered)
    server5_modules.modules(root/'kbuild',profile.seconds,module_build=old.kbuild,headers=RO/'kbuild')
    server5_tools.extract(root/'tools',repo=HONEY/'debs-20261224')
    if run is None:
        facts,nonce=seal_short.rehearsal()
        key=bytes(32)
    else:
        post=seal_short.closure(run)
        facts,nonce,key=slot_board.source(run)
        require(post==facts['map_sha256'] and len(nonce)==64 and any(key), 'S3 binding')
    slot_board.compile_board(profile.slot,root,facts,nonce,source_dir=rendered,rehearsal=run is None,working=storage)
    (root/profile.slot).rename(board)
    binary=(board/'init').read_bytes()
    require((b'rehearsal_only' in binary)==(run is None) and
            all(x in binary for x in (b'resume_missing',b'selector_auth',b'operator_auth',b'apt_close',b'trusted_clock')) and
            not any(x in binary for x in (b'server7.cut-spent',b'cut_needs_C',b'cut_unqualified',
                                          b'VM_EXPIRY',b'LAB_TERM',b'lab-secret',b'TICKET_SPENT',b'simulate_late',b'panic-test')), 'profile guard')
    for member in ('server_heat.inc','server_heat.h','watchdog.inc','guardian_prefix.inc','ram_guard.h','server5_health.inc','radio_wire.inc'):
        require(sha(board/member)==sha(rendered/member),'changed '+member)
    keys=root/'keys'
    prev.credentials(keys)
    ram=dict(donor)
    for name in old.s.three.REPLACED:replace(ram,name,(keys/Path(name).name).read_bytes())
    replace(ram,'pc-power/pc_service_power.ko',(root/'kbuild/pc_service_power.ko').read_bytes())
    server5.hostkey(RESCUE)
    require(RESCUE.read_bytes()!=old.HOST.read_bytes(),'rescue key separation')
    server5_root.overlay(ram,rendered,root,RESCUE,b'','board')
    replace(ram,'init',binary)
    ops=old.parse(server5.OPERATORS.read_bytes())
    require(ops and (WORK/'board-client.pub').read_bytes().split()[1] not in ops,'operator key')
    overlay(ram,root,nonce,key,ops)
    import audit, control_test
    audit.image(ram)
    control_test.check(ram)
    require(b'heat-unpack' not in ram['s7/manager'][0] and
            b'station_ssh' not in ram['s7/manager'][0] and
            b'fixture' not in ram['s7/configure'][0],'manager diagnostics present')
    require(ram['slot.key'][0]==key and ram['nonce'][0]==nonce and
            ram['s7/host'][0]==old.HOST.read_bytes() and ram['operator.seed'][0]==ops and
            ram['g0q_ml030.ko'][0]==(OUT/'modules/board.ko').read_bytes() and
            not any(n in ram for n in ('tls-key','test-watchdog','prove-late','fixture-ca')),
            'normal payload')
    require(b'mirror.test' not in ram['s7/configure'][0] and
            b'fixture' not in ram['s7/start'][0] and b'lab ALL=(ALL:ALL)' in ram['s7/configure'][0],
            'provisioner')
    require(hmac.compare_digest(hmac.digest(ram['wifi.key'][0],b'S5 operator list v1\0','sha256'),
                                ram['debian/etc/ssh/enroll'][0]),'station enrollment')
    require(all((keys/'client.key').read_bytes() not in v[0] for v in ram.values()),'private client')
    require(ram['debian/etc/ssh/lab.pub'][0]==(WORK/'board-client.pub').read_bytes() and
            ram['network/modules/brcmfmac.ko']==donor['network/modules/brcmfmac.ko'],'station identity')
    prev.emit(board,ram,(keys/'binding').read_bytes())
    require(sk.unpack((board/'init.cpio.gz').read_bytes())==ram,'archive mismatch')
    packed=board/'init.cpio.zst'
    require(packed.stat().st_size<=24031232,f'check=size value={packed.stat().st_size} limit=24031232')
    shutil.copyfile(kernel,root/'Image')
    require(sha(root/'Image')==kernel_pin.IMAGE,'heat image readback')
    for name in ('dtb','board-client.pub','transport'):shutil.copyfile(WORK/name,root/name)
    shutil.copytree(WORK/'kernel-build',root/'kernel-build')
    shutil.copyfile(kernel.parent/'.config',root/'kernel-build/.config')
    ref=read(old.OUTPUTS/'diskroot-s3/delivery.json')
    from scripts.lab.build_inputs import local_receipt
    ref['lan_identity']=local_receipt(ref['lan_identity'],old.OUTPUTS/'diskroot-s3/lan_identity')
    ref.update(duration=profile.seconds,study=profile.study,storage=STORAGE,
               credentials={k:pin(keys/k) for k in ref['credentials']},wifi_key=pin(keys/'wifi.key'),
               binding=pin(keys/'binding'))
    publish(root/'delivery.json',ref)
    print('RAM verified',profile.slot,packed.stat().st_size,sha(packed),flush=True)


def main():
    os.umask(0o077)
    if os.nice(0)<12:os.nice(12-os.nice(0))
    (OUT/'tmp').mkdir(parents=True,exist_ok=True)
    os.environ.update(TMPDIR=str(OUT/'tmp'),TEMP=str(OUT/'tmp'),TMP=str(OUT/'tmp'))
    tempfile.tempdir=str(OUT/'tmp')
    if len(sys.argv)==3 and sys.argv[1]=='fixture':
        root=Path(sys.argv[2]).resolve(strict=True)
        require(root.parent.parent==old.PRIVATE/'home-server' and root.parent.name.startswith('run-'),'fixture path')
        original=(ROOT/'server5.l1').read_text()
        ram={}
        configuration(ram,root,original,route.addresses(original)[0])
        (root/'s7').mkdir()
        (root/'debian/slot/view').mkdir(parents=True)
        for name,(data,mode,*_) in ram.items():
            if name=='s7/configure':
                data=data.replace(b'deb.debian.org/debian',b'mirror.test')
                data=data.replace(b'Type=oneshot', b'Type=oneshot\nStandardOutput=tty\nStandardError=tty\nTTYPath=/dev/console')
                data+=b'cd ../../..\n/network/busybox cp /fixture-ca root/fixture-ca\n/network/busybox cp /prove-late usr/local/sbin/prove-late\n/network/busybox chmod 0555 usr/local/sbin/prove-late\n'
            if name=='s7/start':
                marker=b'echo SERVER7_READY'
                require(data.count(marker)==1,'start fixture')
                data=data.replace(marker,(HERE/'fixture_tls.sh').read_bytes()+marker)
            (root/name).write_bytes(data)
            (root/name).chmod(mode & 0o7777)
        return
    require(len(sys.argv)==1,'rehearsal only')
    old.check_inputs()
    gate.build(OUT/'modules')
    donor=sk.unpack(gzip.compress(base.unpack_initrd(WORK/'donor.zst'),mtime=0))
    require(hashlib.sha256(donor['network/modules/brcmfmac.ko'][0]).hexdigest()==old.WIFI,'packet ID')
    batch=Path(tempfile.mkdtemp(prefix='profiles-',dir=OUT))
    print(batch,flush=True)
    root=batch/MODEL.loader
    root.mkdir()
    build_ram(root,STAYS[MODEL.loader],donor)


if __name__=='__main__':
    main()
