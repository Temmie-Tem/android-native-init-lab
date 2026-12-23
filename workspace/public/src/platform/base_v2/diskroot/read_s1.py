"""Join one private S1 console record to the verified BV21 station boot."""
import hmac
import json
from pathlib import Path
import re
import struct
import sys
import uuid


def check(ok, why):
    if not ok:
        raise ValueError(why)


def record(log, key, boot):
    check(len(key)==32 and str(uuid.UUID(boot))==boot,'key or boot')
    def field(name,n):
        values=set(re.findall(r'BV2 L2 s1-'+name+r'=([^\s]+)',log))
        check(len(values)==1,'missing or conflicting '+name)
        value=values.pop()
        check(re.fullmatch('[0-9a-f]{%d}'%(2*n),value),'malformed '+name)
        return bytes.fromhex(value)

    data=b''.join(field(str(i),32 if i<6 else 16) for i in range(7))
    tag=hmac.digest(key,b'S1REPORT'+boot.encode()+b'\n'+data,'sha256')
    check(hmac.compare_digest(field('mac',32),tag),'wrong key, boot or record')
    rc,release,writes,scsi,denied,queries,refused,pad=struct.unpack_from('<8I',data)
    check(not pad and release in (0,1),'unexpected layout')
    result=dict(errno=rc,released=release,writes=writes,scsi=scsi,denied=denied,
                queries=queries,query_refusals=refused)
    if rc:
        return result
    total,free,files,unused=struct.unpack_from('<4Q',data,32)
    available,ino=struct.unpack_from('<2Q',data,192)
    check(release and not writes and not denied and scsi and max(queries,refused)<65535 and
          available<=free<=total<=50189568 and total and unused<=files and ino,
          'inconsistent success')
    result.update(block_size=4096,blocks=total,free_blocks=free,available_blocks=available,
                  free_bytes=4096*free,available_bytes=4096*available,
                  inodes=files,free_inodes=unused,lib_inode=ino)
    for i,name in enumerate(('os_release','status','dpkg','map')):
        result[name+'_sha256']=data[64+32*i:96+32*i].hex()
    return result


def decode(delivery, station, console):
    src=Path(__file__).resolve().parents[3]
    sys.path[:0]=[str(src/'scripts/revalidation'),str(src/'scripts/host_tools'),str(src)]
    import s22plus_early_station_v1 as peer
    from s22plus_native_records_v3 import read, verify
    value=read(delivery)
    bound=read(station/'consumed.json')['owner']
    check(value['variant']=='BV21' and value['study']==bound['study']==peer.ARMED_STUDY and
          value['duration']==bound['duration']==1800 and bound['run']==station.parent.name,
          'station binding')
    trace=peer.decode(station,value,bound)
    check(trace['send_accepted'] and trace['packet_received'],'incomplete station')
    return record(console.read_text(errors='replace'),verify(value['wifi_key']).read_bytes(),trace['boot'])


if __name__=='__main__':
    check(len(sys.argv)==4,'delivery.json station_directory private_console')
    answer=decode(*(Path(s).absolute() for s in sys.argv[1:]))
    print(json.dumps(answer,sort_keys=True))
    sys.exit(bool(answer['errno']))
