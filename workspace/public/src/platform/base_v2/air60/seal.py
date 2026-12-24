"""Use the production AP checker but publish no live task, station or grant."""
import gzip
import shutil

import server5
from ram_build import WORK, INITRD, unpack_initrd, read, require, sk, sha
from s22plus_native_records_v3 import pin, publish, verify


def pack():
    import package
    import delivery
    from s22plus_autonomous_inspect_v1 import unpack_boot

    cap=128<<20
    board=WORK/'capped/board-final'
    built=read(WORK/'built.json')
    require(built==dict(seconds=3600,init=sha(board/'init'),archive=sha(board/INITRD)),'input mismatch')
    if not (WORK/'carrier/package').exists():
        package.pack()
    lean,_=delivery.reader()
    record=read(WORK/'carrier/package/result.json')['copies'][0]
    ap=verify(record['ap'],maximum=cap)
    boot=verify(record['boot'],maximum=cap)
    with lean._pin(record['ap'],'candidate') as candidate:
        member=lean._check_boot(candidate,sha(boot))
    blob=unpack_boot(ap.read_bytes())['kernel']
    for file in (board/INITRD,WORK/'Image',WORK/'dtb'):
        require(blob.count(file.read_bytes())==1,'embedded member mismatch')
    archive=(board/'init.cpio.gz').read_bytes()
    require(unpack_initrd(board/INITRD)==gzip.decompress(archive),'cpio mismatch')
    ram=sk.unpack(archive)
    for path,obj in [('init',board/'init'),('wifi.key',WORK/'station/wifi.key'),
                     ('identity/binding',WORK/'station/binding'),
                     ('debian/etc/ssh/lab.pub',WORK/'board-client.pub'),
                     ('debian/etc/ssh/host.pub',server5.HOST.with_suffix('.pub')),
                     ('pc-power/pc_service_power.ko',WORK/'kbuild/pc_service_power.ko')]:
        require(ram[path][0]==obj.read_bytes(),'embedded object changed')
    require(not set(ram).intersection({'transport','identity/client.key','l1-time','setup','diag'})
            and b'usb0' not in ram['l1.nft'][0] and b'AIR_INJECTED_EXIT' not in blob
            and b'AIR_INJECTED_EXIT' not in ram['debian/etc/systemd/system/honey-app.service'][0]
            and b'# CONFIG_SCSI_UFSHCD is not set' in (WORK/'kernel-build/.config').read_bytes(),
            'unexpected guest path')
    prior=read(WORK/'delivery.json')
    require(ram['wifi.key'][0]!=verify(read(server5.SOURCE/'delivery.json')['wifi_key']).read_bytes(),
            'reused witness')
    dest=server5.DEST
    dest.mkdir(mode=0o700)
    def copy(name,src):
        shutil.copyfile(src,dest/name)
        require(sha(src)==sha(dest/name),'copy mismatch')
        return pin(dest/name,maximum=cap)
    info=dict(study='AIR60-H0',status='HOLD',duration=3600,member=member,
              archive=built,ap=copy('AP.tar.md5',ap),boot=copy('boot.img',boot),
              key=copy('wifi_key',WORK/'station/wifi.key'),binding=copy('binding',WORK/'station/binding'),
              public=copy('host.pub',server5.HOST.with_suffix('.pub')),plan=prior['lan_plan'],
              control_port=prior['control_port'],operators=len(ram['debian/etc/ssh/operators'][0].splitlines()))
    publish(dest/'h0.json',info)
    print('H0 single-member BOOT plus embedded payload checks PASS')
    print('AP',info['ap']['size'],info['ap']['sha256'],'BOOT',info['boot']['size'],info['boot']['sha256'])
    print('operators',info['operators'])
