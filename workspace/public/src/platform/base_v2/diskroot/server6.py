"""Host-only server6 build. Never imports a delivery or operates a phone."""
import argparse
import gzip
import hashlib
import hmac
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import time

import pair_build
import seal_short
import service_vm
import slot_board
import slot_driver
from server_profiles import SERVERS
from s1 import (PRIVATE, WORK, HERE, HONEY, KERNEL, TREE, RO, SD, pair, s, base,
                sk, prev, pin, publish, sha, require, only, kbuild, server4_thermal)
from slot_build import ROOT, SLOTS, PLAN
from s22plus_native_records_v3 import read, verify
import server5, server5_init, server5_modules, server5_root, server5_tools
from server5_keys import parse

OUT=PRIVATE/'server6'
OUTPUTS=PRIVATE/'outputs'
HOST=HONEY/'keys-server/s22'
WIFI='e9cd8e8400850046ae4caf4729a22cab69c3c68f592a4322c02e469bf1d3bd95'
DONOR='ab45e1e91f2f5898de152c24a0b366175fe0dad12f3c9cbe33fed09350e02118'


def check_inputs():
    seal_short.vm_lock()
    seal_short.inputs()
    for f,d in [(WORK/'dtb',TREE),(WORK/'donor.zst',DONOR),
                (WORK/'kernel-build/.config',s.CONFIG),(ROOT/'inventory',PLAN),
                (RO/'kbuild/Module.symvers','68a01894e85e2a5b4b360cdba7b1e77ed6815af8968ea076b7c5087ceb780bcd')]:
        require(sha(f)==d,f'check={f.name} value=changed limit=pinned')
    require((WORK/'kernel-build/include/config/kernel.release').read_text().strip()=='7.2.11-g0q-ram-h0',
            'check=release value=mismatch limit=7.2.11')
    require(HOST.is_file() and not HOST.is_symlink(),'check=host_identity value=missing limit=existing')
    server5.hostkey(HOST)
    sp.run([sys.executable,'-B',HERE/'slot_checks.py'],check=True)


def replace(ram,path,data):
    ram[path]=(data,*ram[path][1:])


def add(ram,path,data,mode=0o100400):
    require(path not in ram,'archive collision '+path)
    ram[path]=(data,mode,0,0,0)


def disk_overlay(ram,client,driver,nonce,key,operators):
    for d in ('debian/slot','s4','s4/empty'):add(ram,d,b'',0o40755)
    for k,b in [('nonce',nonce),('inventory',(ROOT/'inventory').read_bytes()),('l2.uuid',(RO/'uuid').read_bytes()),
                ('l2.gpt',pair()),('sd_mod.ko',(SD/'sd_mod.ko').read_bytes()),('slot.key',key),
                ('operator.seed',operators),('g0q_ml030.ko',driver)]:
        add(ram,k,b)
    add(ram,'debian/slot/status',b'server6 RAM, waiting for storage validation. Reconnect after readiness.\n',0o100644)
    add(ram,'debian/usr/bin/slot-enter',client,0o100555)
    add(ram,'s4/apt',client,0o100555)
    require(ram['l1.nft'][0]==(ROOT/'server5.l1').read_bytes(),'check=firewall value=drift limit=server5')
    nft,files=service_vm.policy(ram['l1.nft'][0].decode())
    replace(ram,'l1.nft',nft)
    replace(ram,'network/station',slot_board.association(ram['network/station'][0]))
    for f,data in files.items():add(ram,'s4/'+f,data,0o100555 if f in ('guard','policy-rc.d') else 0o100444)
    k='debian/etc/ssh/home.conf'
    require(ram[k][0].count(b'/etc/ssh/operators')==2,'operator paths')
    replace(ram,k,ram[k][0].replace(b'/etc/ssh/operators',b'/slot/operators'))
    k='debian/server5_keys.py'
    text=only(ram[k][0].decode(),"STORE=Path('/etc/ssh/operators')","STORE=Path('/slot/operators')")
    compile(text,k,'exec')
    replace(ram,k,text.encode())
    k='debian/etc/profile'
    replace(ram,k,ram[k][0]+br'''
if test -t 0 && test -t 1; then
    cat /slot/status
    /usr/bin/slot-enter
    rc=$?
    if test "$rc" != 125; then exit "$rc"; fi
    echo "RAM rescue. Disk unavailable or a disk shell is already open."
    cat /slot/status
    PS1='lab@s22-RAM:\w\$ '
fi
''')


def make_ram(root,profile,donor,run):
    board=root/'board-final'
    rendered=root/'resident'
    server4_thermal.compile_case('board-final',target=rendered)
    require((rendered/'init').read_bytes()==donor['init'][0],'server4 source drift')
    server5_init.render(rendered,profile.seconds,'board')
    if profile.seconds==21600:
        require(sha(rendered/'init')==slot_board.INIT,'check=server5_init value=mismatch limit=retained')
        image=WORK/'Image'
        require(sha(image)==KERNEL,'check=server5_kernel value=changed limit=pinned')
    else:
        # The six-hour observer is bound to the archived 65 C study.
        image=s.WORK/'Image'
        require(sha(image)==server4_thermal.HEAT_KERNEL,'check=heat_kernel value=changed limit=pinned')
        server4_thermal.upgrade(rendered)
    server5_modules.modules(root/'kbuild',profile.seconds,module_build=kbuild,headers=RO/'kbuild')
    server5_tools.extract(root/'tools',repo=HONEY/'debs-20261224')
    if run:
        facts,nonce,key=slot_board.source(run)
        require(any(key) and len(nonce)==64,'missing production identity')
    else:
        facts,nonce=seal_short.rehearsal()
        key=bytes(32)
    slot_board.compile_board(profile.slot,root,facts,nonce,source_dir=rendered,rehearsal=not run)
    (root/profile.slot).rename(board)
    binary=(board/'init').read_bytes()
    require(all(x in binary for x in (b'first_S3_map',b'operator_auth',b'operator_readback',b'root_sync'))
            and (b'rehearsal_only' in binary)==(run is None),
            'check=storage_worker value=unexpected limit=complete_and_correct_mode')
    for member in ('watchdog.inc','guardian_prefix.inc','ram_guard.h','server5_health.inc','radio_wire.inc'):
        require(sha(board/member)==sha(rendered/member),'changed '+member)
    with tempfile.TemporaryDirectory(dir=OUT,prefix='kmod-') as tmp:
        d=Path(tmp)/profile.slot
        slot_driver.build(profile.slot,False,folder=d)
        mod=d/'driver/g0q_ml030.ko'
        require(sha(mod)==read(slot_driver.SERVICE/'modules.json')[profile.slot],'UFS module changed')
        driver=mod.read_bytes()
    client=root/'slot-enter'
    sp.run(['aarch64-linux-gnu-gcc','-Os','-Wall','-Werror','-static','-s',SLOTS/'client.c','-o',client],check=True)
    sp.run(['file',client],check=True)
    keys=root/'keys'
    prev.credentials(keys)
    ram=dict(donor)
    for name in s.three.REPLACED:replace(ram,name,(keys/Path(name).name).read_bytes())
    replace(ram,'pc-power/pc_service_power.ko',(root/'kbuild/pc_service_power.ko').read_bytes())
    server5_root.overlay(ram,rendered,root,HOST,b'','board')
    replace(ram,'init',(board/'init').read_bytes())
    raw=server5.OPERATORS.read_bytes() if server5.OPERATORS.exists() else b''
    try:ops=parse(raw)
    except ValueError as e:
        raise ValueError(f'check=operator_seed value={len(raw)}_bytes_{e} limit=canonical_server5_list') from e
    disk_overlay(ram,client.read_bytes(),driver,nonce,key,ops)
    require(hmac.compare_digest(hmac.digest(ram['wifi.key'][0],b'S5 operator list v1\0','sha256'),
                                ram['debian/etc/ssh/enroll'][0]),'check=enrollment value=wrong_key limit=station')
    require(all((keys/'client.key').read_bytes() not in v[0] for v in ram.values()),'station private key')
    require(ram['debian/etc/ssh/lab.pub'][0]==(WORK/'board-client.pub').read_bytes() and
            ram['debian/etc/ssh/operators'][0]==b'' and ram['network/modules/brcmfmac.ko']==donor['network/modules/brcmfmac.ko'],
            'check=RAM_identity value=mismatch limit=server5')
    require(not set(ram)&{'s4/retained-nginx','s4/suite','s4/tree.deb','s4/failing.deb'},'fixture')
    prev.emit(board,ram,(keys/'binding').read_bytes())
    require(sk.unpack((board/'init.cpio.gz').read_bytes())==ram,'archive mismatch')
    packed=board/'init.cpio.zst'
    require(packed.stat().st_size<=24031232,f'check=size value={packed.stat().st_size} limit=24031232')
    shutil.copyfile(image,root/'Image')
    for name in ('dtb','board-client.pub','transport'):shutil.copyfile(WORK/name,root/name)
    shutil.copytree(WORK/'kernel-build',root/'kernel-build')
    old=read(OUTPUTS/'diskroot-s3/delivery.json')
    old.update(duration=profile.seconds,study=profile.study,
               credentials={k:pin(keys/k) for k in old['credentials']},wifi_key=pin(keys/'wifi.key'),
               binding=pin(keys/'binding'))
    publish(root/'delivery.json',old)
    print('RAM verified',profile.seconds,packed.stat().st_size,sha(packed),flush=True)
    return facts['map_sha256']


def package(root,name,dest):
    import delivery
    import package_s1
    delivery.READERS=base.SRC/'scripts/revalidation'
    pair_build.pack('write',[],work=root,dest=dest)
    from package_loader import package as wrap
    c=package_s1.dest
    wrap(c/'loader',c/'loader-tests',c/'entry-tests',c/'package')
    delivery.create(root/'board-final',c/'package',dest,SERVERS[name].study)
    result=read(verify(read(dest/'station-fields.json')['station']))
    require(result['study']==SERVERS[name].study and result['duration']==SERVERS[name].seconds,'profile mismatch')


def build(name,run,folder,donor):
    start=time.monotonic()
    profile=SERVERS[name]
    dest=OUTPUTS/name
    require(not os.path.lexists(dest),'check=destination value=exists limit=absent')
    post=make_ram(folder,profile,donor,run)
    seal_short.fresh(seal_short.qualify,folder)
    for level in (1,2,3):
        cmd=read(folder/'carrier/entry-tests'/f'el{level}'/'command.json')['qemu']
        require(cmd.count('-m')==1 and cmd[cmd.index('-m')+1]=='1856M',
                'check=entry_memory value=unexpected limit=1856M')
    if run:require(seal_short.closure(run)==post,'check=S3_recheck value=changed limit=original')
    else:dest=folder/'temporary-reference'
    seal_short.fresh(package,folder,name,dest)
    target=dest if run else folder.parent/('rehearsal-'+name)
    if not run:
        target.mkdir()
        shutil.copyfile(folder/'board-final/init.cpio.zst',target/'init.cpio.zst')
        shutil.copyfile(folder/'kernel-build/.config',target/'.config')
    for f in ('loader','loader-tests','entry-tests','package'):
        shutil.copyfile(folder/'carrier'/f/'result.json',target/(f+'.json'))
    publish(target/'server6.json',dict(profile=name,study=profile.study,seconds=profile.seconds,
            synthetic=not run,activation=False,ap_sha256=sha(dest/'AP.tar.md5') if run else None,
            kernel=sha(folder/'Image'),dtb=TREE,entry_ram_mib=1856,init=sha(folder/'board-final/init'),archive=sha(folder/'board-final/init.cpio.zst'),
            seconds_elapsed=round(time.monotonic()-start,1)))
    print('Sealed' if run else 'REHEARSAL ONLY, no deployable AP',target,flush=True)


def main():
    os.umask(0o077)
    if os.nice(0)<18:os.nice(18-os.nice(0))
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('build','seal'))
    p.add_argument('--profile',choices=SERVERS)
    p.add_argument('--s3-run',type=Path)
    args=p.parse_args()
    require((args.action=='seal')==(args.s3_run is not None) and (args.action=='build' or args.profile),
            'check=mode value=incomplete limit=build_or_seal_with_profile_and_receipt')
    run=args.s3_run.resolve(strict=True) if args.s3_run else None
    OUT.mkdir(exist_ok=True)
    if run:seal_short.closure(run)
    check_inputs()
    donor=sk.unpack(gzip.compress(base.unpack_initrd(WORK/'donor.zst'),mtime=0))
    require(hashlib.sha256(donor['network/modules/brcmfmac.ko'][0]).hexdigest()==WIFI,'packet ID driver')
    batch=Path(tempfile.mkdtemp(prefix='seal-' if run else 'build-',dir=OUT))
    print(batch,flush=True)
    for name in ([args.profile] if args.profile else SERVERS):
        with tempfile.TemporaryDirectory(dir=batch,prefix='work-') as temp:
            build(name,run,Path(temp),donor)


if __name__=='__main__':main()
