"""Offline S2 observations only. No phone, control, approval or health inference."""
import hashlib
import hmac
import json
from pathlib import Path
import re
import struct
import sys
import uuid
from read_s1 import check

# Exact retained delivery records, including station keys and AP + BOOT pins.
PREVIOUS = {
    'write': '7b710028b79d243a8a8d7319d45e24245c1ac703dd5e5793cd73523b8757d4e9',
    'cold': '817be1ea8e2ee52042ca42223e0f5d5834e4f4fa3a52d3b3727e9208ed8aa987',
}


DELIVERIES = {
    'write': 'cf2e76d76ba4a3af26d5f80326008cdc7888ab47a1f7e0619b45c32da976c54c',
    'cold': '90d34d154ca553dac3d3bf710db2ba5ce80c4879f5f72b57a52d1fba990a45b2',
}

REASON = {
    1:'promotion or initial health',2:'namespace or input',3:'nonce pin',4:'sd load',
    5:'UFS load',6:'handoff partition',7:'parent device',8:'open or identity',
    9:'initial superblock and journal map',10:'S1 map',11:'pre fingerprints',
    12:'post identity or map',13:'cold post-state or write interface',14:'partition close',
    15:'direct reopen or health',16:'post fingerprints',17:'final identity or close',
    18:'final health',19:'PCI fixture',20:'admission time or health',21:'RO before begin',
    22:'begin',23:'initial fsync',24:'drained',25:'post-flush health',26:'clear BD hold',
    27:'RW readback',28:'reserve health',29:'reserve',30:'end',31:'restore BD hold',
    32:'RO readback',33:'L2 create',34:'common gate',35:'window sample',36:'window totals',
    40:'device stat',41:'device type or identity',42:'BLKSSZGET',43:'logical size',
    44:'BLKGETSIZE64',45:'capacity',46:'BLKROGET',47:'expected RO',48:'expected RW',
    49:'pre clean',50:'after RO clean',51:'after RW clean',52:'mount',
    53:'directory identity',54:'directory close',55:'root or mount flags',56:'syncfs',
    57:'root close',58:'unmount',59:'exclusive reopen',60:'release flush',61:'claim close',
    62:'nonce absence',63:'nonce open',64:'nonce write',65:'file sync',66:'directory sync',
    67:'nonce metadata or contents',68:'nonce close',69:'L2 identity',
    101:'prior RO or duplicate hold',102:'wrong held disk',103:'driver RO',104:'partition RO',
    105:'missing whole BD hold',106:'write cache',107:'FUA',108:'spent or missing LU',
    109:'descriptors',110:'wrong parent',111:'geometry',112:'effective RO',
    113:'primary GPT',114:'backup GPT',115:'geometry changed',116:'prior refusal',
    117:'window budget',120:'owner or drain',121:'window state',122:'LU',
    123:'retry',124:'tag',125:'queue or geometry',126:'write while RO',
    127:'operation',128:'partition bio',129:'SCSI direction',130:'UPIU flags',
    131:'descriptor direction',132:'additional payload',133:'CDB, range or budget',
    134:'completion tag',135:'completion error',136:'residual',137:'error recovery',
}


class Refusal(ValueError):
    """Authenticated failure only. Its counters may still be unavailable."""
    def __init__(self, observation):
        self.observation=observation
        super().__init__(json.dumps(observation,sort_keys=True))


def record(log, key, boot, role, census, nonce, expected=3):
    check(role in DELIVERIES and len(key)==32 and str(uuid.UUID(boot))==boot,'role/key/boot')
    def field(name):
        values=set(re.findall(r'BV2 L2 s2-'+name+r'=([^\s]+)',log))
        check(len(values)==1,'missing or conflicting '+name)
        value=values.pop()
        check(re.fullmatch('[0-9a-f]{64}',value),'malformed '+name)
        return bytes.fromhex(value)

    check(expected in (2,3),'unsupported version')
    data=b''.join(field(str(i)) for i in range(8 if expected==3 else 7))
    tag=hmac.digest(key,b'S2REPORT'+boot.encode()+b'\n'+data,'sha256')
    check(hmac.compare_digest(field('mac'),tag),'wrong key, boot or record')
    (version,writer,rc,phase,sent,blocks,flushes,denied,pending,failed,refused,
     queries,qdenied,reads,release,verified,epoch,start,end,ino)=struct.unpack_from('<16I4Q',data)
    check(version==expected and writer==int(role=='write'),'wrong image')
    before,post,challenge,seed=struct.unpack_from('32s32s32s32s',data,96)
    diag=(0,)*8 if version==2 else struct.unpack_from('<8I',data,224)
    reason,detail,kernel,samples,pre,rw,final,stage=diag
    if rc:
        check(seed.hex()==census['map_sha256'] and
              (phase<2 or challenge.hex()==nonce) and
              (phase<3 or ino==census['lib_inode']),'failed run binding')
        summary=dict(version=version,role=role,errno=rc,phase=phase,epoch=epoch,start=start,end=end,
                     before_matches=before==seed,post_present=any(post),samples=samples,
                     window=None,gate=None)
        if version==3:
            summary.update(reason=reason,check=REASON.get(reason,'unknown'),detail=detail,
                           ro=[pre,rw,final],mount_pass=stage)
        if samples&2:
            summary['window']=dict(sent=sent,blocks=blocks,flushes=flushes,denied=denied,
                pending=pending,failed=failed,refused=refused,kernel=kernel,
                check=REASON.get(kernel,'unknown') if kernel else None)
        if samples&1:
            summary['gate']=dict(reads=reads,queries=queries,query_refusals=qdenied,refused=refused)
        raise Refusal(summary)
    check(phase==7 and release==verified==1,'incomplete success')
    if version==3:
        check(diag==((0,0,0,3,7,4,7,3) if writer else (0,0,0,1,0,0,0,3)),
              'missing counters, RO transition, failed check or wrong mount pass')
    check(not (denied or pending or failed or refused) and reads and epoch,'guard')
    check(seed.hex()==census['map_sha256'] and ino==census['lib_inode'] and
          challenge.hex()==nonce and post!=seed,'identity')
    if writer:
        check(before==seed and 45000<=start-epoch<46000 and 0<end-start<=60000 and
              0<blocks<=16384 and 2<=flushes<=16384 and flushes<sent<=blocks+flushes,'window')
    else:
        check(before==post and not (start or end or sent or blocks or flushes),'cold')
    return dict(boot=boot,post=post,role=role,version=version,writes=sent-flushes,blocks=blocks,flushes=flushes,
                start_ms=start-epoch if writer else None,elapsed_ms=end-start,queries=queries,
                query_refusals=qdenied,scsi_reads=reads)


def same_delivery(value,role,version=3):
    from s22plus_native_records_v3 import read
    folder='diskroot-'+('s2' if role=='write' else 'cold')+('b' if version==3 else '')
    source=Path(__file__).resolve().parents[5]/'private/outputs'/folder/'delivery.json'
    check(hashlib.sha256(source.read_bytes()).hexdigest()==(DELIVERIES if version==3 else PREVIOUS)[role],'changed seal')
    def normalized(obj):
        if isinstance(obj,list):
            return [normalized(x) for x in obj]
        if isinstance(obj,dict):
            # The lean importer rewrites only private file paths.
            return {k:normalized(v) for k,v in obj.items()
                    if k!='path' or 'sha256' not in obj}
        return obj
    return normalized(value)==normalized(read(source))


def observe(root,role,binding,version):
    import s22plus_early_station_v1 as peer
    from s22plus_native_records_v3 import read,verify
    task=read(root/'task.json')
    delivery=verify(task['station'])
    value=read(delivery)
    check(same_delivery(value,role,version) and task['ap']==value['ap'] and
          task['boot_sha256']==value['boot']['sha256'],'task/delivery')
    for k in ('ap','boot'):
        verify(value[k],maximum=128<<20)
    folder=root/'station'
    bound=read(folder/'consumed.json')['owner']
    check(value['variant']=='BV21' and value['study']==bound['study']==peer.ARMED_STUDY and
          value['duration']==bound['duration']==1800 and bound['run']==root.name,'station')
    trace=peer.decode(folder,value,bound)
    check(trace['send_accepted'] and trace['packet_received'],'incomplete station')
    log,=(root/'acm').glob('printk-*.log')
    return record(log.read_text(errors='replace'),verify(value['wifi_key']).read_bytes(),
                  trace['boot'],role,binding['census'],binding['nonce']['sha256'],version)


def join(writer,cold):
    check(writer['role']=='write' and cold['role']=='cold' and writer['boot']!=cold['boot'] and
          writer['version']==cold['version'] and writer['post']==cold['post'],'post-map or boot mismatch')


def decode(runs,version=3):
    src=Path(__file__).resolve().parents[3]
    sys.path[:0]=[str(src/'scripts/revalidation'),str(src/'scripts/host_tools'),str(src)]
    from s22plus_native_records_v3 import read,verify
    binding=read(src.parents[1]/f'private/diskroot{version}/pair.json')
    verify(binding['nonce'])
    check(len(runs) in (1,2),'writer_run [cold_run]')
    rows=[observe(Path(run).resolve(strict=True),role,binding,version) for run,role in zip(runs,DELIVERIES)]
    if len(rows)==2:
        join(*rows)
    return [{k:v for k,v in row.items() if k not in ('boot','post')} for row in rows]


if __name__=='__main__':
    old=sys.argv[1:2]==['--v2']
    try:
        print(json.dumps(decode(sys.argv[2:] if old else sys.argv[1:],2 if old else 3),sort_keys=True))
    except Refusal as e:
        print(e)
        sys.exit(1)
