"""Lab PC only. Run against the delivery and *this boot's* completed station trace."""
from decimal import Decimal
from hashlib import file_digest, sha256
import errno
import ipaddress
import json
import os
import re
from pathlib import Path
import socket
import ssl
import struct
import subprocess
import sys
import tarfile
import time

from cryptography import x509
from cryptography.hazmat.primitives import serialization

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[6]/'workspace/private/l2export'
CHUNK=1<<20


def check(value,why):
    if not value:
        raise ValueError(why)


def context(keys):
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    ctx.check_hostname=False  # exact DER pin, including on Wi-Fi
    ctx.load_verify_locations(cafile=keys['server.crt'])
    ctx.load_cert_chain(keys['client.crt'],keys['client.key'])
    return ctx,x509.load_pem_x509_certificate(keys['server.crt'].read_bytes())


def clean_probe(field):
    check(len(field)==32 and field[:4]==b'R1\0\1' and field[4:8]!=bytes(4) and
          field[8:12]==bytes(4) and field[12:14]!=b'\xff\xff' and field[14:16]!=b'\xff\xff',
          'unclean initial probe')


def verify_manifest(header,cert,boot,version=1):
    body=header[:-64]
    cert.public_key().verify(header[-64:],body)
    def unique(pairs):
        obj=dict(pairs)
        check(len(obj)==len(pairs),'duplicate manifest field')
        return obj
    m=json.loads(body,object_pairs_hook=unique)
    check(type(m) is dict and type(m.get('Version')) is int and m['Version']==version and m['Boot']==boot,'wrong boot or protocol')
    g=m['Gate']
    check(isinstance(g,list) and len(g)==5 and all(type(n) is int and 0<=n<2**32 for n in g)
          and g[0]==g[2]==0 and g[1]>0,'storage guard')
    if version==2:
        check(type(m.get('Probe')) is str and re.fullmatch('[0-9a-f]{64}',m['Probe']),'invalid probe')
        field=bytes.fromhex(m['Probe'])
        clean_probe(field)
        for i,part in ((1,field[4:8]),(3,field[12:14]),(4,field[14:16])):
            check(g[i]>=int.from_bytes(part,'big'),'counter regression')
    check(type(m['Bytes']) is int and 0<m['Bytes']<=384*CHUNK and
          type(m['Chunks']) is list and type(m['Files']) is list and len(m['Chunks'])==(m['Bytes']+CHUNK-1)//CHUNK and
          0<len(m['Files'])<=20000,'manifest bounds')
    return m


def members(path,*,metadata=False):
    # Validate before VM extraction. Symlink targets are data, never parents.
    rows=[]
    seen={}
    total=0
    with tarfile.open(path,'r:') as archive:
        for h in archive:
            name=h.name
            parts=name.split('/')
            total+=h.size
            check(name not in seen and len(seen)<20000 and 0<=h.size and total<=384*CHUNK and
                  h.type in (b'0',b'1',b'2',b'5') and parts[0]=='.' and
                  not {'','.','..'}.intersection(parts[1:]) and
                  (name=='.' or seen.get('/'.join(parts[:-1]))==b'5') and
                  (not h.islnk() or seen.get(h.linkname)==b'0'),'unsafe archive member')
            seen[name]=h.type
            digest=''
            if h.isfile():
                with archive.extractfile(h) as f:
                    digest=file_digest(f,'sha256').hexdigest()
            ns=int(Decimal(h.pax_headers.get('mtime',str(h.mtime)))*10**9)
            rows.append([name+'/' if h.isdir() else name,h.type[0],h.uid,h.gid,h.mode,h.size,ns,h.linkname,digest])
            if metadata:
                # Compare ACLs, security labels and arbitrary xattrs too.
                # PAX path, time and logical size were already decoded above.
                rows[-1].append({k:v for k,v in h.pax_headers.items()
                                 if k not in ('path','linkpath','mtime','size') and not k.startswith('GNU.sparse.')})
    check(seen.get('./usr/bin/dpkg')==seen.get('./var/lib/dpkg/status')==b'0','not installed Debian')
    return rows


def verify_archive(path,m):
    with path.open('rb') as f:
        check(path.stat().st_size==m['Bytes'] and file_digest(f,'sha256').hexdigest()==m['SHA256'],'archive digest')
    check(members(path)==m['Files'],'file manifest mismatch')


def exact(channel,n):
    buf=bytearray()
    while len(buf)<n:
        block=channel.read(n-len(buf))
        if not block:
            raise EOFError
        buf+=block
    return bytes(buf)


def save(path,data):
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def fetch(channel,cert,boot,out,version=1):
    check(channel.getpeercert(binary_form=True)==cert.public_bytes(serialization.Encoding.DER),'server pin')
    n=struct.unpack('>I',exact(channel,4))[0]
    check(0<n<=8*CHUNK,'manifest size')
    header=exact(channel,n+64)
    m=verify_manifest(header,cert,boot,version)
    signed=out/'manifest.signed'
    if signed.exists():
        check(signed.read_bytes()==header,'snapshot changed')
    else:
        save(signed,header)
    part=out/'files.part'
    final=out/'files.tar'
    check(not final.exists(),'already received')
    with part.open('r+b' if part.exists() else 'xb+') as f:
        start=0
        for digest in m['Chunks'][:-1]:
            data=f.read(CHUNK)
            if len(data)<CHUNK:
                break
            check(sha256(data).hexdigest()==digest,'corrupt resume prefix')
            start+=1
        f.seek(start*CHUNK)
        f.truncate()
        channel.write(struct.pack('>I',start))
        for i in range(start,len(m['Chunks'])):
            data=exact(channel,min(CHUNK,m['Bytes']-i*CHUNK))
            check(sha256(data).hexdigest()==m['Chunks'][i],'chunk digest')
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    verify_archive(part,m)
    part.rename(final)
    fd=os.open(out,os.O_DIRECTORY|os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    try:
        channel.write(b'\x01')
    except OSError:
        pass  # A lost final ACK cannot invalidate a verified local archive.
    print('verified',m['Bytes'],'bytes',len(m['Files']),'members, resumed at chunk',start,flush=True)
    return start


def download(out,keys,boot,addresses,end,version=1):
    ctx,cert=context(keys)
    for attempt in range(60):
        if time.monotonic()>=end:
            break
        address,source=addresses[attempt%2]
        try:
            with socket.create_connection((address,47650),timeout=5,source_address=(source,0)) as s, ctx.wrap_socket(s) as tls:
                tls.settimeout(30)
                fetch(tls,cert,boot,out,version)
                return
        except (ssl.SSLEOFError,EOFError,ConnectionError,TimeoutError):
            time.sleep(4)
        except ssl.SSLError:
            raise
        except OSError as e:
            if e.errno not in (errno.ENETUNREACH,errno.EHOSTUNREACH,errno.EADDRNOTAVAIL):
                raise
            time.sleep(4)
    raise TimeoutError('export unavailable, retain verified prefix for this boot')


def station_proof(delivery,station):
    sys.path[:0]=[str(HERE.parents[3]/'scripts/revalidation'),str(HERE.parents[3]/'scripts/host_tools'),str(HERE.parents[3])]
    import s22plus_early_station_v1 as peer
    from s22plus_native_records_v3 import read, verify
    v=read(delivery)
    bound=read(station/'consumed.json')['owner']
    version=2 if v['study']==peer.ARMED_STUDY else 1
    check(v['variant']=='BV21' and v['study']==bound['study'] and
          (version==2 or v['study']=='BV2-L2-EXPORT-30M') and
          v['duration']==bound['duration']==1800 and bound['run']==station.parent.name,'station binding')
    trace=peer.decode(station,v,bound)
    check(trace['send_accepted'] and trace['packet_received'],'station incomplete')
    receipt=read(verify(trace['packet_received']))
    # STA1 precedes storage on the armed base. The same boot identifier and
    # the per-image server pin link its signed manifest to this exact station.
    if version==1:
        clean_probe(bytes.fromhex(receipt['packet'])[25:57])
    check(set(v['export'])=={'server.crt','client.crt','client.key'},'export credentials')
    keys={k:verify(ref) for k,ref in v['export'].items()}
    return v,bound,receipt,trace['boot'],keys,version


def main(delivery,station,offline=False):
    v,bound,receipt,boot,keys,version=station_proof(delivery,station)
    from s22plus_native_records_v3 import clock, host_boot
    out=WORK/('backup-'+boot)
    out.mkdir(mode=0o700,exist_ok=True)
    check(out.resolve()==out and out.stat().st_mode&0o077==0,'private output')
    archive=out/'files.tar'
    if not offline:
        remain=1450-(clock()-bound['from_ns'])/1e9
        check(bound['host_boot']==host_boot() and 0<remain<=1450 and not archive.exists(),'inactive or complete')
        net=v['network']
        lan=str(ipaddress.IPv4Interface(v['lan_plan']['host']).ip)
        routes=[(net['device_ip'],net['host_ip']),(receipt['source'],lan)]
        download(out,keys,boot,routes,time.monotonic()+remain,version)
    cert=x509.load_pem_x509_certificate(keys['server.crt'].read_bytes())
    verify_archive(archive,verify_manifest((out/'manifest.signed').read_bytes(),cert,boot,version))
    subprocess.run([sys.executable,'-B',HERE/'restore.py',archive],check=True)


if __name__=='__main__':
    os.umask(0o077)
    check(len(sys.argv)==3 or len(sys.argv)==4 and sys.argv[3]=='--offline',
          'delivery.json station-directory [--offline]')
    main(Path(sys.argv[1]).absolute(),Path(sys.argv[2]).absolute(),len(sys.argv)==4)
