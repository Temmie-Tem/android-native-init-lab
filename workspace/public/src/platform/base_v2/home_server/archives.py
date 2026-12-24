"""Use only the operator's signed, offline trixie archive."""
from pathlib import Path
import io
import lzma
import re
import subprocess as sp
import sys
import tarfile
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'diskroot'))
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from scripts.lab.build_inputs import resolve
from slot_packages import index, require, sha

VERSION = '1.9.16p2-3+deb13u5'


def verified():
    # Cross-check against the previous independent pin and detached local keyring.
    source = resolve('s22-trixie')
    release = source/'InRelease'
    packages = source/'Packages.xz'
    for f in source.iterdir():
        require(f.is_file() and f.resolve()==f and
                (f in (release, packages) or f.suffix=='.deb'), 'unexpected package input')
    require(sha(release.read_bytes())=='bfacad4ca61899ce20d4a0d439f29339f66541561b67506364efb88e27dee870',
            'check=release measured=changed limit=pinned')
    sp.run(['gpgv','--keyring','/usr/share/keyrings/debian-archive-keyring.gpg',release],
           stdout=sp.DEVNULL,stderr=sp.DEVNULL,check=True)
    data=packages.read_bytes()
    require(data==index() and re.search(r'^ +'+sha(data)+r' +'+str(len(data))+r' main/binary-arm64/Packages.xz$',
            release.read_text(), re.M), 'check=index measured=unexpected limit=signed_arm64')
    cache={p.name:p for p in source.glob('*.deb')}
    checked={}
    for stanza in lzma.decompress(data).split(b'\n\n'):
        m=re.search(rb'^Filename: (.+)$',stanza,re.M)
        if not m:continue
        name=m[1].rsplit(b'/',1)[-1].decode()
        if name not in cache:continue
        fields=dict(l.split(b': ',1) for l in stanza.splitlines() if b': ' in l and not l.startswith(b' '))
        pkg=fields[b'Package'].decode()
        path=cache.pop(name)
        blob=path.read_bytes()
        require(pkg not in checked and fields[b'Architecture'] in (b'arm64',b'all') and
                m[1].startswith(b'pool/main/') and len(blob)==int(fields[b'Size']) and
                sha(blob)==fields[b'SHA256'].decode(), f'check={pkg} measured=changed limit=signed_deb')
        checked[pkg]=(fields[b'Version'].decode(),blob)
    require(not cache,f'check=unlisted measured={len(cache)} limit=0')
    digest=sha(b''.join(sorted(bytes.fromhex(sha(blob)) for version,blob in checked.values())))
    require(digest=='1400c39fda221a805dc5d675e98d7a31d698bf364aaa000d41a82d88de459631',
            f'check=archive_set measured={digest} limit=retained_20261224')
    version,sudo=checked['sudo']
    require(version==VERSION,f'check=sudo measured={version} limit={VERSION}')
    print('gpgv, pinned InRelease, Packages.xz and all',len(checked),'archives PASS')
    return sudo


def compact():
    """Fit the retained package to the loader. Keep every program, conffile,
    maintainer script, copyright and all runtime data including Korean.
    Rebuild the file list for omitted documentation and translations only.
    """
    source = verified()
    require(sha(source)=='b6ef66c7e41df53b927c3f482a6e201add10165ad69cfc856852738d699633e2',
            'check=bootstrap measured=changed limit=signed_sudo')
    ar=bytearray(b'!<arch>\n')
    def member(name, blob):
        ar.extend(f'{name:<16}{0:<12}{0:<6}{0:<6}{"100644":<8}{len(blob):<10}`\n'.encode())
        ar.extend(blob)
        if len(blob)%2:ar.extend(b'\n')
    def stream(flag):
        with tempfile.NamedTemporaryFile() as f:
            f.write(source)
            f.flush()
            payload=sp.check_output(['dpkg-deb', flag, f.name])
        return tarfile.open(fileobj=io.BytesIO(payload))
    omitted=set()
    def filtered(flag, control):
        dst=io.BytesIO()
        with stream(flag) as src, tarfile.open(fileobj=dst,mode='w',format=tarfile.GNU_FORMAT) as out:
            for item in src:
                path=item.name.removeprefix('./')
                if not control and ((path.startswith('usr/share/doc/') and
                                     not path.endswith('/copyright') and not item.isdir()) or
                        path.startswith('usr/share/man/') or (path.startswith('usr/share/locale/') and
                        not path.startswith('usr/share/locale/ko/'))):
                    omitted.add(path.encode())
                    continue
                f=src.extractfile(item) if item.isfile() else None
                if control and path=='md5sums':
                    payload=b''.join(row for row in f if row.rstrip(b'\n')[34:] not in omitted)
                    item.size=len(payload)
                    f=io.BytesIO(payload)
                out.addfile(item,f)
        return dst.getvalue()
    data=filtered('--fsys-tarfile',False)
    member('debian-binary',b'2.0\n')
    member('control.tar',filtered('--ctrl-tarfile',True))
    member('data.tar',data)
    require(sha(ar)=='5b9ca09a0d3c243209f897105bc4889a25836407204acdbc7cb0822ead378c31',
            'check=runtime_archive measured=changed limit=pinned')
    print('sudo runtime archive',len(ar),sha(ar))
    return bytes(ar)


if __name__=='__main__':
    import os
    os.umask(0o077)
    if os.nice(0)<12:os.nice(12-os.nice(0))
    temp=Path(__file__).resolve().parents[5]/'private/server7-image/tmp'
    temp.mkdir(parents=True,exist_ok=True)
    os.environ.update(TMPDIR=str(temp),TEMP=str(temp),TMP=str(temp))
    tempfile.tempdir=str(temp)
    compact()
