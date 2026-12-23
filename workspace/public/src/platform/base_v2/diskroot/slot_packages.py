"""Offline use of the retained signed Debian arm64 index and its available pool."""
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import subprocess as sp
from service_vm import HONEY,MAIN,ROOT,SLOTS,require
STORE=ROOT.parent/'diskroot5'
POOL=HONEY/'debs-20261224'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def index():
    release=POOL/'InRelease'
    require(sha(release.read_bytes())=='bfacad4ca61899ce20d4a0d439f29339f66541561b67506364efb88e27dee870','changed release')
    sp.run(['gpgv','--keyring','/usr/share/keyrings/debian-archive-keyring.gpg',release],
           stdout=sp.DEVNULL,stderr=sp.DEVNULL,check=True)
    data=(POOL/'Packages.xz').read_bytes()
    require(re.search(r'^ '+sha(data)+r' +'+str(len(data))+r' main/binary-arm64/Packages.xz$',
                      release.read_text(),re.M),'signed index')
    return data


def available():
    cached={}
    for root,pattern in [(POOL,'*.deb'),(MAIN/'analysis','s22plus-*/*/*.deb'),
              (MAIN/'analysis','s22plus-*/**/*.deb'),(MAIN/'outputs','s22plus-resident-m4-apt*/ram/fixture/tree.deb'),
              (MAIN/'outputs','s22plus-debian-bootstrap-*/rootfs-d/debs/*.deb'),
              (MAIN/'outputs','s22plus-debian-initramfs-*/packages-complete/*.deb')]:
        for p in root.glob(pattern):
            if not p.is_file() or p.is_symlink() or p.stat().st_size>15000000:continue
            cached.setdefault(sha(p.read_bytes()),p)
    files={}
    for para in lzma.decompress(index()).split(b'\n\n'):
        d=re.search(b'^SHA256: ([a-f0-9]+)$',para,re.M)
        if not d or not (p:=cached.get(d[1].decode())):continue
        entry=dict(x.split(': ',1) for x in para.decode().splitlines() if ': ' in x and x[0]!=' ')
        files[entry['Package']]=[entry['Filename'],str(p),d[1].decode()]
    STORE.mkdir(exist_ok=True)
    (STORE/'pool.json').write_text(json.dumps(files))
    print('local signed pool',len(files))


def mirror():
    data=index()
    files={'dists/trixie/InRelease':(POOL/'InRelease').read_bytes(),
           'dists/trixie/main/binary-arm64/Packages.xz':data,
           'dists/trixie/main/binary-arm64/by-hash/SHA256/'+sha(data):data}
    db=json.loads((STORE/'pool.json').read_text())
    for pkg,(dest,src,digest) in db.items():
        if pkg.startswith(('linux-','initramfs-','dracut-')):continue
        require(dest.startswith('pool/main/') and '..' not in dest and Path(src).is_file(),'pool path')
        blob=Path(src).read_bytes()
        require(sha(blob)==digest,'pool hash')
        files[dest]=blob
    return {'mirror/'+k:v for k,v in files.items()}


if __name__=='__main__':
    os.umask(0o077)
    available()
