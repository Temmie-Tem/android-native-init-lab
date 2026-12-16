"""V2 early service admission. The signed trace is separate from the workload permit."""
from hashlib import sha256
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from s22plus_early_station_v1 import ORDER,STAGES,exact
from s22plus_native_records_v3 import read,require,pin,publish,verify,clock

PROFILE='USB1'
PURPOSE=sha256(b'FYG8/READY/1').digest()
CODES=ORDER+b'y'
LABELS=STAGES+['ready-reply-verified']
require(len(CODES)==len(LABELS)==28 and CODES[25:]==b'tsy','wrong service prelude')


def event(cert,chain,index,prior,raw,signature):
    require(len(raw)==42 and 0<=index<len(CODES) and raw[:2]==bytes((index+1,CODES[index]))
            and 0<len(signature)<=80 and any(raw[10:])==(raw[1]==ord('s')),'service stage shape')
    ms=int.from_bytes(raw[2:10],'big')
    require(32000<=ms<120000 and prior<=ms,'stage time')
    data=b'FYG8-SERVICE-START-v1'+chain+raw
    try:
        cert.public_key().verify(signature,data,ec.ECDSA(hashes.SHA256()))
    except InvalidSignature as exc:
        raise ValueError('service stage signature') from exc
    return sha256(data).digest(),ms


def valid_ready(folder,meta,boot,ms):
    # No Wi-Fi readiness decision before this same boot has reached request-start.
    if meta.get('station_start')!=PROFILE:
        return True
    intent=folder/'start-25.json'
    if not intent.exists():
        return False
    first=read(folder/'start-permit.json')
    return (first['boot']==boot and first['task']==meta['task'] and first['image']==meta['image']
            and first['at']<=read(intent)['at'] and read(intent)['ms']<=ms<105000)


def check_pair(folder,permit,packet_hash,ms):
    sw=read(folder/'switch-consumed.json')
    received=read(verify(sw['received']))
    raw=bytes.fromhex(received['packet'])
    require(len(raw)==164 and sha256(raw).digest()==packet_hash and
            permit['boot']==sw['boot'] and permit['task']==sw['task'] and permit['image']==sw['image']
            and read(folder/'start-25.json')['at']<=received['at']<=sw['at']
            and read(folder/'start-25.json')['ms']<=sw['guest_ms']<=ms and sw['guest_ms']<105000,
            'wireless readiness does not match signed packet')
    return sw


def exchange(tls,folder,meta,cert,hello,boot,guard):
    from mainline.s22plus_wdt_h0.watchdog_owner import _lock
    chain=sha256(bytes.fromhex(read(verify(hello))['hello'])).digest()
    def live():
        require(guard(meta['last_permit_ns']),'start cancelled or expired')
    with _lock(folder):
        live()
        permit=dict(boot=boot,task=meta['task'],image=meta['image'],hello=hello,at=clock())
        publish(folder/'start-permit.json',permit)
        live()
        tls.sendall(b'BSTART01'+chain)
    ms=0
    for i in range(len(CODES)):
        live()
        raw=exact(tls,42)
        size=exact(tls,1)[0]
        require(0<size<=80,'oversize stage signature')
        sig=exact(tls,size)
        chain,ms=event(cert,chain,i,ms,raw,sig)
        live()
        publish(folder/f'start-{i:02d}.json',dict(at=clock(),ms=ms,raw=raw.hex(),signature=sig.hex()))
        if i==26:
            packet_hash=raw[10:]
        if i==27:
            check_pair(folder,permit,packet_hash,ms)
        live()
        tls.sendall(chain)


def rederive(folder,cert,work):
    permit=read(folder/'start-permit.json')
    require(all(work[k]==permit[k] for k in ('hello','boot','task','image')),'foreign service admission')
    hello=read(verify(work['hello']))
    msg=bytes.fromhex(hello['hello'])
    chain=sha256(msg).digest()
    require(chain.hex()==work['context'] and msg[104:140].decode()==work['boot'] and
            msg[:40]==b'W12HEL01'+bytes.fromhex(work['task']) and hello['at']<=permit['at'],
            'foreign service hello')
    last=permit['at']
    ms=0
    rows=[]
    names=sorted(folder.glob('start-[0-9]*.json'))
    require(len(names)==len(CODES),'incomplete start trace')
    for i,path in enumerate(names):
        row=read(path)
        raw=bytes.fromhex(row['raw'])
        chain,ms=event(cert,chain,i,ms,raw,bytes.fromhex(row['signature']))
        require(path.name==f'start-{i:02d}.json' and ms==row['ms'] and last<=row['at']<=work['at'],'foreign step')
        last=row['at']
        rows.append(dict(stage=LABELS[i],ms=ms,ref=pin(path)))
        if i==26:
            packet_hash=raw[10:]
    sw=check_pair(folder,permit,packet_hash,ms)
    require(permit['at']<=sw['at']<=last,'readiness out of order')
    return dict(profile=PROFILE,permit=pin(folder/'start-permit.json'),chain=chain.hex(),events=rows)
