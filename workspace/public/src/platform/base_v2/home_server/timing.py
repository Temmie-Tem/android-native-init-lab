"""Prepare the existing server4/5 diskless timing runners from pinned local inputs."""
import gzip
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'diskroot'))
import server6 as old
from server6 import (server4_thermal, server5, server5_tools, server5_init,
                     server5_root, base, sk, require, sha, HONEY, WORK, only)
import delivery
import honey_ram


def heat_image():
    import kernel_pin
    image=old.PRIVATE/'server7-image/leased-kernel/Image'
    require(sha(image)==kernel_pin.IMAGE and sha(image.parent/'.config')==kernel_pin.CONFIG,
            'leased heat kernel pin')
    return image


def original_image():
    source=old.PRIVATE.parents[2]/'android-native-init-lab-superspeed/workspace/private/server6'
    kernel=server4_thermal.HEAT_KERNEL
    image=next((p for p in source.glob('build-*/rehearsal-server6-short/Image')
                if p.resolve()==p and sha(p)==kernel),None)
    require(image and sha(image.parent/'.config')==old.s.CONFIG and
            sha(image.parent/'dtb')==old.TREE,'check=heat_kernel measured=unbound limit=shared')
    return image


def build(which):
    out=old.PRIVATE/'scratch'/which
    out.mkdir(exist_ok=True)
    delivery.LEAN=out/'lean'
    delivery.READERS=base.SRC/'scripts/revalidation'
    delivery.prepare_reader()
    shutil.copyfile(original_image(),out/'Image')
    src=old.s.ARM/('vm-blocked' if which=='server4' else 'vm-final')
    shutil.copyfile(old.s.ARM/'vm-client',out/'vm-client')
    short=which=='server4'
    fixture=old.prev.SHORT if short else old.s.first.INPUT['vm']
    require(sha(src/old.s.INITRD)==fixture,'changed VM image')
    require(sha(WORK/'donor.zst')==old.DONOR,'server4 payload')
    blob=(src/'init.cpio.gz').read_bytes()
    require(base.unpack_initrd(src/old.s.INITRD)==gzip.decompress(blob),'VM donor bytes')
    vm=sk.unpack(blob)
    board=sk.unpack(gzip.compress(base.unpack_initrd(WORK/'donor.zst'),mtime=0))
    # server3.build checks that the only Debian differences between the
    # board and VM are the three journal targets. Keep all VM identities.
    for path in ('debian/keys.sh','debian/etc/ssh/lab.pub','debian/probe.sh'):
        require(vm[path]==board[path],'VM identity drift '+path)
    for path,entry in board.items():
        if path.startswith('debian/'):
            vm[path]=entry
    for unit in ('http','ssh','keys'):
        name='debian/'+old.s.first.U+'resident-'+unit+'.service'
        data,*meta=vm[name]
        vm[name]=(data.replace(b'StandardError=journal',b'StandardError=tty\nTTYPath=/dev/ttyAMA0'),*meta)
    wifi='network/modules/brcmfmac.ko'
    vm[wifi]=board[wifi]
    rules,*meta=vm['l1.nft']
    rules=honey_ram.firewall(rules.decode(),src)
    rules=only(rules,'udp sport { 48479, 123 }','udp sport 48479')
    ntp,=[line for line in rules.splitlines(True) if 'udp dport 123 ' in line]
    vm['l1.nft']=(only(rules,ntp,'').encode(),*meta)
    if not short:
        server5.hostkey(out/'model/host')
        server5.hostkey(out/'model/operator')
        if not (out/'tools').exists():server5_tools.extract(out/'tools',repo=HONEY/'debs-20261224')
        if not (out/'kbuild').exists():
            old.server5_modules.modules(out/'kbuild',300,module_build=old.kbuild,headers=old.RO/'kbuild')
    for case in (['short'] if short else ['floor','short']):
        dst=out/('capped/vm-'+case)
        server4_thermal.compile_case('vm-short' if short else 'vm-long',target=dst,current=True)
        shutil.copytree(src/'keys',dst/'keys')
        stamp=os.urandom(32)
        (dst/'keys/binding').write_bytes(stamp)
        ram=dict(vm)
        ram['identity/binding']=(stamp,*ram['identity/binding'][1:])
        if not short:
            server5_init.render(dst,300,case)
            pub=(out/'model/operator.pub').read_bytes() if case=='floor' else b''
            server5_root.overlay(ram,dst,out,out/'model/host',old.parse(pub),case)
        ram['init']=((dst/'init').read_bytes(),*ram['init'][1:])
        raw=gzip.decompress(sk.archive(ram))
        initrd=dst/old.s.INITRD
        initrd.write_bytes(sp.check_output(['zstd','-T1','-6','-c'],input=raw))
        require(base.unpack_initrd(initrd)==raw and ram['wifi.key'][0]==(dst/'keys/wifi.key').read_bytes(),
                'timing VM archive')
        (dst/'public.sha256').write_text(sha(initrd))
        print('Prepared',which,case,sha(initrd),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['kernel']:
        print(heat_image())
        sys.exit(0)
    require(sys.argv[1:] in (['server4'],['server5']),'expected timing suite')
    tempfile.tempdir=str(old.PRIVATE/'server7-image/tmp')
    Path(tempfile.tempdir).mkdir(exist_ok=True,parents=True)
    os.environ.update(TMPDIR=tempfile.tempdir,TMP=tempfile.tempdir,TEMP=tempfile.tempdir)
    build(sys.argv[1])
