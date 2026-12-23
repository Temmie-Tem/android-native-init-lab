"""Use only the retained signed trixie package set."""
import hashlib
from pathlib import Path
import re
import subprocess as sp
import tarfile

from ram_build import MAIN, require, sha

ROOT=MAIN/'workspace/private/outputs/s22plus-debian-bootstrap-h0-20260921-1/rootfs-d'


def extract(out):
    out.mkdir()
    lists=ROOT/'apt-lists'
    release,=lists.glob('*_trixie_InRelease')
    packages,=lists.glob('*_trixie_main_binary-arm64_Packages')
    sp.run(['gpgv','--keyring','/usr/share/keyrings/debian-archive-keyring.gpg',release],
           stderr=sp.DEVNULL,check=True)
    require(re.search(r'^ '+sha(packages)+r' +'+str(packages.stat().st_size)+
                      r' main/binary-arm64/Packages$',release.read_text(),re.M),'package index')
    wanted={'bash','tzdata','ca-certificates','libc-bin'}
    db=packages.read_bytes().split(b'\n\n')
    certs=[]
    for entry in db:
        name=entry.split(b'\n',1)[0].decode().removeprefix('Package: ')
        if name not in wanted:
            continue
        deb,=(ROOT/'debs').glob(name+'_*.deb')
        require(b'\nSHA256: '+sha(deb).encode()+b'\n' in entry+b'\n','unsigned tool')
        with sp.Popen(['dpkg-deb','--fsys-tarfile',deb],stdout=sp.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout,mode='r|') as tar:
                for member in tar:
                    if not member.isfile():
                        continue
                    path=member.name.removeprefix('./')
                    if path.startswith('usr/share/ca-certificates/mozilla/') and path.endswith('.crt'):
                        certs.append(tar.extractfile(member).read())
                    if path in ('usr/bin/bash','usr/share/zoneinfo/Asia/Seoul') or path.startswith('usr/lib/locale/C.utf8/'):
                        dst=out/path
                        dst.parent.mkdir(exist_ok=True,parents=True)
                        dst.write_bytes(tar.extractfile(member).read())
            require(proc.wait()==0,'package extract')
        print(name,sha(deb))
        wanted.remove(name)
    require(not wanted and len(certs)>100 and (out/'usr/lib/locale/C.utf8/LC_CTYPE').is_file(),'tool contents')
    bundle=out/'etc/ssl/certs/ca-certificates.crt'
    bundle.parent.mkdir(parents=True)
    bundle.write_bytes(b''.join(certs))
