"""Create the private BV21 inputs and check them offline with the lean reader.
No target/grant, session selection, live LAN lookup, device or transport call.
"""
import json
import gzip
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

from ram_build import INITRD, ARMED, unpack_initrd, LAB, MAIN, WORK, sk, read, sha, require
from s22plus_native_records_v3 import pin, publish, verify

LEAN = WORK/'lean'
READERS = MAIN/'workspace/public/src/scripts/revalidation'
CAPTURES = (MAIN/'workspace/private/outputs/s22plus-bv2-early-fsa-attended-h0-20261221-1'
            '/task-1/operation-0001/io-preflight')


def prepare_reader():
    LEAN.mkdir(mode=0o700,exist_ok=True)
    for name in ('lean_boot','s22plus_lean','s22plus_lean_station','s22plus_early_station_v1',
                 's22plus_v2_attended_registry','s22plus_soak12h_owner_v1'):
        path=READERS/f'{name}.py'
        if not (LEAN/path.name).exists():
            shutil.copyfile(path,LEAN/path.name)
        require(sha(LEAN/path.name)==sha(path),'lean reader changed')


def reader():
    prepare_reader()
    sys.path.insert(0,str(LEAN))
    import s22plus_lean as lean
    import s22plus_lean_station as peer
    for module in (lean,peer,peer.station,peer.lan):
        require(Path(module.__file__).parent==LEAN,'wrong lean reader')
    return lean,peer


def replay(access, folder, plan, peer, mac, *, remeasure=False):
    """Only substitute the two live inputs. Use retained raw output and its reader."""
    from s22plus_lean_station import lan
    from device_action_raw_capture_v1 import load_handle, read_stdout
    for f in CAPTURES.glob('v2-lan-*'):
        shutil.copy2(f,folder/f.name)
    address=folder/'v2-lan-address.capture.json'
    index,seen=lan.address(json.loads(read_stdout(load_handle(address),maximum=262144)),
                           plan,remeasure=remeasure)
    require(seen==mac,'LAN identity differs')
    return dict(plan=dict(plan,ifindex=index),station=peer,mac=seen,address=pin(address),
                route=pin(folder/'v2-lan-route.capture.json'))


def check(fields):
    lean,peer=reader()
    with lean._pin(fields['ap'],'candidate') as ap:
        member=lean._check_boot(ap,fields['boot_sha256'])
    require(read(verify(fields['station']))['member']==member,'wrong BOOT member')
    with tempfile.TemporaryDirectory(dir=WORK) as scratch, patch.object(peer.lan,'observe',replay):
        folder=Path(scratch)
        view=peer.Station(LAB,fields,folder)
        view.preflight()
        for change in [dict(return_seconds=view.value['duration']+peer.RETURN_MARGIN-1),
                       dict(boot_sha256='0'*64),dict(acm_serial='')]:
            try:
                peer.Station(LAB,fields|change,folder)
            except ValueError:
                continue
            raise ValueError('lean accepted changed delivery')
    return member


def create(board, package, dest, study='BV2-RAM-SYSTEMD-30M', *, storage=None):
    lean,peer=reader()
    dest.mkdir(mode=0o700)
    old=read(WORK/'delivery.json')
    record=read(package/'result.json')['copies'][0]

    def copy(path,name,maximum=2<<20):
        shutil.copyfile(path,dest/name)
        return pin(dest/name,maximum=maximum)

    ap=copy(verify(record['ap'],maximum=128<<20),'AP.tar.md5',128<<20)
    boot=copy(verify(record['boot'],maximum=128<<20),'boot.img',128<<20)
    # Bind the final archive and kernel to the actual bytes inside the sole member.
    from s22plus_autonomous_inspect_v1 import unpack_boot
    blob=unpack_boot((dest/'AP.tar.md5').read_bytes())['kernel']
    for file in (board/INITRD, WORK/'Image', WORK/'dtb'):
        require(blob.count(file.read_bytes())==1,'embedded member mismatch')
    require(unpack_initrd(board/INITRD)==gzip.decompress((board/'init.cpio.gz').read_bytes()),'embedded cpio')
    ram=sk.unpack((board/'init.cpio.gz').read_bytes())
    require(ram['init'][0]==(board/'init').read_bytes() and 'identity/client.key' not in ram
            and 'hostkey' not in ram and ram['debian/etc/ssh/lab.pub'][0]==(WORK/'board-client.pub').read_bytes(),
            'unexpected identity or init')
    value={k:old[k] for k in ('network','lan_plan','port','control_port','acm','variant','duration','schema')}
    for k in ('lan_identity','wifi_key'):
        value[k]=copy(verify(old[k]),k)
    require(verify(value['wifi_key']).read_bytes()==ram['wifi.key'][0],'different station key')
    value['credentials']={k:copy(verify(item),k) for k,item in old['credentials'].items()}
    for k in ('server.crt','client.crt'):
        require(verify(value['credentials'][k]).read_bytes()==ram['identity/'+k][0],'TLS certificate')
    (dest/'binding').write_bytes(ram['identity/binding'][0])
    with lean._pin(ap,'candidate') as candidate:
        member=lean._check_boot(candidate,boot['sha256'])
    value.update(study=study,ap=ap,boot=boot,member=member,binding=pin(dest/'binding'))
    if storage is not None:
        require(storage==old['storage'],'changed storage declaration')
        value['storage']=storage
    delivery=publish(dest/'delivery.json',value)
    fields=dict(ap=ap,boot_sha256=boot['sha256'],acm_serial=value['network']['serial'],
                station=delivery,return_seconds=value['duration']+max(1600 if ARMED else 0,peer.RETURN_MARGIN))
    if storage is not None:fields["storage"]=storage
    member=check(fields)
    publish(dest/'station-fields.json',fields)
    print('lean AP and station replay PASS',member['name'],fields['return_seconds'])
    for p in (ap,boot,delivery):
        print(Path(p['path']).name,p['size'],p['sha256'])


if __name__=='__main__':
    os.umask(0o077)
    outputs=LAB/'workspace/private/outputs'
    if ARMED:
        from armed import armed_finish
        create(WORK/'board-final',WORK/'carrier/package',
               outputs/'s22plus-resident-armed-ram30-20261223',armed_finish.STUDY)
    else:
        create(WORK/'board-final',WORK/'carrier/package',outputs/'s22plus-resident-ram30-20261223')
