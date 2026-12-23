"""Package only the private station inputs. No task, live LAN check or run."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

from build_ro import BOARD, DONOR, LAB, MOD, WORK, sk, require, read, sha

COPY = WORK/'lean'
sys.path.insert(0,str(COPY))
import s22plus_lean as lean
import s22plus_lean_station as peer
from s22plus_native_records_v3 import pin, publish, verify
from device_action_raw_capture_v1 import load_handle, read_stdout
from s22plus_autonomous_inspect_v1 import unpack_boot

DEST = LAB/'workspace/private/outputs/s22plus-l2-ro-30m'
for m in (lean,peer,peer.station,peer.lan):
    require(Path(m.__file__).parent==COPY,'wrong lean reader')


def replay(access, folder, plan, station, mac, *, remeasure=False):
    # Replay the existing address and route captures, never open a host interface.
    for src in COPY.glob('v2-lan-*'):
        shutil.copy2(src,folder/src.name)
    file=folder/'v2-lan-address.capture.json'
    index,seen=peer.lan.address(json.loads(read_stdout(load_handle(file),maximum=262144)),
                                plan,remeasure=remeasure)
    require(seen==mac,'retained LAN identity differs')
    return dict(plan=dict(plan,ifindex=index),station=station,mac=seen,address=pin(file),
                route=pin(folder/'v2-lan-route.capture.json'))


def member(ap, boot):
    with lean._pin(ap,'candidate') as pinned:
        return lean._check_boot(pinned,boot)


def check(fields):
    value=read(verify(fields['station']))
    require(value['member']==member(fields['ap'],fields['boot_sha256']), 'wrong member')
    with tempfile.TemporaryDirectory(dir=WORK) as tmp, patch.object(peer.lan,'observe',replay):
        view=peer.Station(LAB,fields,Path(tmp))
        require(view.value==value,'unexpected station')
        for change in [dict(return_seconds=fields['return_seconds']-1),
                       dict(boot_sha256='0'*64),dict(acm_serial='')]:
            try:
                peer.Station(LAB,fields|change,Path(tmp))
            except ValueError:
                continue
            raise ValueError('station accepted changed binding')
    print('lean BOOT/member and offline station PASS, three negative controls')


def create(dest):
    old=read(WORK/'delivery.json')
    require(sha(WORK/'delivery.json')=='de62bca04db72530bc3b40c8d9f354d675a8a0a1c5eff1adc0146ec57d6dc648',
            'unexpected station baseline')
    record=read(WORK/'carrier/package/result.json')['copies'][0]
    dest.mkdir(mode=0o700,parents=True)
    def copy(item,name,limit=2<<20):
        shutil.copyfile(verify(item,maximum=limit),dest/name)
        return pin(dest/name,maximum=limit)
    v={k:old[k] for k in ('network','lan_plan','port','control_port','acm','variant','duration','schema')}
    v['study']='BV2-L2-RO-30M'
    v['ap']=copy(record['ap'],'AP.tar.md5',128<<20)
    v['boot']=copy(record['boot'],'boot.img',128<<20)
    v['member']=member(v['ap'],v['boot']['sha256'])
    blob=unpack_boot((dest/'AP.tar.md5').read_bytes())['kernel']
    for f in (WORK/'kernel',WORK/'dtb',BOARD/'init.cpio.gz'):
        require(blob.count(f.read_bytes())==1,'embedded payload mismatch')
    ram=sk.unpack((BOARD/'init.cpio.gz').read_bytes())
    baseline=sk.unpack((DONOR/'station/init.cpio.gz').read_bytes())
    require(set(ram)-set(baseline)=={'g0q_ml030.ko','l2.gpt','l2.uuid'} and
            all(ram[k]==row for k,row in baseline.items() if k!='init') and
            ram['init'][0]==(BOARD/'init').read_bytes() and
            ram['g0q_ml030.ko'][0]==(MOD/'g0q_ml030.ko').read_bytes(),'board member drift')
    for k in ('lan_identity','wifi_key','binding'):
        v[k]=copy(old[k],k)
    v['credentials']={k:copy(ref,k) for k,ref in old['credentials'].items()}
    for k in ('server.crt','client.crt','binding'):
        require((dest/k).read_bytes()==ram['identity/'+k][0],'station identity drift')
    require((dest/'wifi_key').read_bytes()==ram['wifi.key'][0],'station key drift')
    fields=dict(ap=v['ap'],boot_sha256=v['boot']['sha256'],acm_serial=v['network']['serial'],
                station=publish(dest/'delivery.json',v),return_seconds=v['duration']+peer.RETURN_MARGIN)
    check(fields)
    publish(dest/'station-fields.json',fields)
    for item in (v['ap'],v['boot'],v['member'],fields['station']):
        print(item['size'],item['sha256'])


if __name__=='__main__':
    os.umask(0o077)
    if DEST.exists():
        check(read(DEST/'station-fields.json'))
    else:
        create(DEST)
