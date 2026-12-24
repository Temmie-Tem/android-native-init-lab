"""Use the exact CT1 board Image and regenerate only the separate VM kernel."""
from pathlib import Path
import json
import shutil
import subprocess as sp
import sys

src=Path(__file__).resolve().parent
sys.path.insert(0,str(src.parent/'ct1'))
from ct1 import b,r,p,c,base,server,flags,pins,prepare
from loader.container import parse_ap_tar_md5,split_boot
from overlay import read

old=Path(sys.argv[2]).resolve()
record=json.loads((old/'build-receipt.json').read_text())
def retained():
    ap=old/'packaged/AP.tar.md5'
    assert r.sha(ap)=='b28b5907d5ddf7f11f8460ce50d1ce6a66c6805c8f90c5046f90354ceba6ad46'
    _,member=parse_ap_tar_md5(ap.read_bytes())
    assert r.sha(p/'input/lz4')=='4be960d6f6b0d7ef69e01a9e1a056591c17b8687e9851db128018b2ac5f01da0'
    boot=sp.check_output([p/'input/lz4','-dq','-c'],input=member)
    assert r.hashlib.sha256(boot).hexdigest()=='02fe2cd6a3b32385c83990a0c40eaa60c7883593360f1a16928767a18cf64705'
    _,loader,rd,_=split_boot(boot)
    assert r.hashlib.sha256(rd).hexdigest()==record['candidate/initrd.gz']['sha256']
    return loader,rd

if __name__=='__main__':
    loader,rd=retained()
    (p/'ct1.zst').write_bytes(rd)
    data=dict(read(sp.check_output(['zstd','-dc'],input=rd)))
    print('CT1 CA bundle certificates',data['seed/etc/ssl/certs/ca-certificates.crt'][0].count(b'BEGIN CERTIFICATE'),
          'default links',sum(name.startswith('seed/usr/lib/ssl/') for name in data),
          'CAInfo',b'CAInfo' in data['seed/etc/apt/apt.conf'][0])
    prepare()
    # The kernel embeds the original two IPv4 peers. Keep that isolated pair,
    # with fresh MACs, fresh boot identity and fresh SSH keys.
    link=(old/'link.env').read_text().splitlines()[:2]+(p/'link.env').read_text().splitlines()[2:]
    (p/'link.env').write_text(''.join(line+'\n' for line in link))
    r.old=r.unpack((r.station/'station.cpio').read_bytes())
    r.identity()
    shutil.copyfile(c/'peers.h',b.src/'init/peers.h')
    assert data['etc/lan-pc'][0].strip()==r.old['etc/station.pc'][0].strip()
    for mode in ('board','model'):
        shutil.copyfile(old/f'o1b-{mode}.config',p/f'o1b-{mode}.config')
    rel='obj-board/arch/arm64/boot/Image'
    path=p/rel
    path.parent.mkdir(parents=True)
    path.write_bytes(loader[-record[rel]['bytes']:])
    assert r.sha(path)=='e7c0dbe18fa254a20980e87cfd47672002ff373adcbb5955364445983206bb65'
    for name in ['.config','System.map']:
        shutil.copyfile(old/'obj-board'/name,p/'obj-board'/name)
    assert r.sha(p/'obj-board/.config')==pins['board']
    (c/'kernel-build').symlink_to('../obj-board')
    assert r.sha(c/'board.dtb')==record['candidate/board.dtb']['sha256']
    print('retained Image, peers, DT and config passed')
    b.apply(base/'patches/05-fixture.patch')
    b.apply(server/'04-guest.patch')
    b.kernel('model',flags=flags,pins=pins)
    print('model sha256',r.sha(p/'obj-model/arch/arm64/boot/Image'))
