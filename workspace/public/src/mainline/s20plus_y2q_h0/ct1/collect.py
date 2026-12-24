"""Read only common Debian programs from a retained trixie filesystem. No mounts."""
from pathlib import Path
import hashlib
import json
import re
import subprocess as sp
import sys

p=Path(sys.argv[1]).resolve()
disk=Path(sys.argv[2]).resolve()
cache=p/'files'
cache.mkdir(exist_ok=True)
lib='usr/lib/aarch64-linux-gnu/'
def get(name):
    assert re.fullmatch(r'[a-zA-Z0-9./_+\-]+',name) and '..' not in Path(name).parts
    dst=cache/name
    if dst.exists():
        return dst
    path=name
    for _ in range(10):
        def debug(action):
            return sp.check_output(['debugfs','-R',action,disk],stderr=sp.DEVNULL)
        st=debug('stat /'+path)
        target=re.search(rb'Fast link dest: "([^"]+)"',st)
        if not target:
            break
        path=str((Path('/')/path).parent/target[1].decode()).lstrip('/')
    if b'Type: regular' not in st:
        raise ValueError('missing Debian input '+name)
    dst.parent.mkdir(exist_ok=True,parents=True)
    debug(f'dump /{path} {dst}')
    return dst

todo=['usr/bin/'+s for s in 'apt apt-get apt-config dpkg dpkg-deb dpkg-query dpkg-split ip getent sqv tar'.split()]
todo+=['usr/sbin/nft','usr/lib/apt/apt-helper','etc/ssl/certs/ca-certificates.crt',
       'usr/share/keyrings/debian-archive-keyring.gpg','var/lib/dpkg/status']
todo+=['usr/lib/apt/methods/'+s for s in 'http store copy file sqv gpgv'.split()]
todo+=[lib+'security/pam_'+s+'.so' for s in ['permit','deny','unix','env','limits','umask','faildelay']]
todo+=["usr/share/dpkg/"+n for n in ("abitable","cputable","ostable","tupletable")]
todo+=["usr/bin/diff","usr/sbin/start-stop-daemon","usr/sbin/ldconfig","usr/bin/gzip"]
done=set()
while todo:
    name=todo.pop()
    if name in done or (p/'input/trixie'/name).is_file():
        continue
    done.add(name)
    dst=get(name)
    if dst.read_bytes()[:4]==b'\x7fELF':
        deps=sp.check_output(['aarch64-linux-gnu-readelf','-d',dst],text=True)
        for dep in re.findall(r'Shared library: \[([^]]+)\]',deps):
            todo.append(lib+dep)
digests={name:hashlib.sha256((cache/name).read_bytes()).hexdigest() for name in sorted(done)}
raw=json.dumps(digests,sort_keys=True).encode()
(p/'tools.json').write_bytes(raw)
print(len(done),sum((cache/name).stat().st_size for name in done),'bytes',hashlib.sha256(raw).hexdigest())
