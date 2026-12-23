"""Make the private import directory. Replay saved LAN evidence only."""
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
from unittest.mock import patch

from build_armed import BASE, KERNEL, OLD, UFS, WORK, payload, require, ro, sha, sk
from s22plus_native_records_v3 import pin, publish, read, verify
from device_action_raw_capture_v1 import load_handle, read_stdout
from s22plus_autonomous_inspect_v1 import unpack_boot
import s22plus_lean as lean
import s22plus_lean_station as peer

OUT=WORK.parent/'outputs/s22plus-l2-armed-30m'
ACTIVE=ro.LAB.parent/'android-native-init-lab'
DONOR=ACTIVE/'workspace/private/outputs/s22plus-lean-images/armed'
LIMIT=128<<20


def replay(access,folder,plan,station,mac,*,remeasure=False):
    for src in (OLD/'lean').glob('v2-lan-*'):
        shutil.copy2(src,folder/src.name)
    capture=folder/'v2-lan-address.capture.json'
    index,seen=peer.lan.address(json.loads(read_stdout(load_handle(capture),maximum=262144)),
                                plan,remeasure=remeasure)
    require(seen==mac,'LAN identity')
    return dict(plan=dict(plan,ifindex=index),station=station,mac=seen,address=pin(capture),
                route=pin(folder/'v2-lan-route.capture.json'))


def check(fields):
    for module in (lean,peer,peer.station,peer.lan):
        source=Path(module.__file__)
        require(sha(source)==sha(ACTIVE/source.relative_to(ro.LAB)),'reader changed')
    value=read(verify(fields['station']))
    require(value['study']==peer.station.ARMED_STUDY and value['duration']==1800,'finish mode')
    for ref in value['export'].values():
        verify(ref)
    with lean._pin(fields['ap'],'candidate') as ap:
        require(value['member']==lean._check_boot(ap,fields['boot_sha256']),'BOOT member')
    with tempfile.TemporaryDirectory(dir=WORK) as tmp, patch.object(peer.lan,'observe',replay):
        view=peer.Station(ro.LAB,fields,Path(tmp))
        view.preflight()
        for change in [dict(return_seconds=1800+peer.RETURN_MARGIN-1),
                       dict(boot_sha256='0'*64),dict(acm_serial='')]:
            try:
                peer.Station(ro.LAB,fields|change,Path(tmp))
            except ValueError:
                continue
            raise ValueError('station accepted changed binding')
    print('lean BOOT/member, offline station preflight, armed finish and three refusals PASS')


def create():
    require(sha(DONOR/'delivery.json')=='8d93095524f781e07910b5e46ef957ec80e761fdd6d1bddc269fb73859df07f6'
            and sha(DONOR/'initramfs')==BASE,'armed donor')
    original=read(DONOR/'delivery.json')
    record=read(WORK/'carrier/package/result.json')['copies'][0]
    b=WORK/'board'
    img=unpack_boot(verify(record['ap'],maximum=LIMIT).read_bytes())
    require(img['image_sha256']==record['boot']['sha256'] and sha(ro.WORK/'kernel')==KERNEL and
            all(img['kernel'].count(path.read_bytes())==1 for path in
                (b/'init.cpio.zst',ro.WORK/'kernel',ro.WORK/'dtb')),'embedded runtime')
    require(sp.check_output(['zstd','-dc',b/'init.cpio.zst'])==
            gzip.decompress((b/'init.cpio.gz').read_bytes()),'cpio roundtrip')
    ram=sk.unpack((b/'init.cpio.gz').read_bytes())
    base=sk.unpack((DONOR/'initramfs').read_bytes())
    extras=payload(WORK/'keys','listen',WORK)
    require(set(ram)==set(base)|set(extras)|{'l2.gpt','l2.uuid','g0q_ml030.ko'} and
            all(ram[k]==v for k,v in extras.items()) and
            {k for k in base if ram[k]!=base[k]}=={'init','l1.nft','identity/binding','wifi.key'} and
            ram['init'][0]==(b/'init').read_bytes() and sha(ro.MOD/'g0q_ml030.ko')==UFS and
            ram['g0q_ml030.ko'][0]==(ro.MOD/'g0q_ml030.ko').read_bytes(),'cpio delta')
    OUT.mkdir(mode=0o700)
    def copy(path,name,maximum=2<<20):
        shutil.copyfile(path,OUT/name)
        return pin(OUT/name,maximum=maximum)
    value={k:original[k] for k in ('network','lan_plan','port','control_port','acm','variant',
                                    'study','schema','duration')}
    for key,name in [('ap','AP.tar.md5'),('boot','boot.img')]:
        value[key]=copy(verify(record[key],maximum=LIMIT),name,LIMIT)
    with lean._pin(value['ap'],'candidate') as ap:
        value['member']=lean._check_boot(ap,value['boot']['sha256'])
    value['lan_identity']=copy(verify(original['lan_identity']),'lan_identity')
    value['credentials']={k:copy(verify(ref),k) for k,ref in original['credentials'].items()}
    value['binding']=copy(WORK/'keys/binding','binding')
    value['wifi_key']=copy(WORK/'keys/wifi.key','wifi_key')
    value['export']={k:copy(WORK/'keys'/k,'export-'+k) for k in ('client.crt','server.crt','client.key')}
    for key,path in [('binding','identity/binding'),('wifi_key','wifi.key'),
                     ('server.crt','identity/server.crt'),('client.crt','identity/client.crt')]:
        require((OUT/key).read_bytes()==ram[path][0],'station identity drift')
    fields=dict(station=publish(OUT/'delivery.json',value),ap=value['ap'],boot_sha256=value['boot']['sha256'],
                acm_serial=value['network']['serial'],return_seconds=3400)
    check(fields)
    publish(OUT/'station-fields.json',fields)
    for ref in (value['ap'],value['member'],value['boot'],fields['station']):
        print(ref['size'],ref['sha256'])


if __name__=='__main__':
    os.umask(0o077)
    create()
