"""Offline only. Join the signed station event to a private ACM printk capture."""
import hashlib
import re
import struct
import sys
from pathlib import Path
from delivery_ro import peer, read, require, verify


def counters(field):
    magic, status, released, reads, writes, refused, queries, denied = struct.unpack('>2sBBIHHHH',field[:16])
    require(magic==b'R1' and released in (0,1) and len(field)==32, 'storage field')
    return dict(status=status,released=released,writes=writes,scsi=reads,
                scsi_denied=refused,query=queries,query_denied=denied)


def join(field, console):
    def one(pattern):
        values=set(re.findall(pattern,console))
        require(len(values)==1,'missing or ambiguous ACM storage evidence')
        return values.pop()
    def blob(name):
        return bytes.fromhex(one(r'BV2 L2 '+name+r'=([0-9a-f]{64})\b'))
    headline=counters(field)
    require(blob('signed-field')==field,'ACM field differs')
    vals=[]
    for name in ('status','release','writes','scsi','scsi-denied','query','query-denied'):
        vals.append(int(one(r'BV2 (?:pid=\d+ )?l2-'+name+r'=(-?\d+)\b')) & 0xffffffff)
    raw=struct.pack('<8I',*vals,0)+b''.join(blob(k) for k in ('fs','os-release','dpkg-status','dpkg'))
    require(hashlib.sha256(blob('salt')+raw).digest()[:16]==field[16:] and
            list(headline.values())==[min(v,65535) if i in (2,4,5,6) else v for i,v in enumerate(vals)],
            'ACM content or counters differ')
    if not vals[0]:
        require(vals[1]==1 and vals[2]==vals[4]==0 and vals[3]>0, 'invalid clean release')
    return headline


def decode(delivery, folder, console):
    value=read(delivery)
    require(value['variant']=='BV21' and value['study']=='BV2-L2-RO-30M' and value['duration']==1800,
            'wrong delivery')
    trace=peer.station.decode(folder,value,read(folder/'consumed.json')['owner'])
    require(trace['send_accepted'] and trace['packet_received'], 'no signed packet')
    packet=bytes.fromhex(read(verify(trace['packet_received']))['packet'])
    field=packet[25:57]
    return join(field,console.read_bytes().decode(errors='replace')) if console else counters(field)


if __name__=='__main__':
    require(len(sys.argv) in (3,4),'delivery.json station_directory [printk.log]')
    print(decode(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]) if len(sys.argv)==4 else None))
