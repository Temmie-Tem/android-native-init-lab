"""Station-specific additions to the retained USB SSH AP/BOOT and key checks."""
from pathlib import Path
import hashlib,ipaddress,json,sys,stat,subprocess as sp,gzip
from build_station import PINS,BOARD,X,recipe,read,local_adapter,base
from build_uniloader_android import split_boot
from build_tlmm_flush_h0 import table

extra=set('''bin/iw bin/lease bin/stage bin/wifi bin/wpa_cli bin/wpa_supplicant etc/station.conf etc/station.pc
lib/firmware/brcm/brcmfmac4375-pcie.bin lib/firmware/brcm/brcmfmac4375-pcie.clm_blob
lib/firmware/brcm/brcmfmac4375-pcie.samsung,y2q-CS01_semco_b1.txt lib/firmware/regulatory.db
lib/libcap.so.2 lib/libcrypto.so.3 lib/libdbus-1.so.3 lib/libm.so.6 lib/libnl-3.so.200
lib/libnl-genl-3.so.200 lib/libnl-route-3.so.200 lib/libpcsclite.so.1 lib/libreadline.so.8
lib/libssl.so.3 lib/libsystemd.so.0 lib/libtinfo.so.6 lib/libzstd.so.1'''.split())

def audit(d,c,z):
    assert __debug__ and d.parent==base.loader.PRIVATE/'analysis'
    # The variant retains the AP shape, AVB checks and exact key inventory.
    mod=local_adapter(X/'audit.py','c42936152ee401fa5e405347e05eaa1e459a144e9b1bc8ddf606b4a9e0293499',[
        ('"s20plus-y2q-usb-ssh-"','"s20plus-y2q-7-station2-"'),
        ('len(entries) == 39','len(entries) == 83'),
        ('"init", "bin/dropbear",','*extra, "init", "bin/dropbear",'),
        ('<= 4 << 20','<= 12 << 20')],dict(extra=extra))
    mod.BASE,mod.PINS,mod.BOARD,mod.archive=z,PINS,BOARD,recipe(d,c).archive
    result=mod.check(d)
    t=d/'candidate'
    entries=mod.unpack(gzip.decompress((t/'initrd.gz').read_bytes()))
    assert entries['tmp'][:3]==(stat.S_IFDIR|0o755,0,0)
    for name in ['etc/station.conf','etc/station.pc',*(x for x in extra if x.startswith('lib/firmware/'))]:
        assert entries[name][:3]==(stat.S_IFREG|0o600,0,0)
    assert entries['etc/station.conf'][3]==(t/'ramfs/station.conf').read_bytes()
    plan=Path((d/'pc-source').read_text()).resolve(strict=True)
    host=ipaddress.IPv4Interface(json.loads(plan.read_bytes())['lan_plan']['host'])
    assert entries['etc/station.pc'][3]==str(host.ip).encode()==(t/'ramfs/station.pc').read_bytes()
    assert entries['bin/stage'][3]==(Path(__file__).parent/'stage').read_bytes()
    assert entries['bin/wifi'][3]==(t/'ramfs/wifi').read_bytes()
    assert (t/'return.h').read_bytes()==(z/'candidate/return.h').read_bytes()
    pair=json.loads((d/'packaged/pair.json').read_bytes())
    assert mod.sha(Path(pair['archives']['rollback']['ap']['path']))==pair['archives']['rollback']['ap']['sha256']
    for donor in (c,z):
        old=json.loads((donor/'packaged/pair.json').read_bytes())
        assert pair['nonce']!=old['nonce']
        rollback=old['archives']['rollback']
        assert mod.sha(Path(rollback['ap']['path']))==rollback['ap']['sha256']
        # The run-4 package lives in its original worktree. Compare every
        # other field and both actual archives at their respective paths.
        rollback['ap']['path']=pair['archives']['rollback']['ap']['path']
        assert pair['archives']['rollback']==rollback
        assert split_boot((d/'packaged/boot.img').read_bytes())[3]==split_boot((donor/'packaged/boot.img').read_bytes())[3]
    k=t/'kernel-build'
    image=(k/'arch/arm64/boot/Image').read_bytes()
    order,syms=table(k,image)
    stage=json.loads((t/'stage.json').read_bytes())
    assert stage['nonce']==pair['nonce'] and order==stage['initcalls']
    assert syms['_end']-syms['_text']==PINS['board'][2]
    offset=syms['y2q_nonce']-syms['_text']
    assert image[offset:offset+16]==bytes.fromhex(pair['nonce'])
    assert mod.sha(t/'ramfs/init')==stage['init_elf']
    for name in ('y2q_reprobe','y2q_switch_level','qmp_pcie_probe','qcom_pcie_probe','station_store','y2q_radio_state','brcmf_pcie_probe',
                 'y2q_download_store','acm_bind','ncm_bind','y2q_station_spent','y2q_sid_ok','temp_show'):
        assert not syms['__init_begin']<=syms[name]<syms['__init_end']
    for text in (b'model_dma=',b'lab,zero-replies',b'lab,station-hang',b'Y2Q_MODEL',b'dummy_hcd',b'y2q_rc0'):
        assert text not in image
    (d/'final-audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print('AP, BOOT, rollback, archive modes, keys, board, configs, Image and witness binding passed')

if __name__=='__main__':
    audit(*(Path(x).resolve() for x in sys.argv[1:]))
