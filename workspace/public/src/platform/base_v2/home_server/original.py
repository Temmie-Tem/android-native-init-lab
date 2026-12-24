"""Read the first attended image offline. Never change its delivery."""
import hashlib
from pathlib import Path
import re
import stat
import subprocess as sp

FIRST_AP='527d09baed9264f7665e1c36c04059f876529acf0442e90301e53c722078710c'


def frame(raw,digest):
    starts=(m.start() for m in re.finditer(re.escape(bytes.fromhex('28b52ffd')),raw))
    blob,=(raw[i:i+23381257] for i in starts if hashlib.sha256(raw[i:i+23381257]).hexdigest()==digest)
    return blob


def manifest(cpio,modes=False):
    from lab import require
    i=0
    records={}
    while cpio[i:i+6]==b'070701':
        h=[int(cpio[j:j+8],16) for j in range(i+6,i+110,8)]
        start=i+110
        name=cpio[start:start+h[11]-1].decode()
        data=(start+h[11]+3)&~3
        end=data+h[6]
        require(cpio[start+h[11]-1]==0 and end<=len(cpio),'cpio boundary')
        i=(end+3)&~3
        if name=='TRAILER!!!':
            require(not any(cpio[i:]),'unexpected file after trailer')
            return records
        require(name not in records and not name.startswith('/') and '..' not in Path(name).parts,'cpio names')
        if modes:
            records[name]=(cpio[data:end] if stat.S_ISLNK(h[1]) else b'',h[1])
        else:
            records[name]=(h[1:6],h[9:11],hashlib.sha256(cpio[data:end]).hexdigest())
    raise ValueError('missing cpio trailer')


def members(*,modes=True):
    from lab import LAB,require
    folder=LAB/'outputs/server7-30'
    ap=folder/'AP.tar.md5'
    require(hashlib.sha256(ap.read_bytes()).hexdigest()==FIRST_AP,'first AP identity')
    cache=LAB/'server7-image/tmp/first.zst'
    digest='93dbd9714f72ca4984574bfc56312b78b5cbe23057ffc0b71302b6f294e23e96'
    if not cache.exists():
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'scripts/revalidation'))
        from s22plus_autonomous_inspect_v1 import unpack_boot
        blob=frame(unpack_boot(ap.read_bytes())['kernel'],digest)
        with cache.open('xb') as out:out.write(blob)
    blob=cache.read_bytes()
    require(hashlib.sha256(blob).hexdigest()==digest,'original archive digest')
    return manifest(sp.check_output(['zstd','-dc'],input=blob),modes=modes)


def compare(current):
    from lab import require
    prior=members(modes=False)
    require(set(prior)==set(current),'unexpected member change')
    for name,old in prior.items():
        require(old[:2]==current[name][:2],f'check=metadata member={name} measured=mismatch limit=unchanged')
    # New run credentials and clock floor. Other files, including the
    # UFS module, enrollment seed, host key and operator list, stay fixed.
    fresh={'identity/binding','wifi.key','identity/client.crt','identity/server.key',
           'identity/server.crt','debian/etc/ssh/enroll'}
    expected=fresh|{'init','s7/configure'}
    changes={name for name in current if current[name]!=prior[name]}
    require(expected<=changes<=expected|{'debian/etc/systemd/system/s7-clock.service'},
            'check=changed_members measured='+str(sorted(changes))+' limit=known')
    print('phone archive identity and modes PASS',len(current))


def match(rows):
    # The small fixture used to flatten the RAM library links and guess
    # permissions. Retain the synthetic bytes and reproduce the topology.
    from lab import require
    image=members()
    extra={}
    for i,(name,mode,data,major,minor) in enumerate(rows):
        if name not in image:
            continue
        link,want,*_=image[name]
        if name.startswith('s7/'):
            require(mode==want,f'check={name} measured={mode} limit={want}')
        if stat.S_ISLNK(want) and stat.S_ISREG(mode):
            target=link.decode().lstrip('/')
            require(target.startswith('network/lib/') and stat.S_ISREG(image[target][1]),'runtime link')
            extra[target]=(target,image[target][1],data,0,0)
            data=link
        else:
            require(stat.S_IFMT(mode)==stat.S_IFMT(want),'archive type '+name)
        rows[i]=(name,want,data,major,minor)
    if extra:
        require(not ({r[0] for r in rows}&(set(extra)|{'network/lib'})),'duplicate library')
        rows.append(('network/lib',image['network/lib'][1],b'',0,0))
        rows.extend(extra.values())
    return rows


if __name__=='__main__':
    from phone import OUT, old, require, sha
    import kernel_pin
    from s22plus_autonomous_inspect_v1 import unpack_boot
    ap=old.OUTPUTS/'server7-30/AP.tar.md5'
    require(hashlib.sha256(ap.read_bytes()).hexdigest()==FIRST_AP,'first AP identity')
    kernel=unpack_boot(ap.read_bytes())['kernel']
    starts=(m.start()-56 for m in re.finditer(bytes.fromhex('41524d64'),kernel))
    data,=(kernel[i:i+44308992] for i in starts if i>=0 and
           hashlib.sha256(kernel[i:i+44308992]).hexdigest()==kernel_pin.IMAGE)
    path=OUT/'leased-kernel/Image'
    if not path.exists():
        with path.open('xb') as out:out.write(data)
    require(sha(path)==kernel_pin.IMAGE,'retained kernel')
