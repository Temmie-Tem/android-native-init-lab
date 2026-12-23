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
DELIVERIES = {
    'write': '7b710028b79d243a8a8d7319d45e24245c1ac703dd5e5793cd73523b8757d4e9',
    'cold': '817be1ea8e2ee52042ca42223e0f5d5834e4f4fa3a52d3b3727e9208ed8aa987',
}


def record(log, key, boot, role, census, nonce):
    check(role in DELIVERIES and len(key)==32 and str(uuid.UUID(boot))==boot,'role/key/boot')
    def field(name):
        values=set(re.findall(r'BV2 L2 s2-'+name+r'=([^\s]+)',log))
        check(len(values)==1,'missing or conflicting '+name)
        value=values.pop()
        check(re.fullmatch('[0-9a-f]{64}',value),'malformed '+name)
        return bytes.fromhex(value)

    data=b''.join(field(str(i)) for i in range(7))
    tag=hmac.digest(key,b'S2REPORT'+boot.encode()+b'\n'+data,'sha256')
    check(hmac.compare_digest(field('mac'),tag),'wrong key, boot or record')
    (version,writer,rc,phase,sent,blocks,flushes,denied,pending,failed,refused,
     queries,qdenied,reads,release,verified,epoch,start,end,ino)=struct.unpack_from('<16I4Q',data)
    check(version==2 and writer==int(role=='write'),'wrong image')
    # Even if reported counters are all zero, an incomplete writer is uncertain.
    check(not rc and phase==7 and release==verified==1,'incomplete, errno=%d phase=%d'%(rc,phase))
    check(not (denied or pending or failed or refused) and reads and epoch,'guard')
    before,post,challenge,seed=struct.unpack_from('32s32s32s32s',data,96)
    check(seed.hex()==census['map_sha256'] and ino==census['lib_inode'] and
          challenge.hex()==nonce and post!=seed,'identity')
    if writer:
        check(before==seed and 45000<=start-epoch<46000 and 0<end-start<=60000 and
              0<blocks<=16384 and 2<=flushes<=16384 and flushes<sent<=blocks+flushes,'window')
    else:
        check(before==post and not (start or end or sent or blocks or flushes),'cold')
    return dict(boot=boot,post=post,role=role,writes=sent-flushes,blocks=blocks,flushes=flushes,
                start_ms=start-epoch if writer else None,elapsed_ms=end-start,queries=queries,
                query_refusals=qdenied,scsi_reads=reads)


def same_delivery(value,role):
    from s22plus_native_records_v3 import read
    folder='diskroot-'+('s2' if role=='write' else 'cold')
    source=Path(__file__).resolve().parents[5]/'private/outputs'/folder/'delivery.json'
    check(hashlib.sha256(source.read_bytes()).hexdigest()==DELIVERIES[role],'changed seal')
    def normalized(obj):
        if isinstance(obj,list):
            return [normalized(x) for x in obj]
        if isinstance(obj,dict):
            # The lean importer rewrites only private file paths.
            return {k:normalized(v) for k,v in obj.items()
                    if k!='path' or 'sha256' not in obj}
        return obj
    return normalized(value)==normalized(read(source))


def observe(root,role,binding):
    import s22plus_early_station_v1 as peer
    from s22plus_native_records_v3 import read,verify
    task=read(root/'task.json')
    delivery=verify(task['station'])
    value=read(delivery)
    check(same_delivery(value,role) and task['ap']==value['ap'] and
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
                  trace['boot'],role,binding['census'],binding['nonce']['sha256'])


def join(writer,cold):
    check(writer['role']=='write' and cold['role']=='cold' and writer['boot']!=cold['boot'] and
          writer['post']==cold['post'],'post-map or boot mismatch')


def decode(runs):
    src=Path(__file__).resolve().parents[3]
    sys.path[:0]=[str(src/'scripts/revalidation'),str(src/'scripts/host_tools'),str(src)]
    from s22plus_native_records_v3 import read,verify
    binding=read(src.parents[1]/'private/diskroot2/pair.json')
    verify(binding['nonce'])
    check(len(runs) in (1,2),'writer_run [cold_run]')
    rows=[observe(Path(run).resolve(strict=True),role,binding) for run,role in zip(runs,DELIVERIES)]
    if len(rows)==2:
        join(*rows)
    return [{k:v for k,v in row.items() if k not in ('boot','post')} for row in rows]


if __name__=='__main__':
    print(json.dumps(decode(sys.argv[1:]),sort_keys=True))
