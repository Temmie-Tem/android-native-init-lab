"""Read a private signed storage result. Neither health nor write permission."""
import hashlib
import hmac
import json
from pathlib import Path
import re
import struct
import sys
import uuid
from read_s1 import check
from read_pair import REASON

ROOT=Path(__file__).resolve().parents[5]/'private/diskroot4'
PLAN='6b956512fdd801c7283312cebfd58b4cd3da34446b98bbdd8dd341d5cc7fef23'
S3_AP='1a495f59cfcdfb71cef3a4bbfd697b3f34f268925a8d089e411fa86baf9f9950'
from server_profiles import SERVERS, SERVER7_BLOCKS, SERVER7_SECOND
LIMITS={'s3':(3,524288,300000),'server7-30':(6,SERVER7_BLOCKS,1800000)}
LIMITS[SERVER7_SECOND]=LIMITS['server7-30']
for name,spec in SERVERS.items():
    LIMITS[name]=LIMITS[spec.slot]=(spec.job,spec.blocks,spec.seconds*1000)


def portable(x):
    if isinstance(x,dict):
        return {k:portable(v) for k,v in x.items() if k!='path' or 'sha256' not in x}
    if isinstance(x,list):return [portable(v) for v in x]
    return x



def record(raw,key,boot,facts,nonce,profile,*,vm=False):
    check(len(key)==32 and str(uuid.UUID(boot))==boot,'boot or key')
    def field(label):
        values=set(re.findall(r'BV2 L2 slot-'+label+r'=([^\s]+)',raw))
        check(len(values)==1,'missing or conflicting '+label)
        x=values.pop()
        check(re.fullmatch('[a-f0-9]{64}',x),'malformed '+label)
        return bytes.fromhex(x)
    data=b''.join(field(str(i)) for i in range(11))
    mac=hmac.digest(key,b'SLOTREP4'+boot.encode()+b'\n'+data,'sha256')
    check(hmac.compare_digest(mac,field('mac')),'authentication')
    (version,writer,rc,phase,sent,blocks,flushes,denied,pending,failed,refused,queries,
     qdenied,reads,release,verified,epoch,start,end,ino)=struct.unpack_from('<16I4Q',data)
    before,post,challenge,seed=struct.unpack_from('<32s32s32s32s',data,96)
    reason,detail,kernel,samples,pre,rw,final,stage=struct.unpack_from('<8I',data,224)
    plan,label,got,want,index,completed,job,reserved=struct.unpack_from('<32s32sqq4I',data,256)
    code,cap,ms=LIMITS[profile]
    check((version,writer,job)==(4,1,code) and reserved in ((0,) if code==3 else (0,1)) and seed.hex()==facts['map_sha256'],'job or seed')
    row=dict(errno=rc,phase=phase,stage=stage,completed=completed,samples=samples,
             sent=sent if samples&2 else None,blocks=blocks if samples&2 else None,
             flushes=flushes if samples&2 else None,ro=[pre,rw,final],
             reads=reads if samples&1 else None,queries=queries if samples&1 else None,
             query_refusals=qdenied if samples&1 else None)
    if rc:
        row.update(check=label.rstrip(b'\0').decode('ascii') or 'unsampled',item=index,
                   measured=got,limit=want,reason=REASON.get(reason,reason),detail=detail,
                   kernel=REASON.get(kernel,kernel),denied=denied if samples&2 else None,
                   failed=failed if samples&2 else None,pending=pending if samples&2 else None,
                   refused=refused if samples&1 else None)
        return row
    check(phase==7 and verified==release==writer and samples==3 and stage==3 and
          not any((denied,pending,failed,refused,kernel,detail,reason,got,want,index)) and
          not any(label) and reads and epoch and (pre,rw,final)==(7,4,7),'incomplete release')
    check((before==seed or (reserved and any(before))) and any(post) and challenge==hashlib.sha256(nonce).digest() and
          ino==facts['lib_inode'] and plan.hex()==PLAN,'job identity')
    check((200 if vm else 30000)<=start-epoch<600000 and 0<end-start<=ms and
          0<blocks<=cap and 2<=flushes<=16384 and flushes<sent<=flushes+blocks,'limits')
    check(completed==7 and post!=before,'commit proof')
    row.update(post=post.hex(),writes=sent-flushes,begin_ms=start-epoch,elapsed_ms=end-start)
    return row


def decode(run,profile='s3',installed=None):
    src=Path(__file__).resolve().parents[3]
    sys.path[:0]=[str(src/'scripts/revalidation'),str(src/'scripts/host_tools'),str(src)]
    import s22plus_early_station_v1 as peer
    from s22plus_native_records_v3 import read,verify
    info=read(ROOT/'post.json')
    facts=info['census']
    task=read(run/'task.json')
    value=read(verify(task['station']))
    check(profile in LIMITS,'unknown profile')
    delivery=ROOT.parent/'outputs'/(profile if profile in SERVERS or profile in ('server7-30',SERVER7_SECOND) else 'diskroot-'+profile)/'delivery.json'
    if profile=='s3':
        check(hashlib.sha256(delivery.read_bytes()).hexdigest()==
              '63ac1a5dd09206b8517cac13fd31b7cd9d3a7627d5eef1b4f80dbc3b207dd762','S3 delivery digest')
        expected=S3_AP
    else:
        check(installed and read(installed/'result.json')['status']=='ANDROID_CLOSED_HEALTHY','S3 closure')
        s3=decode(installed)
        check(not s3['errno'] and s3['post'],'S3 receipt')
        facts=facts|dict(map_sha256=s3['post'])
        expected=read(delivery)['ap']['sha256']
    original=read(delivery)
    check(value['ap']==task['ap'] and value['ap']['sha256']==expected and
          value['boot']['sha256']==task['boot_sha256'] and portable(value)==portable(original),'delivery')
    for name in ('ap','boot'): verify(value[name],maximum=128<<20)
    station=run/'station'
    owner=read(station/'consumed.json')['owner']
    spec=next((p for key,p in SERVERS.items() if profile in (key,p.slot)),None)
    study,seconds=(spec.study,spec.seconds) if spec else (peer.ARMED_STUDY,1800)
    check(value['variant']=='BV21' and value['study']==owner['study']==study and
          owner['duration']==value['duration']==seconds and owner['run']==run.name,'owner')
    trace=peer.decode(station,value,owner)
    check(trace['send_accepted'] and trace['packet_received'],'station')
    console,=(run/'acm').glob('printk-*.log')
    return record(console.read_text(errors='replace'),verify(value['wifi_key']).read_bytes(),trace['boot'],
                  facts,verify(info['nonce']).read_bytes(),profile)


if __name__=='__main__':
    args=sys.argv[1:]
    check(len(args)==1 or (len(args)==3 and args[0] in LIMITS and args[0]!='s3'),
          'expected S3_RUN or PROFILE S3_RUN SERVICE_RUN')
    service=len(args)==3
    if service:
        src=Path(__file__).resolve().parents[3]
        sys.path[:0]=[str(src/'scripts/revalidation'),str(src/'scripts/host_tools'),str(src)]
        import s22plus_early_station_v1 as reader
        check(reader.SERVER5_STUDY=='BV2-SERVER5-6H','duration-aware reader required')
    result=decode(Path(args[-1]).resolve(strict=True),args[0] if service else 's3',
                  Path(args[1]).resolve(strict=True) if service else None)
    print(json.dumps({k:v for k,v in result.items() if k!='post'},sort_keys=True))
    sys.exit(bool(result['errno']))
