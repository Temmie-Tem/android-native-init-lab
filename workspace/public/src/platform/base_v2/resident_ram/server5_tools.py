"""Use only the retained signed trixie package set."""
import hashlib
from pathlib import Path
import re
import subprocess as sp
import tarfile

from ram_build import MAIN, require, sha

ROOT=MAIN/'workspace/private/outputs/s22plus-debian-bootstrap-h0-20260921-1/rootfs-d'


def extract(out, *, repo=None):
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
    additions(out,repo)


def additions(out,repo=None):
    """Recheck the retained trixie index. Install ELF payloads only, no package scripts."""
    import lzma
    from ram_build import LAB
    repo=repo or LAB/'workspace/private/debs-20261224'
    signed=sp.check_output(['gpgv','--keyring','/usr/share/keyrings/debian-archive-keyring.gpg',
                            '--output','-',repo/'InRelease'],stderr=sp.DEVNULL)
    idx=repo/'Packages.xz'
    require(signed==(repo/'Release').read_bytes() and
            re.search(r'^ '+sha(idx)+r' +'+str(idx.stat().st_size)+r' main/binary-arm64/Packages.xz$',
                      signed.decode(),re.M),'trixie signature/index')
    names={'nano','htop','bash-completion','libncursesw6','libtinfo6'}
    debs={}
    for row in lzma.decompress(idx.read_bytes()).split(b'\n\n'):
        name=row.partition(b'\n')[0].removeprefix(b'Package: ').decode()
        if name not in names:
            continue
        fields=dict(line.split(': ',1) for line in row.decode().splitlines()
                    if not line.startswith(' ') and ': ' in line)
        path=repo/Path(fields['Filename']).name
        require(fields['Architecture'] in ('arm64','all') and fields['SHA256']==sha(path)
                and int(fields['Size'])==path.stat().st_size,'tool package mismatch')
        debs[name]=(fields['Version'],path)
    require(debs.keys()==names and debs['libncursesw6'][0]==debs['libtinfo6'][0],'ncurses ABI pair')
    programs={'usr/bin/nano','usr/bin/htop'}
    completion='usr/share/bash-completion/'
    libraries='usr/lib/aarch64-linux-gnu/'
    allowed={'ip','ss','ssh','tar','htop','mount','umount','ls','ps','find','grep','sed',
             'awk','date','less','nano','python3','vi','wget','chmod','mkdir','rm','cp','mv'}
    for name,(version,path) in sorted(debs.items()):
        print(name,version,sha(path))
        with sp.Popen(['dpkg-deb','--fsys-tarfile',path],stdout=sp.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout,mode='r|') as tar:
                for m in tar:
                    if not m.isfile():
                        continue
                    f=m.name.removeprefix('./')
                    if f in (libraries+'libncursesw.so.6.5',libraries+'libtinfo.so.6.5'):
                        f=f[:-2]
                    elif not (f in programs or f==completion+'bash_completion'
                              or f in {completion+'completions/'+a for a in allowed}
                              or f=='etc/nanorc' or re.fullmatch(r'usr/share/nano/[\w+.-]+\.nanorc',f)):
                        continue
                    target=out/f
                    target.parent.mkdir(exist_ok=True,parents=True)
                    with target.open('xb') as stream:
                        stream.write(tar.extractfile(m).read())
            require(proc.wait()==0,'tool extraction failed')
    for name in (*programs,libraries+'libncursesw.so.6',libraries+'libtinfo.so.6'):
        require('ARM aarch64' in sp.check_output(['file',out/name],text=True),'tool ABI')
    require((out/(completion+'bash_completion')).is_file(),'completion payload')
